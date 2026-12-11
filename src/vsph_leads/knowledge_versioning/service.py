"""Versioned knowledge management: service catalog, exclusion, targeting and
qualification rule definitions with operator approval and immutable history."""
import hashlib
import json
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.engine import Engine

from .contracts import (ApproveKnowledgeRequest, EffectPreview, KnowledgePage,
                        KnowledgeVersionRead, ProposeKnowledgeRequest)

from ..qualification.rules import validate_rule_content

LIMIT_MAX = 100
OFFSET_MAX = 10000

VALID_KINDS = frozenset({
    'service_catalog', 'exclusion_rules', 'targeting_rules',
    'qualification_rules',
})


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat()


def _digest(content: dict) -> str:
    return hashlib.sha256(
        json.dumps(content, sort_keys=True, separators=(',', ':'), allow_nan=False).encode('utf-8')
    ).hexdigest()


def _validate_content(kind: str, content: dict, content_schema: str) -> None:
    """Kind-specific content validation; invalid rules are rejected."""
    if kind == 'service_catalog':
        services = content.get('services')
        if not isinstance(services, list) or not services:
            raise ValueError('service_catalog requires a non-empty services list.')
        for item in services:
            if not isinstance(item, dict) or not isinstance(item.get('id'), str) \
                    or not isinstance(item.get('name'), str) or not item['id'] or not item['name']:
                raise ValueError('Each service requires id and name strings.')
    elif kind == 'exclusion_rules':
        rules = content.get('rules')
        if not isinstance(rules, list) or not rules:
            raise ValueError('exclusion_rules requires a non-empty rules list.')
        for item in rules:
            if not isinstance(item, dict) or not isinstance(item.get('id'), str) \
                    or not isinstance(item.get('pattern'), str) \
                    or not isinstance(item.get('reason'), str):
                raise ValueError('Each exclusion rule requires id, pattern and reason strings.')
    elif kind == 'targeting_rules':
        sectors = content.get('sectors')
        if not isinstance(sectors, list) or not sectors or not all(
                isinstance(s, str) and s for s in sectors):
            raise ValueError('targeting_rules requires a non-empty sectors list of strings.')
    elif kind == 'qualification_rules':
        validate_rule_content(content, content_schema)
    else:
        raise ValueError(f'Unknown knowledge kind: {kind}')


