"""E4: answers note-ons on channel 1 with channel 2, using the real PianoRecorder"""
import asyncio
import os
import sys
from pathlib import Path

import mido

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'python'))

from depinus.piano_recorder import PianoRecorder  # noqa: E402


async def main():
    done = asyncio.Event()
    with mido.open_output(os.environ['PHASE0_OUTPUT']) as output:

        async def on_message(message):
            if message.type == 'note_on' and message.channel == 0 and message.velocity > 0:
                if message.note == 127:
                    done.set()
                else:
                    output.send(mido.Message('note_on', channel=1, note=message.note, velocity=1))

        recorder = PianoRecorder()
        recorder.register_for_live_midi_messages(on_message)
        await recorder.set_midi_in_port(os.environ['PHASE0_INPUT'])
        print('ready', flush=True)
        await asyncio.wait_for(done.wait(), 120)


asyncio.run(main())
