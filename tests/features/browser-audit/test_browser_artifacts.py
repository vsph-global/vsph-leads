import base64
import hashlib
from datetime import datetime,timezone
from uuid import uuid4

import pytest

from vsph_leads.browser_audit.artifacts import Artifacts
from vsph_leads.browser_audit.contracts import ArtifactRead

PNG=base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+Xn1sAAAAASUVORK5CYII=')


def metadata():
    return ArtifactRead(id=str(uuid4()),audit_id=str(uuid4()),company_id=str(uuid4()),viewport='desktop',
                        captured_at=datetime.now(timezone.utc),byte_size=len(PNG),sha256=hashlib.sha256(PNG).hexdigest())


def test_artifact_integrity_quota_cleanup_and_paths(tmp_path,monkeypatch):
    store=Artifacts(tmp_path/'workspace.db')
    a=metadata()
    for invalid in ('../outside','/etc/passwd','bad','..'):
        with pytest.raises(ValueError): store.path(invalid)
    store.reconcile(set(),len(PNG))
    with pytest.raises(ValueError): store.write(a,b'not png')
    store.write(a,PNG)
    assert store.read(a)==PNG
    with pytest.raises(ValueError): store.write(a,PNG)
    orphan=metadata();store.write(orphan,PNG)
    partial=store.path(str(uuid4()),'tmp');partial.write_bytes(b'partial')
    store.reconcile({a.id},0)
    assert set(store.root.iterdir())=={store.path(a.id)}
    monkeypatch.setattr('vsph_leads.browser_audit.artifacts.MAX_STORAGE',len(PNG))
    with pytest.raises(ValueError,match='quota'): store.reconcile({a.id},1)
    store.path(a.id).write_bytes(b'x'*len(PNG))
    with pytest.raises(ValueError): store.read(a)


def test_symlink_rejected(tmp_path):
    store=Artifacts(tmp_path/'workspace.db')
    a=metadata();store.reconcile(set(),0)
    outside=tmp_path/'unrelated.png';outside.write_bytes(PNG)
    try: store.path(a.id).symlink_to(outside)
    except OSError: pytest.skip('Symlink creation unavailable on this host')
    with pytest.raises(ValueError): store.read(a)
    with pytest.raises(ValueError): store.reconcile(set(),0)
    assert outside.read_bytes()==PNG
