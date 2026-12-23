"""One bounded, read-only SQLite snapshot for selection, review and export evidence."""
import hashlib
import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, TYPE_CHECKING
from urllib.parse import urlsplit, urlunsplit
from uuid import NAMESPACE_URL, uuid5

from sqlalchemy import bindparam, text
from sqlalchemy.engine import Connection, Engine

from ..qualification.contracts import EvidenceRef, OpportunityRead
from .contracts import (ExportConfirmation, ExportRequest, MAX_CONTACTS, MAX_EVIDENCE,
                        MAX_EXPORT_BYTES, MAX_OPPORTUNITIES, MAX_SNAPSHOT_BYTES)
from .serialization import CSV_COLUMNS, canonical, serialize

if TYPE_CHECKING:
    from ..browser_audit.artifacts import Artifacts

ID = re.compile(r'^[A-Za-z0-9_-]{1,80}$')
STATUS = {'unverified', 'supported', 'unknown', 'pass', 'finding', 'blocked',
          'error', 'not_applicable', 'not_run'}
MAX_ARTIFACT_BYTES = 64 * 1024 * 1024
BASE_LIMITATIONS = [
    'Synthetic fixture data only; no verified real-world business or commercial demand.',
    'Scores are experimental priority estimates, not probabilities of sale.',
    'Review is opportunity-level, not approval of a particular assessment version.',
    'Contact availability does not establish deliverability, authority or buying intent.',
    'Raw excerpts, private review notes, operators, provider payloads and artifacts are excluded.',
    'Only contact evidence referenced by the selected assessment is eligible for inclusion.',
]
QUALIFICATION_LIMITATIONS = frozenset({
    'Synthetic fixture only; no verified real-world business or commercial demand.',
    'Experimental rubric and service mapping; not calibrated or a probability of sale.',
    'HTTP observation catalog or measured coverage is incomplete.',
    'A required browser artifact could not be validated.',
    'Adaptive finding references could not be reproduced.',
    'No completed supported adaptive assessment available.',
    'Mocked adaptive findings do not add independent evidence or commercial intent.',
    'Contact availability reflects only the bounded stored page.',
    'Contact evidence is restricted to the selected campaign run; no current-view fallback.',
    'No supported public channel in the selected contact page; availability unknown.',
    'Conflicting comparable measured observations require human review.',
    'One or more scoped evidence records could not be verified.',
})
RATIONALES = frozenset({
    'Sampled public navigation failure', 'Measured document overflow',
    'Measured document overflow; Sampled public navigation failure',
    'No material mapped observation established.',
    'Direct controlled measurements; independent evidence and real-world freshness unavailable.',
    'Contradictory or missing evidence.', 'Material issue evidence is not established.',
    'Two distinct mapped issue categories', 'One material measured issue category',
    'Insufficient supported issue evidence', 'Direct provisional modernization mapping',
    'Mapping not established', 'No evidence of purchasing budget or commercial demand',
    'Supported public channel; not deliverability or intent',
    'No supported channel; unknown rather than zero',
    'Measured controlled fixture, not independent real-world corroboration',
    'Insufficient valid issue evidence',
})


class StalePreview(ValueError):
    """The confirmed scope no longer matches the current stored export projection."""


@dataclass(frozen=True, slots=True)
class ExportPayload:
    data: bytes
    filename: str
    media_type: str


def _id(value: str | None) -> str | None:
    if value is not None and not ID.fullmatch(value):
        raise ValueError('Invalid persisted identifier')
    return value


def _time(value: str | datetime | None) -> str | None:
    if value is None:
        return None
    dt = datetime.fromisoformat(value) if isinstance(value, str) else value
    if dt.utcoffset() is None:
        raise ValueError('Persisted timestamp is not timezone-aware')
    return dt.astimezone(timezone.utc).isoformat()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _url(value: str | None) -> tuple[str | None, bool]:
    """Only fixture URLs; suppress query/fragment, never echo credentials."""
    if value is None:
        return None, False
    if len(value) > 2048 or any(c.isspace() or ord(c) < 32 for c in value) or '\\' in value:
        return None, True
    try:
        parts = urlsplit(value)
        host = parts.hostname or ''
        if (parts.scheme not in ('http', 'https') or not host.endswith('.test')
                or parts.username is not None or parts.password is not None
                or parts.port not in (None, 80 if parts.scheme == 'http' else 443)):
            return None, True
    except ValueError:
        return None, True
    return urlunsplit((parts.scheme, host, parts.path or '/', '', '')), bool(parts.query or parts.fragment)


