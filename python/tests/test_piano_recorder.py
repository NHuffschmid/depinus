import asyncio
import base64
import io
import socket
import unittest

from unittest.mock import AsyncMock, Mock, patch

import mido

from depinus.piano_recorder import PianoRecorder
from midi_helpers import note_off, note_on


class FakeInput:
    '''Stands in for a mido input port'''

    def __init__(self):
        self.pending = []
        self.close = Mock()
        self.error = None

    def iter_pending(self):
        if self.error:
            raise self.error
        messages, self.pending = self.pending, []
        return messages


def saved_events(midi_data):
    track = mido.MidiFile(file=io.BytesIO(midi_data)).tracks[0]
    return [message for message in track if not message.is_meta]


class PianoRecorderTest(unittest.IsolatedAsyncioTestCase):

    def setUp(self):
        self.now = 100.0
        patcher = patch('depinus.piano_recorder.time', Mock(time=lambda: self.now))
        patcher.start()
        self.addCleanup(patcher.stop)

        self.input = FakeInput()
        self.recorder = PianoRecorder()
        self.saved = AsyncMock()
        self.recorded = AsyncMock()
        self.live = AsyncMock()
        self.recorder.register_for_recording_end(self.saved)
        self.recorder.register_for_midi_messages(self.recorded)
        self.recorder.register_for_live_midi_messages(self.live)

    async def connect(self):
        with patch.object(mido, 'open_input', return_value=self.input):
            await self.recorder.set_midi_in_port('Keys')

    async def asyncTearDown(self):
        await self.recorder.set_midi_in_port(None)

    async def feed(self, message, at=None, port=None):
        port = port or self.input
        if at is not None:
            self.now = at
        port.pending.append(message)
        while port.pending:
            await asyncio.sleep(0.005)

    async def test_recording_requires_an_input_port(self):
        with self.assertLogs('depinus', 'ERROR'):
            await self.recorder.start_recording()

        self.assertFalse(self.recorder.is_recording)

    async def test_live_notes_are_published_without_recording(self):
        await self.connect()

        await self.feed(mido.Message('control_change', control=64, value=127))
        await self.feed(note_on(60))

        self.live.assert_awaited_once_with(note_on(60))
        self.recorded.assert_not_awaited()

    async def test_records_the_played_messages_without_the_pause(self):
        await self.connect()
        await self.recorder.start_recording()
        await self.feed(note_on(60), at=100.5)
        self.now = 101.0
        self.recorder.pause_recording()
        self.assertTrue(self.recorder.is_paused)
        await self.feed(note_on(72), at=105.0)
        self.now = 111.0
        self.recorder.resume_recording()
        await self.feed(note_off(60), at=111.5)

        midi_data = await self.recorder.stop_recording()

        self.assertEqual([(m.type, m.note, m.time) for m in saved_events(midi_data)],
                         [('note_on', 60, 480), ('note_off', 60, 960)])
        self.saved.assert_awaited_once_with(midi_data)
        self.assertEqual([base64.b64decode(call.args[0]) for call in self.recorded.await_args_list],
                         [bytes(note_on(60).bytes()), bytes(note_off(60).bytes())])
        self.assertFalse(self.recorder.is_recording)

    async def test_reverses_the_playback_adjustments(self):
        self.recorder.transposition = 2
        self.recorder.dynamics = 100
        self.recorder.tempo = 2.0
        await self.connect()
        await self.recorder.start_recording()
        await self.feed(mido.Message('control_change', control=64, value=127), at=100.0)
        await self.feed(note_on(62, velocity=100), at=101.0)

        pedal, note = saved_events(await self.recorder.stop_recording())

        self.assertEqual((pedal.control, pedal.value), (64, 127))
        self.assertEqual((note.note, note.velocity, note.time), (60, 50, 1920))

    async def test_velocity_stays_within_the_midi_range(self):
        for dynamics, velocity, expected in ((10, 100, 127), (0, 100, 127), (0, 0, 0)):
            with self.subTest(dynamics=dynamics, velocity=velocity):
                self.recorder.dynamics = dynamics
                await self.connect()
                await self.recorder.start_recording()
                await self.feed(note_on(60, velocity=velocity))

                note, = saved_events(await self.recorder.stop_recording())

                self.assertEqual(note.velocity, expected)

    async def test_nothing_played_saves_nothing(self):
        await self.connect()
        await self.recorder.start_recording()

        self.assertIsNone(await self.recorder.stop_recording())

        self.saved.assert_awaited_once_with(None)

    async def test_stop_without_recording_does_nothing(self):
        self.assertIsNone(await self.recorder.stop_recording())

        self.saved.assert_not_awaited()

    async def test_switching_the_port_closes_the_previous_one(self):
        await self.connect()

        with patch.object(mido, 'open_input', side_effect=OSError('busy')), \
                self.assertLogs('depinus', 'ERROR'):
            await self.recorder.set_midi_in_port('Other')

        self.input.close.assert_called_once()

    async def test_a_read_error_ends_the_recording(self):
        await self.connect()
        await self.recorder.start_recording()

        with self.assertLogs('depinus', 'ERROR'):
            self.input.error = OSError('unplugged')
            await asyncio.sleep(0.05)

        self.assertFalse(self.recorder.is_recording)

    async def test_startup_reset_reopens_the_re_enumerated_port(self):
        await self.connect()
        fresh = FakeInput()

        with patch('platform.system', return_value='Linux'), \
                patch.object(self.recorder, '_trigger_usb_reset', return_value=True), \
                patch.object(mido, 'get_input_names', side_effect=[[], ['Keys']]), \
                patch.object(mido, 'open_input', return_value=fresh):
            await self.recorder.perform_startup_reset()

        self.input.close.assert_called_once()
        await self.feed(note_on(60), port=fresh)
        self.live.assert_awaited_once()

    async def test_no_startup_reset_on_windows(self):
        await self.connect()

        with patch('platform.system', return_value='Windows'), \
                patch.object(self.recorder, '_trigger_usb_reset') as trigger:
            await self.recorder.perform_startup_reset()

        trigger.assert_not_called()


class UsbResetRequestTest(unittest.TestCase):

    def test_sends_the_reset_command_to_the_daemon(self):
        with socket.socket() as server:
            server.bind(('127.0.0.1', 0))
            server.listen()
            recorder = PianoRecorder(server.getsockname()[1])

            self.assertTrue(recorder._trigger_usb_reset())

            connection, _ = server.accept()
            with connection:
                self.assertEqual(connection.recv(16), b'RESET\n')

    def test_reports_a_missing_daemon(self):
        with socket.socket() as unused:
            unused.bind(('127.0.0.1', 0))  # bound but not listening

            self.assertFalse(PianoRecorder(unused.getsockname()[1])._trigger_usb_reset())


if __name__ == '__main__':
    unittest.main()