class KnowledgeService:
    def __init__(self, engine: Engine):
        self.engine = engine

    def _row(self, row) -> KnowledgeVersionRead:
        return KnowledgeVersionRead(
            id=row.id, kind=row.kind, version=row.version,
            content=json.loads(row.content_json), content_schema=row.content_schema,
            digest=row.digest, approval_status=row.approval_status,
            operator=row.operator,
            created_at=datetime.fromisoformat(row.created_at),
            approved_at=datetime.fromisoformat(row.approved_at) if row.approved_at else None,
        )

    def list_versions(self, kind: str, limit: int = 50,
                      offset: int = 0) -> tuple[list[KnowledgeVersionRead], int]:
        if kind not in VALID_KINDS:
            raise ValueError(f'Unknown knowledge kind: {kind}')
        if not 1 <= limit <= LIMIT_MAX or not 0 <= offset <= OFFSET_MAX:
            raise ValueError('Invalid version page bounds.')
        with self.engine.connect() as connection:
            connection.exec_driver_sql('BEGIN')
            total = connection.execute(text(
                'SELECT COUNT(*) FROM knowledge_versions WHERE kind = :k'), {'k': kind}).scalar_one()
            rows = connection.execute(text(
                'SELECT id, kind, version, content_json, content_schema, digest,'
                ' approval_status, operator, created_at, approved_at'
                ' FROM knowledge_versions WHERE kind = :k'
                ' ORDER BY version DESC, created_at DESC, id'
                ' LIMIT :l OFFSET :o'),
                {'k': kind, 'l': limit, 'o': offset}).mappings().all()
            connection.commit()
        return [self._row(row) for row in rows], total

    def get_version(self, kind: str, version: int) -> KnowledgeVersionRead | None:
        if kind not in VALID_KINDS:
            raise ValueError(f'Unknown knowledge kind: {kind}')
        if type(version) is not int or version < 1:
            raise ValueError('A valid version number is required.')
        with self.engine.connect() as connection:
            connection.exec_driver_sql('BEGIN')
            row = connection.execute(text(
                'SELECT id, kind, version, content_json, content_schema, digest,'
                ' approval_status, operator, created_at, approved_at'
                ' FROM knowledge_versions WHERE kind = :k AND version = :v'),
                {'k': kind, 'v': version}).mappings().one_or_none()
            connection.commit()
        return None if row is None else self._row(row)

    def propose_version(self, kind: str, request: ProposeKnowledgeRequest) -> KnowledgeVersionRead:
        if kind not in VALID_KINDS:
            raise ValueError(f'Unknown knowledge kind: {kind}')
        if request.kind != kind:
            raise ValueError('Request kind does not match the target kind.')
        _validate_content(kind, request.content, request.content_schema)
        digest = _digest(request.content)
        with self.engine.begin() as connection:
            current = connection.execute(text(
                'SELECT COALESCE(MAX(version), 0) FROM knowledge_versions WHERE kind = :k'),
                {'k': kind}).scalar_one()
            next_version = current + 1
            row_id = str(uuid4())
            stamp = _iso(_now())
            connection.execute(text("""
                INSERT INTO knowledge_versions
                (id, kind, version, content_json, content_schema, digest,
                 approval_status, operator, created_at, approved_at)
                VALUES (:id, :kind, :version, :content, :schema, :digest,
                        'pending', :operator, :stamp, NULL)
            """), dict(id=row_id, kind=kind, version=next_version,
                       content=json.dumps(request.content, sort_keys=True),
                       schema=request.content_schema, digest=digest,
                       operator=request.operator, stamp=stamp))
        return self.get_version(kind, next_version) or KnowledgeVersionRead(
            id=row_id, kind=kind, version=next_version, content=request.content,
            content_schema=request.content_schema, digest=digest,
            approval_status='pending', operator=request.operator,
            created_at=_now(), approved_at=None)

    def approve_version(self, kind: str, version: int,
                        request: ApproveKnowledgeRequest) -> KnowledgeVersionRead:
        if kind not in VALID_KINDS:
            raise ValueError(f'Unknown knowledge kind: {kind}')
        if type(version) is not int or version < 1:
            raise ValueError('A valid version number is required.')
        with self.engine.begin() as connection:
            row = connection.execute(text(
                'SELECT id, approval_status, content_json, content_schema, digest FROM knowledge_versions'
                ' WHERE kind = :k AND version = :v'),
                {'k': kind, 'v': version}).mappings().one_or_none()
            if row is None:
                raise LookupError('Knowledge version not found.')
            content = json.loads(row.content_json)
            _validate_content(kind, content, row.content_schema)
            if _digest(content) != row.digest:
                raise ValueError('Stored knowledge digest mismatch.')
            if row.approval_status == 'approved':
                raise ValueError('Knowledge version is already approved.')
            connection.execute(text("""
                UPDATE knowledge_versions
                SET approval_status = 'superseded'
                WHERE kind = :k AND approval_status = 'approved'
            """), {'k': kind})
            connection.execute(text("""
                UPDATE knowledge_versions
                SET approval_status = 'approved', approved_at = :stamp
                WHERE id = :id
            """), dict(id=row.id, stamp=_iso(_now())))
        return self.get_version(kind, version) or KnowledgeVersionRead(
            id=row.id, kind=kind, version=version,
            content={}, content_schema='', digest='', approval_status='approved',
            operator=request.operator, created_at=_now(), approved_at=_now())

    def preview_effect(self, kind: str) -> EffectPreview:
        if kind not in VALID_KINDS:
            raise ValueError(f'Unknown knowledge kind: {kind}')
        with self.engine.connect() as connection:
            connection.exec_driver_sql('BEGIN')
            current = connection.execute(text(
                'SELECT version FROM knowledge_versions'
                ' WHERE kind = :k AND approval_status = \'approved\''
                ' ORDER BY version DESC LIMIT 1'), {'k': kind}).scalar_one_or_none()
            assessment_count = connection.execute(text(
                'SELECT COUNT(*) FROM opportunity_assessments')).scalar_one()
            connection.commit()
        if kind == 'qualification_rules':
            recompute = assessment_count > 0
            return EffectPreview(
                kind=kind,
                affected_scope='Stored opportunity assessments and qualification gates.',
                impact_summary=('Recompute would re-run qualification against the proposed rules '
                                'and refresh review_state for affected opportunities.') if recompute
                                else 'No stored opportunity assessments to recompute.',
                recompute_required=recompute)
        if kind == 'service_catalog':
            return EffectPreview(
                kind=kind,
                affected_scope='Campaign service mapping and opportunity service fit.',
                impact_summary='Campaigns would map opportunities to the proposed service catalog on next launch.',
                recompute_required=False)
        if kind == 'exclusion_rules':
            return EffectPreview(
                kind=kind,
                affected_scope='Candidate discovery and opportunity eligibility.',
                impact_summary='Excluded patterns would filter candidates before audit and qualification stages.',
                recompute_required=False)
        if kind == 'targeting_rules':
            return EffectPreview(
                kind=kind,
                affected_scope='Candidate discovery scope (sectors, geography, size).',
                impact_summary='Targeting rules would narrow the discovered candidate set for future campaigns.',
                recompute_required=False)
        return EffectPreview(
            kind=kind, affected_scope='Unknown knowledge kind.',
            impact_summary='No effect preview defined for this kind.', recompute_required=False)
