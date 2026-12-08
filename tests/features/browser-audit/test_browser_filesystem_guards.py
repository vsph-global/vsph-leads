"""Artifact aliasing and failed exclusive creation against real filesystems."""
import base64
import hashlib
from datetime import datetime, timezone
import os
import subprocess
from uuid import uuid4

import pytest

from vsph_leads.browser_audit.artifacts import Artifacts
from vsph_leads.browser_audit.contracts import ArtifactRead

PNG=base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+Xn1sAAAAASUVORK5CYII=')


def metadata():
    return ArtifactRead(id=str(uuid4()), audit_id=str(uuid4()), company_id=str(uuid4()),
        viewport='desktop', captured_at=datetime.now(timezone.utc), byte_size=len(PNG),
        sha256=hashlib.sha256(PNG).hexdigest())


def test_hardlink_to_unrelated_file_rejected(tmp_path):
    store=Artifacts(tmp_path/'workspace.db')
    store.reconcile(set(),0)
    a=metadata()
    outside=tmp_path/'unrelated.png'
    outside.write_bytes(PNG)
    os.link(outside,store.path(a.id))
    with pytest.raises(ValueError): store.read(a)
    with pytest.raises(ValueError): store.reconcile(set(),0)
    assert outside.read_bytes()==PNG
    assert store.path(a.id).exists()


def test_failed_exclusive_create_does_not_unlink_existing_temp(tmp_path):
    store=Artifacts(tmp_path/'workspace.db')
    store.reconcile(set(),0)
    a=metadata()
    existing=store.path(a.id,'tmp')
    existing.write_bytes(b'previous partial')
    with pytest.raises(FileExistsError): store.write(a,PNG)
    assert existing.read_bytes()==b'previous partial'
    assert not store.path(a.id).exists()


def test_managed_root_alias_rejected(tmp_path):
    store=Artifacts(tmp_path/'workspace.db')
    a=metadata()
    outside=tmp_path/'unrelated-directory'
    outside.mkdir()
    unrelated=outside/(a.id+'.png')
    unrelated.write_bytes(PNG)
    if os.name=='nt':
        # Directory junctions do not require Windows developer mode or the
        # symlink privilege; this exercises the real reparse-point boundary.
        result=subprocess.run(['cmd.exe','/d','/c','mklink','/J',str(store.root),str(outside)],
            capture_output=True,timeout=10)
        assert result.returncode==0, result.stderr.decode(errors='replace')
    else:
        store.root.symlink_to(outside,target_is_directory=True)
    try:
        with pytest.raises(ValueError): store.read(a)
        with pytest.raises(ValueError): store.reconcile(set(),0)
        assert unrelated.read_bytes()==PNG
    finally:
        if os.name=='nt': os.rmdir(store.root)
        else: store.root.unlink()
