"""Exercise the chat-only backend, preserving event times and repeated attacks."""
from pathlib import Path
import json
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[1]
clip = root/'tests'/'Chat-01.mp3'
cmd = [sys.executable,'-B',str(root/'scripts'/'score.py'),str(clip),'--chat']
with tempfile.TemporaryDirectory() as tmp:
    def check(*opts):
        result = json.loads(subprocess.check_output(cmd+list(opts),cwd=tmp))
        assert result['status'] == 'unverified_candidates'
        assert not list(Path(tmp).iterdir())
        return result['notes']
    rows = check()
    assert [r['midi_pitch'] for r in rows] == [74,74,78,81,79,76,74]
    assert rows[4]['start_sec'] - rows[3]['end_sec'] > .45
    assert rows[0]['end_sec'] < rows[1]['start_sec']
    assert all(abs(r['start_sec']-t) <= .05 for r,t in zip(rows,[.3,.94,1.51,2.16,3.32,3.91,4.5]))
    tail = check('--start','3','--end','6')
    assert [r['note'] for r in tail] == ['G5','E5','D5']
    assert abs(tail[0]['start_sec']-3.32) <= .05
    assert subprocess.run(cmd+['--practice'],cwd=tmp,capture_output=True).returncode != 0
print('Chat checks passed.')
