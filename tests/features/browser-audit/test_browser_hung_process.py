"""Check actual Chromium process termination, not merely the worker's exit."""
import json
import os
from pathlib import Path
import sys
import time

import pytest
from playwright.sync_api import sync_playwright

from vsph_leads.browser_audit import worker


def busy_browser(marker: Path):
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or None,
                                    chromium_sandbox=True, timeout=10000)
        try:
            page = browser.new_page(offline=True, service_workers='block')
            page.set_content('<h1>Local timeout fixture</h1>')
            session = browser.new_browser_cdp_session()
            processes = session.send('SystemInfo.getProcessInfo')['processInfo']
            marker.write_text(json.dumps(processes), encoding='utf-8')
            # Deliberately exceed the supervisor deadline; finite fallback
            # allows recovery even if the termination mechanism fails.
            page.evaluate('() => { const end = Date.now() + 30000; while (Date.now() < end) {} }')
        finally:
            browser.close()


def running(pid: int) -> bool:
    if os.name == 'nt':
        import ctypes
        from ctypes import wintypes
        kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        kernel.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
        kernel.OpenProcess.restype = wintypes.HANDLE
        kernel.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
        kernel.WaitForSingleObject.restype = wintypes.DWORD
        kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
        kernel.CloseHandle.restype = wintypes.BOOL
        handle = kernel.OpenProcess(0x00100000, False, pid)  # SYNCHRONIZE
        if not handle:
            if ctypes.get_last_error() == 87:  # No such process
                return False
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            result = kernel.WaitForSingleObject(handle, 0)
            if result not in (0, 258):
                raise ctypes.WinError(ctypes.get_last_error())
            return result == 258
        finally:
            kernel.CloseHandle(handle)
    if sys.platform.startswith('linux'):
        try:
            state = Path(f'/proc/{pid}/stat').read_text().rsplit(') ', 1)[1][0]
        except FileNotFoundError:
            return False
        return state not in ('Z', 'X')  # Stopped execution; not necessarily reaped.
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True


def test_hung_chromium_terminates_after_worker_deadline(tmp_path, monkeypatch):
    marker = tmp_path / 'chromium-processes.json'
    monkeypatch.setattr(worker, '_command', lambda _: [sys.executable, str(Path(__file__).resolve()), str(marker)])
    monkeypatch.setattr(worker, 'WALL_SECONDS', 12)
    started = time.monotonic()
    with pytest.raises(RuntimeError, match='deadline'):
        worker.capture_bounded('healthy', 'https://aster.example.test/')
    assert time.monotonic() - started < 25
    assert marker.is_file(), 'Chromium must have launched before the deadline'
    processes = json.loads(marker.read_text(encoding='utf-8'))
    assert {'browser', 'renderer'} <= {p['type'] for p in processes}
    pids = {p['id'] for p in processes}
    deadline = time.monotonic() + 5
    while any(running(pid) for pid in pids) and time.monotonic() < deadline:
        time.sleep(.05)
    assert not [pid for pid in pids if running(pid)], 'Chromium processes survived deadline'


if __name__ == '__main__':
    busy_browser(Path(sys.argv[1]))
