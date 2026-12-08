"""A finite subprocess boundary around the controlled Chromium renderer.

Only fixed fixture names are accepted; no caller HTML, commands, URLs or paths.
"""
import base64
import json
import os
import signal
import subprocess
import sys
from typing import get_args

from .capture import Capture, Fixture, MAX_PNG, render

WALL_SECONDS = 45


def _command(fixture: Fixture) -> list[str]:
    return [sys.executable, '-m', 'vsph_leads.browser_audit.worker', fixture]


def capture_bounded(fixture: Fixture, target: str) -> list[Capture]:
    if fixture not in get_args(Fixture) or target!='https://aster.example.test/':
        raise ValueError('Unsupported fixture')
    options = {'creationflags':subprocess.CREATE_NEW_PROCESS_GROUP} if os.name=='nt' else {'start_new_session':True}
    process=subprocess.Popen(_command(fixture),
                             stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,**options)
    try:
        raw,_=process.communicate(timeout=WALL_SECONDS)
    except BaseException as exc:
        if os.name=='nt':
            # Scope termination to this subprocess and descendants; no global browser kill.
            try:
                subprocess.run(['taskkill','/PID',str(process.pid),'/T','/F'],
                               stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=5)
            except (OSError,subprocess.TimeoutExpired):
                pass
        else:
            try:
                os.killpg(process.pid,signal.SIGKILL)
            except ProcessLookupError:
                pass
        if process.poll() is None:
            process.kill()
        process.communicate(timeout=5)
        if isinstance(exc,subprocess.TimeoutExpired):
            raise RuntimeError('Synthetic browser deadline exceeded') from exc
        raise
    if process.returncode or len(raw)>6*1024*1024:
        raise RuntimeError('Synthetic browser unavailable or exceeded limits')
    items=json.loads(raw)
    if not isinstance(items,list) or len(items)!=2:
        raise ValueError('Invalid browser capture batch')
    out=[]
    for item in items:
        png=base64.b64decode(item['png'],validate=True)
        if len(png)>MAX_PNG:
            raise ValueError('Screenshot exceeds cap')
        out.append(Capture(item['measurement'],png))
    return out


if __name__=='__main__':
    if len(sys.argv)!=2 or sys.argv[1] not in get_args(Fixture):
        raise SystemExit(2)
    result=render(sys.argv[1],'https://aster.example.test/',os.environ.get('CHROMIUM_PATH') or None)
    print(json.dumps([{'measurement':item.measurement,'png':base64.b64encode(item.png).decode('ascii')} for item in result]))
