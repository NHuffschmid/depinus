"""E6: removes the loopback port (by closing loopMIDI) while each engine uses it

Start this with loopMIDI closed: the script starts and closes it itself.
"""
import json
import subprocess
import threading
import time

import loopback

LOOPMIDI = r'C:\Program Files (x86)\Tobias Erichsen\loopMIDI\loopMIDI.exe'
ENGINES = ['python', 'node', 'electron']
SCENARIOS = ['idle', 'playing', 'recording']


def start_loopmidi():
    process = subprocess.Popen([LOOPMIDI])
    time.sleep(3)
    return process


def run(engine, scenario, midi_file, loopmidi):
    input_name, output_name = loopback.loopback_ports()
    arguments, extra = loopback.command(engine, 'e6_engine_python.py', 'e6_engine_node.js')
    environment = loopback.child_environment(
        PHASE0_INPUT=input_name, PHASE0_OUTPUT=output_name, PHASE0_SCENARIO=scenario,
        PHASE0_MIDI=str(midi_file), **extra)
    lines = []
    child = subprocess.Popen(arguments, env=environment, text=True,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    reader = threading.Thread(target=lambda: lines.extend(child.stdout), daemon=True)
    reader.start()
    try:
        time.sleep(4)
        loopmidi.terminate()  # "unplug"
        loopmidi.wait()
        time.sleep(4)
        loopmidi = start_loopmidi()  # "plug in again"
        child.wait(timeout=40)
    except subprocess.TimeoutExpired:
        child.kill()
        lines.append('hung, had to be killed')
    reader.join(timeout=5)

    text = [line.strip() for line in lines]
    problems = [line for line in text
                if not line.startswith(('alive', 'reconnected')) and line and ' [INFO] ' not in line
                and ' [DEBUG] ' not in line]
    return loopmidi, {
        'engine': engine, 'scenario': scenario, 'exit_code': child.returncode,
        'port_disappeared': any(line.lower().endswith('port=false') for line in text),
        'timeline': ''.join('1' if line.lower().endswith('port=true') else '0'
                            for line in text if line.startswith('alive')),
        'reconnected': any(line.startswith('reconnected') for line in text),
        'messages': problems[:4] + [line for line in text if line.startswith('reconnected (')],
    }


def main():
    folder = loopback.RESULTS / 'e6'
    folder.mkdir(parents=True, exist_ok=True)
    midi_file = folder / 'synthetic.mid'
    loopback.synthetic_file(midi_file)

    loopmidi = start_loopmidi()
    results = []
    try:
        for engine in ENGINES:
            for scenario in SCENARIOS:
                loopmidi, result = run(engine, scenario, midi_file, loopmidi)
                print(json.dumps(result), flush=True)
                results.append(result)
    finally:
        loopmidi.terminate()
    (folder / 'results.json').write_text(json.dumps(results, indent=1))


if __name__ == '__main__':
    main()
