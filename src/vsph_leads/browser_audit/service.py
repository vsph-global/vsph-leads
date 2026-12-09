"""Shared synchronous application service; the HTTP screen remains a prerequisite."""
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import os
from pathlib import Path
from subprocess import TimeoutExpired
from threading import Lock
from uuid import NAMESPACE_URL, uuid5

from sqlalchemy import MetaData, Table, func, select
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

from ..discovery.service import DiscoveryService
from ..http_audit.service import AuditService, eligibility
from ..http_audit.transport import TARGET
from .artifacts import Artifacts, regular
from .contracts import (ArtifactRead, BrowserAuditRead, BrowserObservation, BrowserPage,
                        BrowserRequest, CaptureRead, Measurement)
from .worker import capture_bounded
from .capture import CAMPAIGN_BROWSER_FIXTURES, fixture_allowed

_HEAVY = Lock()
LIMITATIONS = [
    'Controlled in-memory Aster Forge fixture, not a real company website or a network navigation.',
    'Desktop and mobile Chromium contexts; mobile viewport/touch emulation, not a physical device.',
    'Offline context, deny-all routes, restricted fixture CSP, no live browser mode; production egress not verified.',
    'Navigation samples render fixed destination documents; 403/404 cases are recorded fixture statuses.',
    'Resource entries and elapsed time describe this synthetic session only; no real-user metrics, Lighthouse or accessibility certification.',
    'No purchase intent, service qualification, health score or form submission.',
]


def identifier(value: str) -> str:
    return str(uuid5(NAMESPACE_URL,value))