def _short(value: str | None, limit: int = 200) -> str | None:
    if value is not None and len(value) > limit:
        raise ValueError('Persisted field exceeds export limit')
    return value


def _one(conn: Connection, sql: str, **params: Any):
    return conn.execute(text(sql), params).mappings().one_or_none()


def _bounded_json(raw: str | None) -> dict[str, Any]:
    if raw is None or len(raw.encode('utf-8')) > MAX_SNAPSHOT_BYTES:
        raise ValueError('Persisted evidence exceeds export bound')
    obj = json.loads(raw)
    if not isinstance(obj, dict):
        raise ValueError('Invalid persisted evidence')
    return obj


def _scope(row, ref: EvidenceRef, *, parent: str | None = None) -> None:
    if row['company_id'] != ref.company_id or (parent is not None and row['parent_id'] != parent):
        raise ValueError('Evidence ownership mismatch')


def _same_observation(item: dict[str, Any], ref: EvidenceRef) -> bool:
    if (item.get('evidence_id'), item.get('company_id'), item.get('audit_id')) != (
            ref.id, ref.company_id, ref.parent_id):
        raise ValueError('Evidence ownership mismatch')
    return (item.get('source_url'), _time(item.get('captured_at')), item.get('status'),
            item.get('coverage'), item.get('check_id'), item.get('check_version'),
            item.get('viewport'), item.get('artifact_id'), item.get('excerpt'), item.get('limitation')) == (
            ref.source_url, _time(ref.captured_at), ref.status, ref.coverage, ref.check_id,
            ref.version, ref.viewport, ref.artifact_id, ref.observation, ref.limitation)


