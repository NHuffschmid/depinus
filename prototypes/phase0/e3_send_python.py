"""E3: plays a file with the real Depinus PianoPlayer"""
import asyncio
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'python'))

from depinus import piano_player  # noqa: E402
from depinus.composition import Composition  # noqa: E402


async def main():
    piano_player.MIDI_FILE_PATH = os.path.join(tempfile.gettempdir(), 'phase0-composition.mid')
    player = piano_player.PianoPlayer()
    await player.set_midi_out_port(os.environ['PHASE0_OUTPUT'])
    data = Path(os.environ['PHASE0_MIDI']).read_bytes()
    await player.play(Composition('phase0', 'phase0', 0, data))
    await player._play_task
    await asyncio.sleep(0.2)
    await player.set_midi_out_port(None)
    os.remove(piano_player.MIDI_FILE_PATH)


asyncio.run(main())
