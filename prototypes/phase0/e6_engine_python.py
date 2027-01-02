"""E6: keeps ports open with the Depinus classes while the port disappears"""
import asyncio
import os
import sys
import tempfile
from pathlib import Path

import mido

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'python'))

from depinus import piano_player  # noqa: E402
from depinus.composition import Composition  # noqa: E402
from depinus.piano_recorder import PianoRecorder  # noqa: E402


def report(text):
    print(text, flush=True)


async def main():
    scenario = os.environ['PHASE0_SCENARIO']
    piano_player.MIDI_FILE_PATH = os.path.join(tempfile.gettempdir(), 'phase0-composition.mid')
    player = piano_player.PianoPlayer()
    recorder = PianoRecorder()
    await player.set_midi_out_port(os.environ['PHASE0_OUTPUT'])
    await recorder.set_midi_in_port(os.environ['PHASE0_INPUT'])
    if scenario == 'playing':
        data = Path(os.environ['PHASE0_MIDI']).read_bytes()
        await player.play(Composition('phase0', 'phase0', 0, data))
    if scenario == 'recording':
        await recorder.start_recording()

    for second in range(14):
        await asyncio.sleep(1)
        present = os.environ['PHASE0_OUTPUT'] in mido.get_output_names()
        task = player._play_task
        if task and task.done() and not task.cancelled() and task.exception():
            report(f'play task failed: {task.exception()!r}')
        report(f'alive {second} port={present}')

    # reconnect, as the daemon does when the port shows up again
    await player.stop()
    await player.set_midi_out_port(None)
    await player.set_midi_out_port(os.environ['PHASE0_OUTPUT'])
    await recorder.set_midi_in_port(None)
    await recorder.set_midi_in_port(os.environ['PHASE0_INPUT'])
    player.play_midi_message(mido.Message('note_on', note=60, velocity=1))
    report('reconnected')


asyncio.run(main())
