import asyncio
import configparser
import io
import unittest

from unittest.mock import AsyncMock, Mock, patch

import mido

from depinus import negative_feedback
from depinus.composition import Composition
from depinus.negative_feedback import NegativeFeedback, error_tone_pitches
from depinus.piano_daemon import PianoDaemon
from depinus.websocket_server import ControlCommand

E4 = 64
C4_AND_F_SHARP_4 = {60, 66}
MELODY = [60, 67, 65, 62, 72, 69, E4, 71, 74, 76]


def midi_data(pitches):
    midi_file = mido.MidiFile(ticks_per_beat=480)
    track = mido.MidiTrack()
    for pitch in pitches:
        track.append(mido.Message('note_on', note=pitch, velocity=60, time=0))
        track.append(mido.Message('note_off', note=pitch, velocity=0, time=480))
    midi_file.tracks.append(track)
    buffer = io.BytesIO()
    midi_file.save(file=buffer)
    return buffer.getvalue()


class ErrorTonePitchesTest(unittest.TestCase):

    def test_tritone_around_the_missed_note_in_three_octaves(self):
        self.assertEqual(sorted(error_tone_pitches(E4)), [48, 54, 60, 66, 72, 78])

    def test_leaves_held_keys_and_stays_on_the_keyboard(self):
        self.assertNotIn(66, error_tone_pitches(E4, held={66}))
        self.assertEqual(sorted(error_tone_pitches(108)), [92, 98, 104])


class NegativeFeedbackTest(unittest.IsolatedAsyncioTestCase):

    def setUp(self):
        self.sent = []
        self.time = 0.0
        self.transposition = 0
        self.feedback = NegativeFeedback(
            midi_data(MELODY), self.sent.append, lambda: self.transposition, lambda: 100,
            clock=lambda: self.time)

    def key(self, pitch, velocity=70):
        self.feedback.handle(mido.Message('note_on', note=pitch, velocity=velocity))

    def play(self, pitches):
        for pitch in pitches:
            self.time += 0.5
            self.key(pitch)
            self.time += 0.1
            self.key(pitch, 0)

    def sounding(self):
        return {message.note for message in self.sent if message.type == 'note_on'}

    async def test_sounds_and_releases_the_tritone_of_the_missed_note(self):
        negative_feedback_seconds = negative_feedback.TONE_SECONDS
        self.play(MELODY[:6])
        self.assertEqual(self.sent, [])

        self.play([E4 - 1])

        self.assertTrue(C4_AND_F_SHARP_4 <= self.sounding())
        self.assertEqual({message.velocity for message in self.sent}, {127})
        await asyncio.sleep(negative_feedback_seconds + 0.1)
        released = {message.note for message in self.sent if message.type == 'note_off'}
        self.assertEqual(released, self.sounding())

    async def test_ignores_the_error_tone_returning_via_midi_in(self):
        self.play(MELODY[:6])
        self.time += 0.5
        self.key(E4 - 1)
        tone = list(self.sent)

        for message in tone:
            self.feedback.handle(message)
        self.play(MELODY[7:])

        self.assertEqual(self.sent[:len(tone)], tone)
        self.assertEqual(len([m for m in self.sent if m.type == 'note_on']), len(tone))
        self.assertTrue(self.feedback.is_synchronized)
        self.feedback.stop()

    async def test_considers_the_transposition(self):
        self.transposition = 2
        self.play([pitch + 2 for pitch in MELODY[:6]])
        self.assertEqual(self.sent, [])

        self.play([E4 + 1])

        self.assertTrue({62, 68} <= self.sounding())
        self.feedback.stop()


