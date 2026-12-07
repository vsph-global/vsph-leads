import json
import os
from pathlib import Path
import subprocess
import sys

from vsph_leads.db import ROOT


def test_cli_process_restart(tmp_path):
    db = tmp_path / 'process.sqlite3'
    env = dict(os.environ, PYTHONPATH=str(ROOT / 'src'))
    command = [sys.executable, '-m', 'vsph_leads.cli', '--db', str(db)]
    def run(*args):
        return subprocess.run(command + list(args), env=env, capture_output=True, text=True, check=True).stdout
    run('init')
    seed = str(ROOT / 'tests/contracts/seed.json')
    created = json.loads(run('import-seed', seed))
    result = json.loads(run('search', 'Aster'))
    assert result['items'] == [created['business']]
    assert json.loads(run('import-seed', seed)) == {'created': False, 'business': created['business']}
