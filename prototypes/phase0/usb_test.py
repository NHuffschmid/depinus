"""Short audible test through the real USB MIDI adapter

Usage: python usb_test.py [--unplug]
"""
import argparse
import asyncio
import json
import os
import sqlite3
import statistics
import subprocess
import tempfile
import time
from pathlib import Path

os.environ.update(APPDATA=str(Path(tempfile.gettempdir()) / 'depinus-phase0'), PHASE0_LOOPBACK='USB Midi Cable')
(Path(os.environ['APPDATA']) / 'Depinus' / 'logs').mkdir(parents=True, exist_ok=True)

import loopback  # noqa: E402
from e3_measure import expected_notes  # noqa: E402

import sys  # noqa: E402
sys.path.insert(0, str(loopback.ROOT / 'python'))
from depinus import piano_player  # noqa: E402
from depinus.composition import Composition  # noqa: E402

SECONDS = 12


def summary(sent, expected):
    """Lateness of each send() call against the nominal time, in ms"""
    if len(sent) != len(expected):
        return {'error': f'sent {len(sent)} of {len(expected)} notes'}
    offsets = [time_sent - nominal for (time_sent, _), (nominal, _) in zip(sent, expected)]
    middle = statistics.median(offsets)
    late = [abs(offset - middle) * 1000 for offset in offsets]
    blocked = [duration * 1000 for _, duration in sent]
    return {'notes': len(sent), 'p95_ms': round(loopback.percentile(late, 0.95), 2),
            'max_ms': round(max(late), 2), 'max_send_call_ms': round(max(blocked), 2)}


class TimedOutput:
    def __init__(self, output):
        self.output = output
        self.sent = []

    def send(self, message):
        before = time.perf_counter()
        self.output.send(message)
        if message.type.startswith('note_o'):
            self.sent.append((before, time.perf_counter() - before))

    def __getattr__(self, name):
        return getattr(self.output, name)


async def play_with_python(path, output_name):
    piano_player.MIDI_FILE_PATH = os.path.join(tempfile.gettempdir(), 'phase0-composition.mid')
    player = piano_player.PianoPlayer()
    await player.set_midi_out_port(output_name)
    timed = player._midi_output = TimedOutput(player._midi_output)
    await player.play(Composition('test', 'test', 0, path.read_bytes()))
    await player._play_task
    await player.set_midi_out_port(None)
    os.remove(piano_player.MIDI_FILE_PATH)
    return timed.sent


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--unplug', action='store_true')
    options = parser.parse_args()

    folder = loopback.RESULTS / 'usb'
    folder.mkdir(parents=True, exist_ok=True)
    database = sqlite3.connect((loopback.ROOT / 'depinus.db').as_uri() + '?mode=ro', uri=True)
    name, data = database.execute(
        "SELECT name, midifile FROM composition WHERE name LIKE '%Elise%' LIMIT 1").fetchone()
    database.close()
    path = folder / 'excerpt.mid'
    loopback.excerpt_file(bytes(data), path, SECONDS)
    expected = expected_notes(path)
    input_name, output_name = loopback.loopback_ports()
    print(f'{name} via "{output_name}" / "{input_name}"', flush=True)

    print('python ' + json.dumps(summary(asyncio.run(play_with_python(path, output_name)), expected)), flush=True)
    time.sleep(1.5)

    arguments, extra = loopback.command('electron-high', None, 'usb_test_node.js')
    environment = loopback.child_environment(
        PHASE0_MIDI=str(path), PHASE0_INPUT=input_name, PHASE0_OUTPUT=output_name,
        PHASE0_UNPLUG='1' if options.unplug else '0', APPDATA=os.environ['APPDATA'], **extra)
    child = subprocess.run(arguments, env=environment, capture_output=True, text=True, timeout=150)
    for line in child.stdout.splitlines():
        if line.startswith('node-sent '):
            sent = [tuple(entry) for entry in json.loads(line[len('node-sent '):])]
            print('node   ' + json.dumps(summary(sent, expected)))
        elif line.strip():
            print(line)
    print(child.stderr.strip()[-600:])
    print(f'exit code {child.returncode}')


if __name__ == '__main__':
    main()
