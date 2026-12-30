import asyncio
import base64
import configparser
import unittest

from unittest.mock import AsyncMock, Mock, patch

from depinus.composition import Composition
from depinus.piano_daemon import PianoDaemon
from depinus.piano_player import PianoPlayer
from depinus.piano_recorder import PianoRecorder
from depinus.websocket_server import ControlCommand, KeyboardCommand, WebsocketServer
from midi_helpers import midi_bytes, note_off, note_on

MIDI_DATA = midi_bytes([note_on(60), note_off(60, time=1920)])  # 2 seconds


def config(**sections):
    parser = configparser.ConfigParser()
    parser.read_dict(sections)
    return parser


class DaemonTestCase(unittest.IsolatedAsyncioTestCase):
    '''A daemon with mocked components, independent of the local depinus.conf'''

    def setUp(self):
        self.config = config()
        self.read_config = self.patch('read_config', side_effect=lambda: self.config)
        self.persist = self.patch('persist_config_setting')

        self.daemon = PianoDaemon()
        self.server = self.daemon._websocket_server = Mock(spec=WebsocketServer)
        self.player = self.daemon._piano_player = Mock(
            spec=PianoPlayer, current_composition=None, play_time=0, is_stoppable=False,
            is_playable=False, is_pauseable=False, tempo=1.0, dynamics=50, transposition=0)
        self.recorder = self.daemon._piano_recorder = Mock(
            spec=PianoRecorder, is_recording=False, is_paused=False)

    def patch(self, name, **kwargs):
        patcher = patch('depinus.piano_daemon.' + name, **kwargs)
        self.addCleanup(patcher.stop)
        return patcher.start()

    async def command(self, name, value=None):
        command = ControlCommand(name)
        if value is not None:
            command.value = value
        await self.daemon._on_control_command(command)

    def infos(self, info_type=None):
        messages = [c.args[0] for c in self.server.send_info_message.await_args_list]
        return [m for m in messages if info_type in (None, m['infoType'])]


class SettingsTest(DaemonTestCase):

    async def test_applies_the_persisted_settings(self):
        self.config = config(
            Settings={'dynamics': '70', 'tempo': '1.5', 'transposition': '-2',
                      'negative_feedback_enabled': 'True', 'negative_feedback_volume': '500'},
            Network={'piano_daemon_websocket_port': '1234'})

        daemon = PianoDaemon()

        for component in (daemon._piano_player, daemon._piano_recorder):
            self.assertEqual((component.dynamics, component.tempo, component.transposition),
                             (70, 1.5, -2))
        self.assertTrue(daemon._negative_feedback_enabled)
        self.assertEqual(daemon._negative_feedback_volume, 100)
        self.assertEqual(daemon._websocket_server._port, 1234)

    async def test_playback_settings_are_applied_persisted_and_broadcast(self):
        for name, value in (('tempo', 1.5), ('dynamics', 70), ('transposition', 3)):
            with self.subTest(name):
                await self.command(name, value)

                self.assertEqual(getattr(self.player, name), value)
                self.assertEqual(getattr(self.recorder, name), value)
                self.persist.assert_called_with('Settings', name, str(value))
                self.assertEqual(self.infos()[-1], {'infoType': 'settings', name: value})

        # a transposition releases the keys shown in the UI
        self.server.send_keyboard_message.assert_awaited_once()

    async def test_port_selection_is_applied_persisted_and_broadcast(self):
        for command, key, setter in (
                ('selectedMidiOutPort', 'midi_out_port', self.player.set_midi_out_port),
                ('selectedMidiInPort', 'midi_in_port', self.recorder.set_midi_in_port)):
            with self.subTest(command):
                await self.command(command, 'Synth')

                setter.assert_awaited_once_with('Synth')
                self.persist.assert_called_with('Midi', key, 'Synth')
                self.assertEqual(self.infos('midiPorts')[-1][command], 'Synth')


