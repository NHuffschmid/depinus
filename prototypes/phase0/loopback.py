"""Common helpers for the loopback measurements (Windows, loopMIDI)"""
import io
import os
import random
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import mido

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
RESULTS = HERE / 'results'
ELECTRON = ROOT / 'node_modules' / 'electron' / 'dist' / ('electron.exe' if os.name == 'nt' else 'electron')


def find_port(names, wanted):
    matches = [name for name in names if name.startswith(wanted)]
    if not matches:
        raise SystemExit(f'Loopback port "{wanted}" not found in {names}')
    return matches[0]


def loopback_ports():
    """Returns (input name, output name) of the virtual loopback port"""
    wanted = os.environ.get('PHASE0_LOOPBACK', 'Pianoteq')
    return (find_port(mido.get_input_names(), wanted),
            find_port(mido.get_output_names(), wanted))


def child_environment(**extra):
    # keep the log of the Python modules out of the user's PianoDaemon.log
    app_data = Path(tempfile.gettempdir()) / 'depinus-phase0'
    (app_data / 'Depinus' / 'logs').mkdir(parents=True, exist_ok=True)
    return {**os.environ, 'APPDATA': str(app_data), **extra}


def command(engine, python_script, node_script):
    """Command line and extra environment for one engine; "-high" raises the priority"""
    engine, _, priority = engine.partition('-')
    extra = {'PHASE0_PRIORITY': priority} if priority else {}
    if engine == 'python':
        return [sys.executable, str(HERE / python_script)], extra
    if engine == 'node':
        return ['node', str(HERE / node_script)], extra
    return ([str(ELECTRON), str(HERE / 'e1_electron')],
            {**extra, 'PHASE0_SCRIPT': str(HERE / node_script)})


class CpuLoad:
    """Keeps the given number of CPU cores busy"""

    def __init__(self, cores):
        self.cores = cores

    def __enter__(self):
        self.processes = [subprocess.Popen([sys.executable, '-c', 'while True: pass'])
                          for _ in range(self.cores)]
        time.sleep(1)

    def __exit__(self, *_):
        for process in self.processes:
            process.kill()
            process.wait()


def percentile(values, fraction):
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(fraction * len(ordered)))]


def synthetic_file(path, seconds=40):
    """Chords, fast runs and slow notes at known times (1 tick = 1 ms)"""
    generator = random.Random(1)
    track = mido.MidiTrack([mido.MetaMessage('set_tempo', tempo=1_000_000)])
    total = 0
    note = 40
    pending = 10
    while total < seconds * 1000:
        gap = generator.choice([0, 12, 25, 40, 63, 100, 180, 320])
        note = 40 + (note - 40 + 7) % 48
        track.append(mido.Message('note_on', note=note, velocity=1, time=pending))
        track.append(mido.Message('note_off', note=note, velocity=0, time=max(gap, 5)))
        total += pending + max(gap, 5)
        pending = gap
    midi_file = mido.MidiFile(ticks_per_beat=1000)
    midi_file.tracks.append(track)
    midi_file.save(path)


def excerpt_file(source, path, seconds=40):
    """The beginning of a real composition, flattened to 1 tick = 1 ms"""
    track = mido.MidiTrack([mido.MetaMessage('set_tempo', tempo=1_000_000)])
    now = 0.0
    last_tick = 0
    for message in mido.MidiFile(file=io.BytesIO(source)):
        now += message.time
        if now > seconds:
            break
        if not message.is_meta and message.type != 'sysex':
            tick = round(now * 1000)
            track.append(message.copy(time=tick - last_tick))
            last_tick = tick
    midi_file = mido.MidiFile(ticks_per_beat=1000)
    midi_file.tracks.append(track)
    midi_file.save(path)