class NegativeFeedbackDaemonTest(unittest.IsolatedAsyncioTestCase):

    def setUp(self):
        # keep the tests independent of the local depinus.conf
        for name in ('read_config', 'persist_config_setting'):
            patcher = patch('depinus.piano_daemon.' + name, return_value=configparser.ConfigParser())
            patcher.start()
            self.addCleanup(patcher.stop)

        self.daemon = PianoDaemon()
        self.daemon._websocket_server = Mock(send_info_message=AsyncMock())
        self.daemon._piano_player = Mock(set_midi_out_port=AsyncMock())
        self.daemon._piano_recorder = Mock(set_midi_in_port=AsyncMock())
        self.daemon._midi_out_ports_selected = 'Piano'
        self.daemon._midi_in_ports_selected = 'Piano'

    async def command(self, name, value):
        command = ControlCommand(name)
        command.value = value
        await self.daemon._on_control_command(command)

    async def test_port_changes_end_the_session_before_the_port_is_switched(self):
        player = self.daemon._piano_player
        recorder = self.daemon._piano_recorder
        for name, switch in (('selectedMidiOutPort', player.set_midi_out_port),
                             ('selectedMidiInPort', recorder.set_midi_in_port)):
            session = self.daemon._negative_feedback = Mock()
            session.stop.side_effect = lambda: switch.assert_not_awaited()

            await self.command(name, 'Other')

            session.stop.assert_called_once()
            switch.assert_awaited_once_with('Other')
            self.assertIsNone(self.daemon._negative_feedback)

    async def test_hotplug_ends_the_session_only_if_a_selected_port_changes(self):
        session = self.daemon._negative_feedback = Mock()

        await self.daemon._on_midi_interfaces_changed({'inputs': ['Piano'], 'outputs': ['Synth', 'Piano']})
        session.stop.assert_not_called()

        await self.daemon._on_midi_interfaces_changed({'inputs': ['Piano'], 'outputs': ['Synth']})
        session.stop.assert_called_once()

    async def test_limits_the_volume_to_the_supported_range(self):
        for value, expected in ((0, 10), (55, 55), (200, 100)):
            await self.command('negativeFeedbackVolume', value)

            self.assertEqual(self.daemon._negative_feedback_volume, expected)

    def prepare_session(self):
        self.daemon._negative_feedback_enabled = True
        self.daemon._piano_player.configure_mock(
            current_composition=Composition('Title', 'Composer', 5, midi_data(MELODY)),
            is_stoppable=False, stop=AsyncMock(), play=AsyncMock())
        self.daemon._piano_recorder.configure_mock(is_recording=False, start_recording=AsyncMock())

    async def test_session_blocks_transport_until_stopped(self):
        self.prepare_session()

        await self.command('negativeFeedback', None)
        await self.command('play', None)
        await self.command('record', None)

        self.daemon._piano_player.play.assert_not_awaited()
        self.daemon._piano_recorder.start_recording.assert_not_awaited()

        await self.command('stop', None)

        self.assertIsNone(self.daemon._negative_feedback)
        self.daemon._piano_player.stop.assert_not_awaited()
        state = self.daemon._websocket_server.send_info_message.await_args.args[0]
        self.assertFalse(state['isNegativeFeedbackActive'])

    async def test_session_needs_to_be_enabled_and_an_idle_player(self):
        for attribute, value in (('enabled', False), ('current_composition', None),
                                 ('is_stoppable', True), ('is_recording', True), ('port', None)):
            with self.subTest(attribute):
                self.prepare_session()
                self.daemon._midi_in_ports_selected = 'Piano'
                if attribute == 'enabled':
                    self.daemon._negative_feedback_enabled = value
                elif attribute == 'port':
                    self.daemon._midi_in_ports_selected = value
                elif attribute == 'is_recording':
                    self.daemon._piano_recorder.is_recording = value
                else:
                    setattr(self.daemon._piano_player, attribute, value)

                await self.command('negativeFeedback', None)

                self.assertIsNone(self.daemon._negative_feedback)

    async def test_disabling_ends_the_session(self):
        session = self.daemon._negative_feedback = Mock()

        await self.command('negativeFeedbackEnabled', False)

        session.stop.assert_called_once()
        self.assertIsNone(self.daemon._negative_feedback)

    async def test_a_failing_session_is_ended_without_raising(self):
        self.daemon._websocket_server.send_keyboard_message = AsyncMock()
        self.daemon._negative_feedback = Mock(handle=Mock(side_effect=RuntimeError('boom')))

        with self.assertLogs('depinus', 'ERROR'):
            await self.daemon._on_live_midi_message(mido.Message('note_on', note=60))

        self.assertIsNone(self.daemon._negative_feedback)


if __name__ == '__main__':
    unittest.main()