class TransportTest(DaemonTestCase):

    async def test_play_resumes_a_paused_recording(self):
        self.recorder.is_recording = self.recorder.is_paused = True

        await self.command('play')

        self.recorder.resume_recording.assert_called_once()
        self.player.play.assert_not_awaited()
        self.assertTrue(self.infos()[-1]['isRecording'])

    async def test_play_and_pause_control_the_player(self):
        await self.command('play')
        self.player.play.assert_awaited_once_with()
        self.assertTrue(self.infos()[-1]['isPauseable'])

        await self.command('pause')
        self.player.pause.assert_called_once()
        self.assertTrue(self.infos()[-1]['isPlayable'])

    async def test_pause_applies_to_a_running_recording(self):
        self.recorder.is_recording = True

        await self.command('pause')

        self.recorder.pause_recording.assert_called_once()
        self.player.pause.assert_not_called()

    async def test_stop_ends_the_playback_and_the_playlist(self):
        self.daemon._playlist = {'id': 1}

        await self.command('stop')

        self.player.stop.assert_awaited_once()
        self.assertIsNone(self.daemon._playlist)
        self.assertFalse(self.infos()[-1]['isStoppable'])

    async def test_stop_ends_a_recording(self):
        self.recorder.is_recording = True

        await self.command('stop')

        self.recorder.stop_recording.assert_awaited_once()
        self.player.stop.assert_not_awaited()

    async def test_record_starts_a_recording(self):
        await self.command('record')

        self.recorder.start_recording.assert_awaited_once()
        self.assertTrue(self.infos()[-1]['isRecording'])

    async def test_positioning_needs_an_active_player(self):
        await self.command('gotoPlayTime', 5)

        self.player.goto_play_time.assert_not_awaited()

    async def test_positioning_blocks_the_ui_until_the_position_is_reached(self):
        self.player.is_stoppable = True
        self.player.current_composition = Composition('Title', 'Composer', 9, MIDI_DATA, 7)

        await self.command('gotoPlayTime', 5)

        self.player.goto_play_time.assert_awaited_once_with(5)
        waiting, reached = self.infos()
        self.assertTrue(waiting['isWaiting'])
        self.assertFalse(reached['isWaiting'])
        self.assertEqual(reached['composition'], {
            'name': 'Title', 'compositionId': 7, 'composerName': 'Composer',
            'duration': 9, 'playTime': 5})

    async def test_positioning_at_the_end_does_not_report_the_end_twice(self):
        self.player.is_stoppable = True
        self.player.current_composition = Composition('Title', 'Composer', 9, MIDI_DATA, 7)

        async def reach_end(position):
            self.player.is_stoppable = False
        self.player.goto_play_time.side_effect = reach_end

        await self.command('gotoPlayTime', 9)

        self.assertEqual(self.infos()[-1], {'infoType': 'playState', 'isWaiting': False})

    async def test_playlist_updates_are_merged_and_mirrored(self):
        await self.command('playlist', {'id': 0})
        self.assertEqual(self.infos(), [])

        await self.command('playlist', {'id': 3, 'shuffle': False, 'forwardable': True})
        await self.command('playlist', {'shuffle': True, 'repeatMode': 'all', 'backwardable': False})
        await self.command('playlist', {'id': 0})

        self.assertEqual(self.infos()[-2]['playlist'],
                         {'shuffle': True, 'repeatMode': 'all', 'backwardable': False})
        self.assertEqual(self.infos()[-1]['playlist'], {
            'id': 3, 'shuffle': True, 'repeatMode': 'all',
            'forwardable': True, 'backwardable': False})

    async def test_shutdown_stops_playing_and_ends_the_main_loop(self):
        self.daemon._mainloop = asyncio.get_running_loop().create_future()

        await self.command('shutdown')

        self.player.stop.assert_awaited_once()
        self.assertTrue(self.daemon._mainloop.done())

    async def test_rejects_unknown_commands(self):
        with self.assertRaises(ValueError):
            await self.command('dance')


class ClientTest(DaemonTestCase):

    async def test_keyboard_commands_are_played_and_mirrored(self):
        await self.daemon._on_keyboard_command(KeyboardCommand(60, 100))

        message = self.player.play_midi_message.call_args.args[0]
        self.assertEqual((message.note, message.velocity), (60, 100))
        self.server.send_keyboard_message.assert_awaited_once_with(message)

    async def test_a_new_client_receives_the_current_state(self):
        websocket = Mock()
        self.daemon._midi_in_ports_available = ['Keys']

        await self.daemon._on_connect_notification(websocket)

        settings, play_state, ports = self.infos()
        self.assertEqual((settings['tempo'], settings['dynamics']), (1.0, 50))
        self.assertTrue(play_state['isRecordable'])
        self.assertFalse(play_state['isPlayable'])
        self.assertNotIn('composition', play_state)
        self.assertEqual(ports['availableMidiInPorts'], ['Keys'])
        for sent in self.server.send_info_message.await_args_list:
            self.assertIs(sent.args[1], websocket)

    async def test_a_new_client_receives_the_loaded_composition(self):
        self.player.current_composition = Composition('Title', 'Composer', 9, MIDI_DATA, 7)
        self.player.is_stoppable = self.player.is_pauseable = True
        self.player.play_time = 4

        await self.daemon._on_connect_notification(Mock())

        play_state = self.infos('playState')[0]
        self.assertEqual(play_state['composition']['playTime'], 4)
        self.assertTrue(play_state['isStoppable'])
        self.assertTrue(play_state['isPauseable'])
        self.assertFalse(play_state['isRecordable'])