class _EvidenceReader:
    """Resolve historical IDs against persisted rows without following source URLs."""
    def __init__(self, conn: Connection, artifacts: 'Artifacts | None'):
        self.conn = conn
        self.artifacts = artifacts
        self.artifact_checks: dict[str, bool] = {}
        self.artifact_bytes = 0
        self.contact_snapshots: dict[str, tuple[str, dict[str, tuple[str, dict[str, Any]]]] | None] = {}

    def _artifact(self, ref: EvidenceRef, capture: dict[str, Any]) -> bool:
        assert ref.artifact_id is not None
        if ref.artifact_id not in self.artifact_checks:
            from ..browser_audit.contracts import ArtifactRead
            meta = ArtifactRead.model_validate(capture['artifact'])
            if (meta.id, meta.company_id, meta.audit_id) != (ref.artifact_id, ref.company_id, ref.parent_id):
                raise ValueError('Artifact ownership mismatch')
            self.artifact_bytes += meta.byte_size
            if self.artifact_bytes > MAX_ARTIFACT_BYTES:
                raise ValueError('Artifact verification exceeds export bound')
            available = False
            if self.artifacts is not None:
                try:
                    self.artifacts.read(meta)
                    available = True
                except (OSError, ValueError):
                    pass
            self.artifact_checks[ref.artifact_id] = available
        return self.artifact_checks[ref.artifact_id]

    def _historical_contact(self, ref: EvidenceRef) -> tuple[str, Any]:
        """TCT-018 run-scoped evidence uses immutable observation IDs, not current IDs."""
        from ..contact_research.contracts import ContactRead, ContactUnknownRead
        run_id = ref.parent_id
        assert run_id is not None
        if run_id not in self.contact_snapshots:
            row = _one(self.conn, """SELECT r.company_id,r.supported_count,r.unknown_count,
                CASE WHEN length(CAST(s.snapshot_json AS BLOB))<=:cap THEN s.snapshot_json END AS payload,
                s.run_id AS snapshot_id FROM contact_runs r LEFT JOIN contact_run_snapshots s
                ON s.run_id=r.id WHERE r.id=:id""", id=run_id, cap=MAX_SNAPSHOT_BYTES)
            if row is None:
                self.contact_snapshots[run_id] = None
            else:
                _scope(row, ref)
                if row['snapshot_id'] is None:
                    self.contact_snapshots[run_id] = None
                else:
                    saved = _bounded_json(row['payload'])
                    supported, unknown = saved.get('items'), saved.get('unknown_items')
                    if (not isinstance(supported, list) or not isinstance(unknown, list)
                            or len(supported) != row['supported_count'] or len(unknown) != row['unknown_count']
                            or len(supported) + len(unknown) > MAX_EVIDENCE):
                        raise ValueError('Invalid historical contact snapshot bounds')
                    records = {}
                    for status, items, model in (('supported', supported, ContactRead),
                                                  ('unknown', unknown, ContactUnknownRead)):
                        for raw in items:
                            item = model.model_validate(raw)
                            if item.company_id != ref.company_id or item.id in records:
                                raise ValueError('Historical contact evidence ownership mismatch')
                            records[item.id] = (status, item.model_dump(mode='json'))
                    self.contact_snapshots[run_id] = (row['company_id'], records)
        cached = self.contact_snapshots[run_id]
        if cached is None:
            return 'missing', None
        company_id, records = cached
        if company_id != ref.company_id:
            raise ValueError('Historical contact run ownership mismatch')
        entry = records.get(ref.id)
        if entry is None:
            return 'missing', None
        status, item = entry
        if status != ref.status:
            return 'changed', None
        observed = item['last_observed_at'] if status == 'supported' else item['captured_at']
        rationale = item['relevance_reason'] if status == 'supported' else item['reason']
        same = (item['source_url'], _time(observed), rationale, '; '.join(item['limitations'])) == (
            ref.source_url, _time(ref.captured_at), ref.observation, ref.limitation)
        if not same:
            return 'changed', None
        return 'present', item if status == 'supported' else None

    def resolve(self, ref: EvidenceRef) -> tuple[str, Any]:
        conn = self.conn
        if ref.kind == 'identity':
            if ref.parent_id is None:
                row = _one(conn, 'SELECT company_id,source_url,observed_at,attribution FROM seed_evidence WHERE id=:id', id=ref.id)
                if row is None:
                    return 'missing', None
                _scope(row, ref)
                same = (row['source_url'], _time(row['observed_at']), row['attribution']) == (
                    ref.source_url, _time(ref.captured_at), ref.observation)
            else:
                row = _one(conn, '''SELECT r.company_id,o.run_id AS parent_id,o.observed_at,
                    o.resolution_note, CASE WHEN length(CAST(o.payload_json AS BLOB))<=:cap
                    THEN o.payload_json END AS payload FROM source_observations o
                    JOIN source_records r ON r.id=o.record_id WHERE o.id=:id''',
                    id=ref.id, cap=MAX_SNAPSHOT_BYTES)
                if row is None:
                    return 'missing', None
                _scope(row, ref, parent=ref.parent_id)
                payload = _bounded_json(row['payload'])
                same = (payload.get('source_url'), _time(row['observed_at']), row['resolution_note']) == (
                    ref.source_url, _time(ref.captured_at), ref.observation)
            return ('present' if same else 'changed'), None
        if ref.kind == 'http':
            if ref.parent_id is None:
                raise ValueError('HTTP evidence lacks its assessment audit reference')
            row = _one(conn, '''SELECT company_id,audit_id AS parent_id,
                CASE WHEN length(CAST(observation_json AS BLOB))<=:cap THEN observation_json END AS payload
                FROM http_audit_evidence WHERE id=:id''', id=ref.id, cap=MAX_SNAPSHOT_BYTES)
            if row is None:
                return 'missing', None
            _scope(row, ref, parent=ref.parent_id)
            return ('present' if _same_observation(_bounded_json(row['payload']), ref) else 'changed'), None
        if ref.kind == 'browser':
            if ref.artifact_id is None or ref.parent_id is None:
                raise ValueError('Browser evidence lacks its assessment artifact or audit reference')
            row = _one(conn, '''SELECT company_id,audit_id AS parent_id,
                CASE WHEN length(CAST(capture_json AS BLOB))<=:cap THEN capture_json END AS payload
                FROM browser_artifacts WHERE id=:id''', id=ref.artifact_id, cap=MAX_SNAPSHOT_BYTES)
            if row is None:
                return 'missing', None
            _scope(row, ref, parent=ref.parent_id)
            capture = _bounded_json(row['payload'])
            observations = capture.get('observations')
            if not isinstance(observations, list) or len(observations) != 5:
                raise ValueError('Invalid persisted browser observations')
            matches = [o for o in observations if isinstance(o, dict) and o.get('evidence_id') == ref.id]
            if len(matches) != 1:
                return 'missing', None
            if not _same_observation(matches[0], ref):
                return 'changed', None
            return ('present' if self._artifact(ref, capture) else 'artifact_unavailable'), None
        if ref.parent_id is not None:
            return self._historical_contact(ref)
        if ref.status == 'supported':
            row = _one(conn, '''SELECT c.id,c.company_id,c.kind,c.value,c.source_url,c.attribution,
                c.captured_at,c.first_observed_at,c.last_observed_at,c.relevance_reason,
                r.company_id AS run_company_id FROM contacts c JOIN contact_runs r ON r.id=c.run_id
                WHERE c.id=:id''', id=ref.id)
            if row is None:
                return 'missing', None
            _scope(row, ref)
            if row['run_company_id'] != ref.company_id:
                raise ValueError('Contact run ownership mismatch')
            same = (row['source_url'], _time(row['last_observed_at']), row['relevance_reason']) == (
                ref.source_url, _time(ref.captured_at), ref.observation)
            return ('present', row) if same else ('changed', None)
        if ref.status != 'unknown':
            raise ValueError('Invalid contact evidence status')
        row = _one(conn, '''SELECT u.company_id,u.source_url,u.captured_at,u.reason,
            r.company_id AS run_company_id FROM contact_unknowns u JOIN contact_runs r ON r.id=u.run_id
            WHERE u.id=:id''', id=ref.id)
        if row is None:
            return 'missing', None
        _scope(row, ref)
        if row['run_company_id'] != ref.company_id:
            raise ValueError('Contact run ownership mismatch')
        same = (row['source_url'], _time(row['captured_at']), row['reason']) == (
            ref.source_url, _time(ref.captured_at), ref.observation)
        return ('present' if same else 'changed'), None