@contextmanager
def heavy_slot(db: Path):
    """One heavy audit per process and configured workspace across CLI/API."""
    if not _HEAVY.acquire(blocking=False):
        raise ValueError('Browser audit already running')
    fd=None
    locked=False
    try:
        db=db.resolve()
        path=db.parent/(db.name+'.browser.lock')
        if path.is_symlink():
            raise ValueError('Unsafe browser lock path')
        fd=os.open(path,os.O_CREAT|os.O_RDWR|getattr(os,'O_NOFOLLOW',0),0o600)
        if not regular(os.fstat(fd)):
            raise ValueError('Unsafe browser lock')
        try:
            if os.name=='nt':
                import msvcrt
                msvcrt.locking(fd,msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
            locked=True
        except OSError as exc:
            raise ValueError('Browser audit already running for this workspace') from exc
        yield
    finally:
        try:
            if fd is not None:
                try:
                    if locked:
                        if os.name=='nt':
                            import msvcrt
                            os.lseek(fd,0,os.SEEK_SET)
                            msvcrt.locking(fd,msvcrt.LK_UNLCK,1)
                        else:
                            import fcntl
                            fcntl.flock(fd,fcntl.LOCK_UN)
                finally:
                    os.close(fd)
        finally:
            _HEAVY.release()


def observations(a: ArtifactRead, m: Measurement) -> list[BrowserObservation]:
    overflow=max(0,m.scroll_width-m.client_width)
    nav=m.sampled_navigation
    statuses={n.status for n in nav}
    nav_status=('finding' if 'finding' in statuses else 'blocked' if 'blocked' in statuses
                else 'pass' if 'pass' in statuses else 'unknown')
    rows=[
        ('A-06','finding' if overflow>1 else 'pass',
         f'Document width {m.scroll_width}px; client width {m.client_width}px; excess {overflow}px; '
         f'{m.scrollable_containers} intentionally scrollable container(s) detected.',
         'Document-wide overflow only; viewport emulation, not a complete usability assessment.'),
        ('A-07',nav_status,
         '; '.join(f'{n.status}: {n.reason}' for n in nav)[:512] or 'No eligible sampled links.',
         'Fixed documents rendered in memory; recorded unavailable destinations are not live responses.'),
        ('A-08','unknown',
         f'{m.resource_entries} browser resource entries; {m.elapsed_ms} ms synthetic viewport session.',
         'No lab performance threshold, asset transfer or real-user performance measured.'),
        ('A-09','not_run','Automated accessibility rules not run.',
         'No accessibility or compliance claim.'),
        ('A-10','pass' if m.enquiry_visible else 'unknown',
         'Visible contact link observed.' if m.enquiry_visible else 'No eligible visible enquiry link in this sample.',
         'Presence only; no form submission, reachability or contact verification.'),
    ]
    return [BrowserObservation(evidence_id=identifier(f'{a.id}:{check}'),audit_id=a.audit_id,
              company_id=a.company_id,check_id=check,viewport=m.viewport,status=status,source_url=m.source_url,
              captured_at=m.captured_at,excerpt=excerpt,limitation=limitation,
              coverage='measured_fixture' if status in ('pass','finding') else 'unmeasured',artifact_id=a.id)
            for check,status,excerpt,limitation in rows]


class BrowserAuditService:
    def __init__(self, engine: Engine, discovery: DiscoveryService, http: AuditService, db: Path):
        self.engine,self.discovery,self.http=engine,discovery,http
        self.db=db
        self.storage=Artifacts(db)
        meta=MetaData()
        self.audits=Table('browser_audits',meta,autoload_with=engine)
        self.artifacts=Table('browser_artifacts',meta,autoload_with=engine)

    def _eligibility(self, company_id):
        company=self.discovery.get(company_id)
        if company is None: raise LookupError('Company not found')
        target = eligibility(company)
        if (target.status == 'supported_fixture' and target.target != TARGET
                and target.target not in CAMPAIGN_BROWSER_FIXTURES):
            return target.model_copy(update={'status': 'candidate_unverified',
                'reason': 'Browser recording is not available for this synthetic target.'})
        return target

    def _read(self, conn, raw: str, company_id: str, audit_id: str) -> BrowserAuditRead:
        import json
        record=json.loads(raw)
        if (record.get('company_id'),record.get('id'))!=(company_id,audit_id):
            raise ValueError('Audit scope mismatch')
        a=self.artifacts.c
        rows=conn.execute(select(a.id,a.capture_json).where(a.audit_id==record['id'],
            a.company_id==record['company_id']).order_by(a.ordinal)).all()
        captures=[]
        for row in rows:
            capture=CaptureRead.model_validate_json(row.capture_json)
            if capture.artifact.id!=row.id: raise ValueError('Artifact record mismatch')
            captures.append(capture)
        return BrowserAuditRead.model_validate({**record,'captures':captures})

    def _existing(self, conn, company_id, audit_id, spec):
        row=conn.execute(select(self.audits.c.request_json,self.audits.c.result_json)
                         .where(self.audits.c.id==audit_id,self.audits.c.company_id==company_id)).one_or_none()
        if row:
            if BrowserRequest.model_validate_json(row.request_json)!=spec:
                raise ValueError('Request ID reused with different configuration')
            return self._read(conn,row.result_json,company_id,audit_id)
        return None

    def run(self, company_id: str, spec: BrowserRequest) -> BrowserAuditRead:
        if not spec.confirmed: raise ValueError('Explicit synthetic confirmation required')
        target=self._eligibility(company_id)
        if target.status!='supported_fixture' or target.target is None:
            raise ValueError(target.reason)
        if not fixture_allowed(spec.fixture, target.target):
            raise ValueError('Browser fixture not available for selected target.')
        parent=self.http.get_evidence(company_id,spec.http_audit_id,spec.http_evidence_id)
        if parent.check_id!='A-01' or parent.status!='pass' or parent.source_url!=target.target:
            raise ValueError('Passing scoped HTTP homepage evidence required')
        audit_id=identifier(f'vsph:browser-audit:v1:{company_id}:{spec.request_id}')
        with self.engine.connect() as conn:
            existing=self._existing(conn,company_id,audit_id,spec)
            if existing: return existing
        with heavy_slot(self.db):
            with self.engine.connect() as conn:
                existing=self._existing(conn,company_id,audit_id,spec)
                if existing: return existing
            started=datetime.now(timezone.utc)
            captures=[]
            images=[]
            limits=list(LIMITATIONS)
            if target.target != TARGET:
                limits[0] = 'Controlled company-specific in-memory campaign fixture, not a real company website or a network navigation.'
            try:
                raw=capture_bounded(spec.fixture,target.target)
                for item in raw:
                    m=Measurement.model_validate(item.measurement)
                    if m.source_url != target.target:
                        raise ValueError('Browser renderer returned a foreign target')
                    a=ArtifactRead(id=identifier(f'{audit_id}:{m.viewport}:png'),audit_id=audit_id,
                        company_id=company_id,viewport=m.viewport,captured_at=m.captured_at,
                        byte_size=len(item.png),sha256=hashlib.sha256(item.png).hexdigest())
                    captures.append(CaptureRead(measurement=m,artifact=a,observations=observations(a,m)))
                    images.append((a,item.png))
                status='partial' if any(o.status in ('blocked','error','unknown') and o.check_id in ('A-06','A-07','A-10')
                                       for c in captures for o in c.observations) else 'completed'
            except (OSError,RuntimeError,ValueError,ImportError,TimeoutExpired,KeyError,TypeError):
                captures=[]
                images=[]
                status='error'
                limits.append('Browser capture unavailable, invalid or timed out; no website defect inferred. Check installed Chromium and local permissions.')
            result=BrowserAuditRead(id=audit_id,company_id=company_id,http_audit_id=spec.http_audit_id,
                http_evidence_id=spec.http_evidence_id,website_target=target.target,fixture=spec.fixture,
                started_at=started,completed_at=datetime.now(timezone.utc),status=status,limitations=limits,captures=captures)
            try:
                with self.engine.connect() as conn:
                    conn.exec_driver_sql('BEGIN IMMEDIATE')
                    existing=self._existing(conn,company_id,audit_id,spec)
                    if existing: return existing
                    if images:
                        self.storage.reconcile(set(conn.execute(select(self.artifacts.c.id)).scalars()),
                                               sum(a.byte_size for a,_ in images))
                        for a,png in images: self.storage.write(a,png)
                    conn.execute(self.audits.insert().values(id=audit_id,company_id=company_id,
                        http_audit_id=spec.http_audit_id,request_json=spec.model_dump_json(),
                        result_json=result.model_dump_json(exclude={'captures'}),completed_at=result.completed_at.isoformat()))
                    if captures:
                        conn.execute(self.artifacts.insert(),[dict(id=c.artifact.id,audit_id=audit_id,
                            company_id=company_id,ordinal=i,capture_json=c.model_dump_json()) for i,c in enumerate(captures)])
                    conn.commit()
            except Exception:
                # Re-read committed ownership after rollback; never delete a committed PNG on ambiguous commit.
                if images and self.storage.root.is_dir():
                    try:
                        with self.engine.connect() as conn:
                            conn.exec_driver_sql('BEGIN IMMEDIATE')
                            committed=set(conn.execute(select(self.artifacts.c.id)).scalars())
                            self.storage.reconcile(committed,0)
                            conn.commit()
                    except (OSError,ValueError,RuntimeError,SQLAlchemyError):
                        pass
                raise
            return result

    def history(self,company_id: str,limit: int=10,offset: int=0) -> BrowserPage:
        if not 1<=limit<=20 or not 0<=offset<=10000:
            raise ValueError('Invalid history bounds')
        target=self._eligibility(company_id)
        q=select(self.audits.c.id,self.audits.c.result_json).where(self.audits.c.company_id==company_id)
        with self.engine.connect() as conn:
            conn.exec_driver_sql('BEGIN')
            total=conn.execute(select(func.count()).select_from(q.subquery())).scalar_one()
            rows=conn.execute(q.order_by(self.audits.c.completed_at.desc(),self.audits.c.id)
                              .limit(limit).offset(offset)).all()
            items=[self._read(conn,row.result_json,company_id,row.id) for row in rows]
        return BrowserPage(eligibility=target,items=items,total=total,limit=limit,offset=offset)

    def _audit(self,company_id,audit_id):
        with self.engine.connect() as conn:
            conn.exec_driver_sql('BEGIN')
            raw=conn.execute(select(self.audits.c.result_json).where(
                self.audits.c.company_id==company_id,self.audits.c.id==audit_id)).scalar_one_or_none()
            if raw is None: raise LookupError('Browser audit not found')
            audit=self._read(conn,raw,company_id,audit_id)
        if (audit.company_id,audit.id)!=(company_id,audit_id): raise ValueError('Audit scope mismatch')
        return audit

    def get_evidence(self,company_id: str,audit_id: str,evidence_id: str) -> BrowserObservation:
        for c in self._audit(company_id,audit_id).captures:
            for o in c.observations:
                if o.evidence_id==evidence_id: return o
        raise LookupError('Browser evidence not found')

    def get_artifact(self,company_id: str,audit_id: str,artifact_id: str) -> bytes:
        for c in self._audit(company_id,audit_id).captures:
            if c.artifact.id==artifact_id: return self.storage.read(c.artifact)
        raise LookupError('Browser artifact not found')
