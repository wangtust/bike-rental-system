"""Capture real Xterm windows after executing the algorithm tests (X11 required)."""
from pathlib import Path
import os
import shlex
import subprocess
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'results/course'
FIG = ROOT / 'report/figures'


def main():
    assert os.environ.get('DISPLAY'), 'An X11 desktop is required'
    for case in ['bplus', 'serializability', 'paxos', 'hash']:
        title = 'Course algorithm test - ' + case
        with tempfile.TemporaryDirectory(prefix='course-terminal-') as temp:
            done = Path(temp) / 'done'
            script = Path(temp) / 'run.sh'
            command = [str(ROOT/'backend/.venv/bin/python'), '-u', str(ROOT/'scripts/course_algorithm_evidence.py'), case]
            script.write_text('set -o pipefail\ncd '+shlex.quote(str(ROOT))+'\nprintf "Executing algorithm examples and tests\\n"\n'+shlex.join(command)+' 2>&1 | tee '+shlex.quote(str(OUT/f'terminal_{case}.log'))+'\nstatus=$?\nprintf "%s" "$status" > '+shlex.quote(str(done))+'\nread -r\n')
            window = subprocess.Popen(['xterm', '-T', title, '-fa', 'DejaVu Sans Mono', '-fs', '11', '-geometry', '110x33+30+30', '-bg', '#ffffff', '-fg', '#111111', '-e', 'bash', str(script)])
            try:
                deadline = time.monotonic() + 45
                while not done.exists():
                    if time.monotonic() > deadline or window.poll() is not None:
                        raise RuntimeError(f'Terminal test failed to finish: {case}')
                    time.sleep(.2)
                assert done.read_text() == '0', case
                info = subprocess.check_output(['xwininfo', '-name', title], text=True)
                window_id = info.split('Window id: ')[1].split()[0]
                time.sleep(.3)
                subprocess.run(['import', '-window', window_id, str(FIG/f'terminal_{case}.png')], check=True)
                print('Captured actual Xterm window:', case, flush=True)
            finally:
                window.terminate()
                window.wait(timeout=5)


if __name__ == '__main__':
    main()