def _contact(row) -> dict[str, Any] | None:
    from ..contact_research.extract import LIMIT, MAILBOXES, ROLES
    source, redacted = _url(row['source_url'])
    value = row['value']
    if source is None or redacted or row['attribution'] != 'Synthetic contact fixture' or len(value) > 200:
        return None
    if row['kind'] == 'role':
        if value not in ROLES:
            return None
    elif row['kind'] == 'channel':
        parts = value.split('@')
        if len(parts) != 2 or parts[0] not in MAILBOXES or parts[1] != urlsplit(source).hostname:
            return None
    else:
        return None
    return {'id': _id(row['id']), 'kind': row['kind'], 'value': value, 'source_url': source,
            'attribution': row['attribution'], 'captured_at': _time(row['captured_at']),
            'first_observed_at': _time(row['first_observed_at']), 'last_observed_at': _time(row['last_observed_at']),
            'support': 'supported', 'freshness': 'fixture_recorded', 'retention': 'synthetic_only',
            'limitations': [LIMIT]}


# Match QualificationService.page's latest distinct assessment and ranking.
# Review decisions and membership use independently scoped last events.
_SELECTION = '''WITH ranked AS (
    SELECT id,company_id,opportunity_id,evaluated_at,lower_bp,confidence_order,evidence_recency,outcome,
        ROW_NUMBER() OVER (PARTITION BY opportunity_id ORDER BY evaluated_at DESC,id DESC) AS position
    FROM opportunity_assessments WHERE {scope}
), current AS (
    SELECT a.*,
        (SELECT id FROM opportunity_reviews r WHERE r.company_id=a.company_id
         AND r.opportunity_id=a.opportunity_id AND r.disposition IN ('approved','rejected','deferred')
         ORDER BY r.created_at DESC,r.id DESC LIMIT 1) AS decision_id,
        (SELECT id FROM opportunity_reviews r WHERE r.company_id=a.company_id
         AND r.opportunity_id=a.opportunity_id AND r.disposition IN ('saved','unsaved')
         ORDER BY r.created_at DESC,r.id DESC LIMIT 1) AS membership_id
    FROM ranked a WHERE position=1
)
SELECT a.id,a.company_id,a.opportunity_id,a.outcome,a.evaluated_at,a.lower_bp,
       CASE WHEN length(CAST(s.snapshot_json AS BLOB))<=:cap THEN s.snapshot_json END AS snapshot,
       c.id AS stored_company_id,c.website_url,c.industry,c.city,c.region,c.country,
       d.id AS decision_id,d.disposition AS decision,d.created_at AS decision_at,
       m.id AS membership_id,m.disposition AS membership,m.created_at AS membership_at
FROM current a JOIN opportunity_assessments s ON s.id=a.id
LEFT JOIN companies c ON c.id=a.company_id
LEFT JOIN opportunity_reviews d ON d.id=a.decision_id
LEFT JOIN opportunity_reviews m ON m.id=a.membership_id
WHERE (:outcome IS NULL OR a.outcome=:outcome)
  AND (:human_review IS NULL OR COALESCE(d.disposition,'pending')=:human_review)
  AND (:saved IS NULL OR CASE WHEN m.disposition='saved' THEN 1 ELSE 0 END=:saved)
ORDER BY CASE a.outcome WHEN 'qualified' THEN 0 WHEN 'inconclusive' THEN 1 ELSE 2 END,
         a.lower_bp DESC,a.confidence_order,a.evidence_recency DESC,a.opportunity_id
LIMIT :limit'''


