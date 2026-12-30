import asyncio
import unittest

from unittest.mock import AsyncMock, patch

import mido

from depinus.midi_interface_observer import MidiInterfaceObserver


class MidiInterfaceObserverTest(unittest.IsolatedAsyncioTestCase):

    async def test_reports_hardware_ports_only_when_they_change(self):
        outputs = ['Piano', 'Midi Through:0', 'RtMidiIn Client:1']
        inputs = ['Keys', 'Midi Through:0', 'RtMidiOut Client:1']
        observer = MidiInterfaceObserver(interval=0.01)
        callback = AsyncMock()
        observer.register(callback)
        observer.register(callback)

        with patch.object(mido, 'get_output_names', side_effect=lambda: list(outputs)), \
                patch.object(mido, 'get_input_names', side_effect=lambda: list(inputs)):
            observer.start()
            await asyncio.sleep(0.1)
            callback.assert_awaited_once_with({'outputs': ['Piano'], 'inputs': ['Keys']})

            outputs.append('Synth')
            await asyncio.sleep(0.1)
            observer.stop()

        self.assertEqual(callback.await_count, 2)
        callback.assert_awaited_with({'outputs': ['Piano', 'Synth'], 'inputs': ['Keys']})


if __name__ == '__main__':
    unittest.main()
