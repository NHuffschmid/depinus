"""E6: does each runtime notice that a port disappears and comes back?

Start this with loopMIDI closed: the script starts and closes it itself.
"""
import json
import subprocess
import sys
import threading
import time

import loopback
from e6_measure import start_loopmidi

PYTHON_LIST = '''
import sys, time, mido
if "open" in sys.argv:
    find = lambda names: next(n for n in names if n.startswith("Pianoteq"))
    ports = (mido.open_output(find(mido.get_output_names())), mido.open_input(find(mido.get_input_names())))
for i in range(16):
    print(i, any(n.startswith("Pianoteq") for n in mido.get_output_names()), flush=True)
    time.sleep(1)
'''

NODE_LIST = '''
const { Input, Output } = require('@julusian/midi');
const reused = new Output();
const names = port => Array.from({ length: port.getPortCount() }, (_, i) => port.getPortName(i));
const has = port => names(port).some(n => n.startsWith('Pianoteq'));
const opened = [];
if (process.argv.includes('open')) {
  for (const port of [new Output(), new Input()]) {
    port.openPort(names(port).findIndex(n => n.startsWith('Pianoteq')));
    opened.push(port);
  }
}
let i = 0;
const timer = setInterval(() => {
  const fresh = new Output();
  console.log(i, process.argv.includes('reuse') ? has(reused) : has(fresh));
  fresh.destroy?.();
  if (++i === 16) { clearInterval(timer); opened.forEach(port => port.closePort()); }
}, 1000);
'''


def observe(command, loopmidi):
    lines = []
    child = subprocess.Popen(command, cwd=loopback.HERE, text=True, stdout=subprocess.PIPE)
    reader = threading.Thread(target=lambda: lines.extend(child.stdout), daemon=True)
    reader.start()
    time.sleep(4)
    loopmidi.terminate()
    loopmidi.wait()
    time.sleep(5)
    loopmidi = start_loopmidi()
    child.wait(timeout=30)
    reader.join(timeout=5)
    return loopmidi, ''.join('1' if line.split()[1].lower() == 'true' else '0' for line in lines)


def main():
    commands = {
        'python': [sys.executable, '-c', PYTHON_LIST],
        'python, ports open': [sys.executable, '-c', PYTHON_LIST, 'open'],
        'node': ['node', '-e', NODE_LIST],
        'node, ports open': ['node', '-e', NODE_LIST, 'open'],
    }
    loopmidi = start_loopmidi()
    results = {}
    try:
        for name, command in commands.items():
            loopmidi, timeline = observe(command, loopmidi)
            results[name] = timeline
            print(f'{name:24} {timeline}   (1 = port listed, per second)', flush=True)
    finally:
        loopmidi.terminate()
    folder = loopback.RESULTS / 'e6'
    folder.mkdir(parents=True, exist_ok=True)
    (folder / 'enumeration.json').write_text(json.dumps(results, indent=1))


if __name__ == '__main__':
    main()