class RpcTest(DaemonTestCase):

    async def test_play_composition(self):
        self.daemon._playlist = {'id': 1}

        async def play(composition):
            self.player.current_composition = composition
        self.player.play.side_effect = play

        await self.daemon._on_play_composition('Title', 7, 'Composer', 9, list(MIDI_DATA))

        self.assertEqual(self.player.current_composition.midi_data, MIDI_DATA)
        self.assertEqual(self.infos()[-1]['composition'], {
            'name': 'Title', 'compositionId': 7, 'composerName': 'Composer',
            'duration': 9, 'playTime': 0})
        self.assertEqual(self.daemon._playlist['compositionId'], 7)

    async def test_play_composition_is_rejected_while_practicing(self):
        self.daemon._negative_feedback = Mock()

        with self.assertRaises(ValueError):
            await self.daemon._on_play_composition('Title', 7, 'Composer', 9, list(MIDI_DATA))

        self.player.play.assert_not_awaited()

    async def test_calculate_play_duration(self):
        self.assertEqual(await self.daemon._on_calculate_play_duration(list(MIDI_DATA)), 2)

    async def test_current_midi_data(self):
        self.assertIsNone(await self.daemon._on_get_current_midi_data())

        self.player.current_composition = Composition('Title', 'Composer', 2, MIDI_DATA)
        result = await self.daemon._on_get_current_midi_data()

        self.assertEqual(base64.b64decode(result['midiBase64']), MIDI_DATA)
        self.assertEqual((result['compositionName'], result['composerName']), ('Title', 'Composer'))


class MidiPortTest(DaemonTestCase):

    async def change(self, outputs, inputs):
        await self.daemon._on_midi_interfaces_changed({'outputs': outputs, 'inputs': inputs})
        return self.daemon._midi_out_ports_selected, self.daemon._midi_in_ports_selected

    async def test_prefers_the_configured_ports(self):
        self.config = config(Midi={'midi_out_port': 'Piano', 'midi_in_port': 'Keys'})

        selected = await self.change(['Piano', 'Synth'], ['Keys', 'Pad'])

        self.assertEqual(selected, ('Piano', 'Keys'))
        self.player.set_midi_out_port.assert_awaited_once_with('Piano')
        self.recorder.set_midi_in_port.assert_awaited_once_with('Keys')

    async def test_falls_back_to_the_last_port(self):
        self.config = config(Midi={'midi_out_port': 'Gone', 'midi_in_port': 'Gone'})

        self.assertEqual(await self.change(['Piano', 'Synth'], ['Keys', 'Pad']), ('Synth', 'Pad'))

    async def test_selects_nothing_without_ports(self):
        self.assertEqual(await self.change([], []), (None, None))
        self.assertFalse(self.infos()[-1]['isRecordable'])


class PlayAndRecordingEventTest(DaemonTestCase):

    def setUp(self):
        super().setUp()
        self.config = config(Network={'backend_rest_api_port': '5000'})
        self.requests = self.patch('requests')
        self.requests.get.return_value.json.return_value = []
        self.requests.post.return_value = Mock(status_code=200, json=Mock(return_value={'id': 4}))

    async def test_end_of_playback(self):
        self.player.current_composition = Composition('Title', 'Composer', 2, MIDI_DATA)

        await self.daemon._on_play_end(True)

        self.assertTrue(self.infos()[-1]['wasCancelled'])
        self.assertTrue(self.infos()[-1]['isPlayable'])
        self.server.send_keyboard_message.assert_awaited_once()

    async def test_an_empty_recording_is_not_uploaded(self):
        await self.daemon._on_recording_end(None)

        self.requests.post.assert_not_called()
        self.assertFalse(self.infos()[-1]['isRecording'])

    async def test_saves_a_recording_and_creates_the_composer_once_needed(self):
        await self.daemon._on_recording_end(MIDI_DATA)

        composer, composition = self.requests.post.call_args_list
        self.assertEqual(composer.args[0], 'http://localhost:5000/archive/composer')
        self.assertEqual(composition.args[0], 'http://localhost:5000/archive/composition')
        self.assertEqual(composition.kwargs['files']['composerId'], (None, '4'))
        self.assertEqual(self.player.current_composition.midi_data, MIDI_DATA)
        self.assertEqual(self.player.current_composition.duration, 2)
        self.assertTrue(self.infos()[-1]['recordingSaved'])

    async def test_saves_a_recording_for_the_existing_composer(self):
        self.requests.get.return_value.json.return_value = [{'id': 9, 'surname': 'Depinus'}]

        await self.daemon._on_recording_end(MIDI_DATA)

        self.requests.post.assert_called_once()
        self.assertEqual(self.requests.post.call_args.kwargs['files']['composerId'], (None, '9'))

    async def test_a_failed_upload_keeps_the_loaded_composition(self):
        self.requests.get.return_value.json.return_value = [{'id': 9, 'surname': 'Depinus'}]
        self.requests.post.return_value = Mock(status_code=500)

        with self.assertLogs('depinus', 'WARNING'):
            await self.daemon._on_recording_end(MIDI_DATA)

        self.assertIsNone(self.player.current_composition)
        self.assertEqual(self.infos(), [])

    async def test_an_unreachable_backend_is_logged(self):
        self.requests.get.side_effect = ConnectionError('refused')

        with self.assertLogs('depinus', 'ERROR'):
            await self.daemon._on_recording_end(MIDI_DATA)

        self.assertIsNone(self.player.current_composition)


if __name__ == '__main__':
    unittest.main()