class ExportService:
    def __init__(self, engine: Engine, artifacts: 'Artifacts | None' = None):
        self.engine = engine
        self.artifacts = artifacts

    def _rows(self, conn: Connection, request: ExportRequest):
        f = request.filters
        params = dict(cap=MAX_SNAPSHOT_BYTES, limit=MAX_OPPORTUNITIES+1,
                      outcome=f.outcome if f else None, human_review=f.human_review if f else None,
                      saved=f.saved if f else None)
        if request.selection_mode == 'selected':
            query = text(_SELECTION.format(scope='opportunity_id IN :ids')).bindparams(bindparam('ids', expanding=True))
            params['ids'] = request.opportunity_ids
        else:
            query = text(_SELECTION.format(scope='(:company IS NULL OR company_id=:company)'))
            params['company'] = f.company_id if f else None
        rows = conn.execute(query, params).mappings().all()
        if len(rows) > MAX_OPPORTUNITIES:
            raise ValueError('Selection exceeds export limit; narrow the filters')
        if request.selection_mode == 'selected':
            by_id = {row['opportunity_id']: row for row in rows}
            if set(by_id) != set(request.opportunity_ids):
                raise LookupError('One or more selected opportunities do not exist')
            rows = [by_id[oid] for oid in request.opportunity_ids]
        if not rows:
            raise LookupError('No stored opportunities match the selection')
        return rows

    def _record(self, row, reader: _EvidenceReader, include_contacts: bool) -> dict[str, Any]:
        if row['snapshot'] is None:
            raise ValueError('Assessment exceeds export bound')
        op = OpportunityRead.model_validate_json(row['snapshot'])
        if ((op.id, op.assessment_id, op.company_id, op.outcome, _time(op.evaluated_at), round(op.lower*100)) !=
                (row['opportunity_id'], row['id'], row['company_id'], row['outcome'], _time(row['evaluated_at']), row['lower_bp'])
                or row['stored_company_id'] != op.company_id):
            raise ValueError('Assessment ownership or stored metadata mismatch')
        for value in (op.id, op.assessment_id, op.company_id, op.adaptive_run_id, op.contact_run_id):
            _id(value)
        if op.id != str(uuid5(NAMESPACE_URL, 'vsph:qualification:' + op.company_id + ':' + op.service_id)):
            raise ValueError('Opportunity identity does not match its company/service scope')
        if not 0 <= op.lower <= op.upper <= 100 or not 0 <= op.coverage <= 100:
            raise ValueError('Invalid stored score interval')
        if len(op.evidence) > MAX_EVIDENCE or len(op.gates) != 5 or len(op.factors) != 5:
            raise ValueError('Assessment evidence or scoring bounds exceeded')
        evidence_ids = {ref.id for ref in op.evidence}
        if len(evidence_ids) != len(op.evidence) or any(ref.company_id != op.company_id for ref in op.evidence):
            raise ValueError('Duplicate or foreign assessment evidence')
        if any(not set(item.evidence_ids) <= evidence_ids for item in [*op.gates, *op.factors]) or not set(op.adaptive_findings) <= evidence_ids:
            raise ValueError('Assessment contains dangling evidence references')
        audits = {(a.kind, a.id) for a in op.website_health}
        if (len(audits) != len(op.website_health) or len(audits) > 2
                or any(a.status not in ('completed', 'partial', 'blocked', 'error')
                       or not 0 <= a.measured_checks <= a.intended_checks <= 100 for a in op.website_health)):
            raise ValueError('Invalid assessment audit scope')
        if op.contact_run_status not in (None, 'completed', 'partial', 'blocked', 'error'):
            raise ValueError('Invalid contact run status')
        limitations = [*BASE_LIMITATIONS, *sorted(set(op.limitations) & QUALIFICATION_LIMITATIONS)]
        if set(op.limitations) - QUALIFICATION_LIMITATIONS:
            limitations.append('Additional free-text assessment limitations withheld by export policy.')
        evidence: list[dict[str, Any]] = []
        contacts: list[dict[str, Any]] = []
        for ref in op.evidence:
            for value in (ref.id, ref.parent_id, ref.artifact_id):
                _id(value)
            if ref.status not in STATUS or ref.coverage not in (None, 'measured_fixture', 'unmeasured'):
                raise ValueError('Invalid assessment evidence status')
            if ref.kind in ('http', 'browser') and (ref.kind, ref.parent_id) not in audits:
                raise ValueError('Evidence does not belong to a selected audit')
            if ref.check_id is not None and not re.fullmatch(r'A-\d{2}', ref.check_id):
                raise ValueError('Invalid assessment check ID')
            if ref.version not in (None, 'http-v1', 'browser-v1') or ref.viewport not in (None, 'desktop', 'mobile'):
                raise ValueError('Invalid assessment evidence version or viewport')
            if ref.kind == 'contact' and ref.parent_id is not None and ref.parent_id != op.contact_run_id:
                raise ValueError('Contact evidence does not belong to the selected run')
            availability, contact_row = reader.resolve(ref)
            source, redacted = _url(ref.source_url)
            evidence.append({'id': ref.id, 'company_id': ref.company_id, 'kind': ref.kind,
                             'parent_id': ref.parent_id, 'source_url': source, 'source_url_redacted': redacted,
                             'captured_at': _time(ref.captured_at), 'status': ref.status, 'coverage': ref.coverage,
                             'check_id': ref.check_id, 'version': ref.version, 'viewport': ref.viewport,
                             'artifact_id': ref.artifact_id, 'availability': availability})
            if include_contacts and contact_row is not None:
                item = _contact(contact_row)
                if item is not None:
                    contacts.append(item)
                else:
                    limitations.append('A supported contact record did not satisfy the export allowlist.')
        if len(contacts) > MAX_CONTACTS:
            raise ValueError('Contact export bound exceeded')
        if any(e['availability'] != 'present' for e in evidence):
            limitations.append('Some historical evidence is missing, changed or its artifact is unavailable; no newer evidence substituted.')
        if any(e['source_url_redacted'] for e in evidence):
            limitations.append('Unsafe URLs or query/fragment portions withheld.')
        if include_contacts and not contacts:
            limitations.append('No supported assessment-linked contact values were available for export.')
        website, redacted = _url(row['website_url'])
        if redacted:
            limitations.append('Current profile website URL or query/fragment portions withheld.')
        expected_rubric = op.qualification_rules.rubric_version if op.qualification_rules else 'qualification-fixture-v1'
        if op.rubric_version != expected_rubric or op.service_label != 'Website modernization (provisional)':
            raise ValueError('Unsupported stored qualification version')
        for factor in op.factors:
            if factor.name not in ('improvement_need','service_fit','commercial_potential','contact_availability','evidence_quality'):
                raise ValueError('Unsupported score factor')
            if not 0 <= factor.weight <= 100 or (factor.value is not None and not 0 <= factor.value <= 100):
                raise ValueError('Invalid stored score factor')
        if op.qualification_rules and {f.name: f.weight for f in op.factors} != op.qualification_rules.weights.model_dump():
            raise ValueError('Stored factor weights do not match qualification provenance')
        review = {'disposition': row['decision'] or 'pending', 'decision_id': _id(row['decision_id']),
                  'decision_at': _time(row['decision_at']), 'saved': row['membership'] == 'saved',
                  'membership_id': _id(row['membership_id']), 'membership_at': _time(row['membership_at'])}
        return {
            'opportunity_id': op.id, 'assessment_id': op.assessment_id, 'scope': op.scope,
            'company': {'id': op.company_id, 'business_name': _short(op.business_name),
                        'website_url': website, 'industry': _short(row['industry']), 'city': _short(row['city']),
                        'region': _short(row['region']), 'country': _short(row['country'])},
            'service_id': op.service_id, 'service_label': op.service_label, 'outcome': op.outcome.value,
            'priority': op.priority.value, 'lower': op.lower, 'upper': op.upper, 'coverage': op.coverage,
            'confidence': op.confidence.value, 'sales_intent': op.sales_intent,
            'service_rationale': op.service_rationale if op.service_rationale in RATIONALES else None,
            'confidence_reason': op.confidence_reason if op.confidence_reason in RATIONALES else None,
            'contact_availability': op.contact_availability, 'review': review,
            'gates': [{'gate': g.gate.value, 'status': g.status.value, 'evidence_ids': g.evidence_ids} for g in op.gates],
            'factors': [{'name': f.name, 'weight': f.weight, 'value': f.value, 'evidence_ids': f.evidence_ids,
                         'rationale': f.rationale if f.rationale in RATIONALES else None} for f in op.factors],
            'evidence': evidence,
            'website_health': [{'id': _id(a.id), 'kind': a.kind, 'status': a.status,
                                'measured_checks': a.measured_checks, 'intended_checks': a.intended_checks,
                                'completed_at': _time(a.completed_at)} for a in op.website_health],
            'adaptive_run_id': op.adaptive_run_id, 'adaptive_findings': op.adaptive_findings,
            'contact_run_id': op.contact_run_id, 'contact_run_status': op.contact_run_status,
            'evidence_recency': _time(op.evidence_recency), 'evaluated_at': _time(op.evaluated_at),
            'rubric_version': op.rubric_version,
            'qualification_rules': op.qualification_rules.model_dump(mode='json') if op.qualification_rules else None,
            'mapping_version': op.mapping_version, 'policy_version': op.policy_version,
            'contacts': contacts if include_contacts else None, 'limitations': sorted(set(limitations)),
        }

    def _document(self, request: ExportRequest) -> dict[str, Any]:
        with self.engine.connect() as conn:
            conn.exec_driver_sql('BEGIN')
            reader = _EvidenceReader(conn, self.artifacts)
            rows = self._rows(conn, request)
            records = []
            size = 0
            for row in rows:
                record = self._record(row, reader, request.include_contacts)
                size += len(canonical(record).encode('utf-8'))
                if size > MAX_EXPORT_BYTES:
                    raise ValueError('Selection exceeds export byte limit; narrow the filters')
                records.append(record)
        selection = request.model_dump(mode='json')
        selection['order'] = 'selected_order' if request.selection_mode == 'selected' else 'qualification_rank'
        selection['count'] = len(records)
        selection['contact_count'] = sum(len(r['contacts'] or []) for r in records)
        return {'schema_version': 1, 'selection': selection, 'records': records}

    @staticmethod
    def _digest(document: dict[str, Any]) -> str:
        return hashlib.sha256(canonical(document).encode('utf-8')).hexdigest()

    def preview(self, request: ExportRequest) -> dict[str, Any]:
        request = ExportRequest.model_validate(request.model_dump())
        document = self._document(request)
        preview = {**document, 'preview_digest': self._digest(document), 'previewed_at': _now(),
                   'csv_columns': list(CSV_COLUMNS) if request.format in ('csv', 'xlsx') else None,
                   'limits': {'opportunities': MAX_OPPORTUNITIES, 'export_bytes': MAX_EXPORT_BYTES,
                              'evidence_per_opportunity': MAX_EVIDENCE, 'contacts_per_opportunity': MAX_CONTACTS}}
        if len(canonical(preview).encode('utf-8')) > MAX_EXPORT_BYTES:
            raise ValueError('Preview exceeds byte limit')
        # Check that the selected format can actually be serialized before confirmation.
        serialize({**document, 'exported_at': preview['previewed_at']}, request.format)
        return preview

    def generate(self, confirmation: ExportConfirmation) -> ExportPayload:
        # Resolve and serialize a single snapshot; do not re-read after checking the digest.
        confirmation = ExportConfirmation.model_validate(confirmation.model_dump())
        try:
            document = self._document(confirmation.request)
        except LookupError as exc:
            raise StalePreview('Selection no longer available; refresh the preview') from exc
        if self._digest(document) != confirmation.preview_digest:
            raise StalePreview('Export contents changed; refresh the preview')
        format = confirmation.request.format
        data = serialize({**document, 'exported_at': _now()}, format)
        return ExportPayload(data, f'vsph-opportunities.{format}',
                             'text/csv' if format == 'csv' else 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' if format == 'xlsx' else 'application/json')
