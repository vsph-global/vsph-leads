import struct
import time

import pytest

from vsph_leads.browser_audit import worker

TARGET='https://aster.example.test/'


def test_worker_returns_real_screenshots():
    captures=worker.capture_bounded('healthy',TARGET)
    assert [struct.unpack('>II',c.png[16:24]) for c in captures]==[(1366,768),(390,844)]


def test_worker_timeout_and_recovery(monkeypatch):
    with monkeypatch.context() as patch:
        patch.setattr(worker,'WALL_SECONDS',0.001)
        started=time.monotonic()
        with pytest.raises(RuntimeError,match='deadline'): worker.capture_bounded('healthy',TARGET)
        assert time.monotonic()-started<12
    assert len(worker.capture_bounded('healthy',TARGET))==2
