"""Short-lived parent step ownership, fenced in every mutation transaction."""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from sqlalchemy import text

from .store import CampaignConflict, CampaignStore


TERMINAL = frozenset(('completed', 'partial', 'cancelled', 'failed'))


class StaleCampaignLease(CampaignConflict):
    pass


@dataclass(frozen=True)
class ParentLease:
    run_id: str
    owner: str
    token: int


def _now():
    return datetime.now(timezone.utc)


def check_lease(conn, run_id: str, lease: ParentLease | None) -> None:
    row = conn.execute(text("""
        SELECT r.lease_owner,r.lease_expires_at,r.fencing_token,
            EXISTS(SELECT 1 FROM campaign_activations a WHERE a.campaign_run_id=r.id) AS activated
        FROM campaign_runs r WHERE r.id=:id
    """), {'id': run_id}).mappings().one()
    if lease is None:
        if row['activated'] or row['lease_owner'] is not None:
            raise StaleCampaignLease('Activated campaign requires a parent step lease.')
        return
    if (not row['activated'] or lease.run_id != run_id or row['lease_owner'] != lease.owner
            or row['fencing_token'] != lease.token or row['lease_expires_at'] is None
            or datetime.fromisoformat(row['lease_expires_at']) <= _now()):
        raise StaleCampaignLease('Parent step lease is stale.')


def claim(store: CampaignStore, run_id: str, seconds: int = 30) -> ParentLease | None:
    if type(seconds) is not int or not 1 <= seconds <= 300:
        raise ValueError('Invalid parent lease duration.')
    with store._write() as conn:
        row = conn.execute(text("""
            SELECT r.*, EXISTS(SELECT 1 FROM campaign_activations a
                WHERE a.campaign_run_id=r.id) AS activated
            FROM campaign_runs r WHERE r.id=:id
        """), {'id': run_id}).mappings().one_or_none()
        if row is None:
            raise LookupError('Campaign run not found.')
        if not row['activated']:
            raise CampaignConflict('Campaign is not activated.')
        if row['status'] in TERMINAL:
            return None
        now = _now()
        if row['lease_owner'] is not None and row['lease_expires_at'] is not None and (
                datetime.fromisoformat(row['lease_expires_at']) > now):
            return None
        lease = ParentLease(run_id, 'parent-' + uuid4().hex, row['fencing_token'] + 1)
        conn.execute(text("""
            UPDATE campaign_runs SET lease_owner=:owner, lease_expires_at=:expiry,
                fencing_token=:token WHERE id=:id
        """), dict(id=run_id, owner=lease.owner, token=lease.token,
                   expiry=(now + timedelta(seconds=seconds)).isoformat()))
        if row['lease_owner'] is not None:
            from .discovery_stage import append_event
            append_event(conn, run_id, 'RECOVERY_STARTED', {'fencing_token': lease.token}, now.isoformat())
        return lease


def release(store: CampaignStore, lease: ParentLease) -> None:
    # A stale worker cannot clear a replacement lease or mutate a terminal run.
    with store._write() as conn:
        conn.execute(text("""
            UPDATE campaign_runs SET lease_owner=NULL, lease_expires_at=NULL
            WHERE id=:id AND lease_owner=:owner AND fencing_token=:token
            AND status NOT IN ('completed','partial','cancelled','failed')
        """), dict(id=lease.run_id, owner=lease.owner, token=lease.token))
