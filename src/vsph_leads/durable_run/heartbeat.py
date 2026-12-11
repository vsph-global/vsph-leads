"""A heartbeat records worker-loop progress, not proof that a PID is alive."""
from datetime import datetime, timedelta, timezone
from sqlalchemy import text
from sqlalchemy.engine import Engine

STALE_SECONDS = 60


def publish(engine: Engine, instance_id: str, state: str) -> None:
    if state not in ('working', 'idle', 'stopped'):
        raise ValueError('Invalid worker heartbeat state')
    now = datetime.now(timezone.utc)
    with engine.begin() as conn:
        conn.execute(text("""
            INSERT INTO worker_heartbeats(instance_id,state,heartbeat_at)
            VALUES (:id,:state,:stamp)
            ON CONFLICT(instance_id) DO UPDATE SET
                state=excluded.state, heartbeat_at=excluded.heartbeat_at
        """), dict(id=instance_id, state=state, stamp=now.isoformat()))
        conn.execute(text('DELETE FROM worker_heartbeats WHERE heartbeat_at < :cutoff'),
                     {'cutoff': (now - timedelta(days=1)).isoformat()})
