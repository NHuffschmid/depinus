import asyncio
import os
import tempfile
import unittest

from unittest.mock import AsyncMock, Mock, patch

import mido

from depinus.composition import Composition
from depinus.piano_player import PianoPlayer
from midi_helpers import midi_bytes, note_off, note_on

SHORT = [note_on(60), note_off(60, time=24)]
LONG = [note_on(60), note_off(60, time=48000)]
# C, D and E, half a second each
SCALE = [note_on(60), note_off(60, time=480),
         note_on(62), note_off(62, time=480),
         note_on(64), note_off(64, time=480)]


def composition(messages, name='Title'):
    return Composition(name, 'Composer', 1, midi_bytes(messages))


class PianoPlayerTest(unittest.IsolatedAsyncioTestCase):

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        # never touch composition.mid in the home directory
        patcher = patch('depinus.piano_player.MIDI_FILE_PATH',
                        os.path.join(self.directory.name, 'composition.mid'))
        patcher.start()
        self.addCleanup(patcher.stop)

        self.output = Mock()
        self.player = PianoPlayer()
        self.published = AsyncMock()
        self.ended = AsyncMock()
        self.player.register_for_midi_messages(self.published)
        self.player.register_for_play_end(self.ended)

    async def asyncSetUp(self):
        with patch.object(mido, 'open_output', return_value=self.output):
            await self.player.set_midi_out_port('Piano')

    async def asyncTearDown(self):
        await self.player.stop()

    def sent(self):
        return [call.args[0] for call in self.output.send.call_args_list]

    def sent_note_ons(self):
        return [message.note for message in self.sent() if message.type == 'note_on']

    async def finish(self):
        await asyncio.wait_for(self.player._play_task, 5)

    async def test_plays_notes_and_pedals_but_no_other_messages(self):
        await self.player.play(composition([
            mido.Message('program_change', program=3),
            mido.Message('control_change', control=7, value=100),
            mido.Message('control_change', control=64, value=127),
            note_on(60),
            note_off(60, time=24)]))
        await self.finish()

        self.assertEqual([message.type for message in self.sent()],
                         ['control_change', 'note_on', 'note_off'])
        self.assertEqual(self.sent()[0].control, 64)
        self.assertEqual([call.args[0] for call in self.published.await_args_list], self.sent())
        self.ended.assert_awaited_once_with(False)
        self.output.reset.assert_called()
        self.assertEqual(self.player.play_time, 0)

    async def test_applies_transposition_and_dynamics(self):
        self.player.transposition = 2
        self.player.dynamics = 100

        await self.player.play(composition(
            [note_on(60, velocity=40), note_on(64, velocity=100), note_off(60, time=24), note_off(64)]))
        await self.finish()

        self.assertEqual([(message.note, message.velocity) for message in self.sent()[:2]],
                         [(62, 80), (66, 127)])

    async def test_tempo_speeds_up_playback(self):
        self.player.tempo = 10

        await self.player.play(composition([note_on(60), note_off(60, time=1920)]))  # 2 s

        await asyncio.wait_for(self.player._play_task, 1)

    async def test_requires_a_composition(self):
        with self.assertRaises(ValueError):
            await self.player.play()
        with self.assertRaises(ValueError):
            await self.player.goto_play_time(1)

    async def test_stop_cancels_playback(self):
        await self.player.play(composition(LONG))
        await asyncio.sleep(0.05)
        self.assertTrue(self.player.is_stoppable)
        self.assertTrue(self.player.is_pauseable)
        self.assertFalse(self.player.is_playable)

        await self.player.stop()

        self.assertFalse(self.player.is_stoppable)
        self.assertTrue(self.player.is_playable)
        self.ended.assert_awaited_once_with(True)
        self.output.reset.assert_called()
        self.assertEqual(self.player.play_time, 0)

    async def test_pause_holds_back_the_notes_until_resumed(self):
        await self.player.play(composition(SHORT))
        self.player.pause()
        await asyncio.sleep(0.1)

        self.assertEqual(self.sent(), [])
        self.assertTrue(self.player.is_playable)
        self.assertFalse(self.player.is_pauseable)

        await self.player.play()
        await self.finish()

        self.assertEqual(self.sent_note_ons(), [60])

    async def test_a_new_composition_replaces_the_running_one(self):
        await self.player.play(composition(LONG, 'First'))
        await asyncio.sleep(0.05)

        await self.player.play(composition(SHORT, 'Second'))
        await self.finish()

        self.assertEqual(self.player.current_composition.name, 'Second')
        self.assertEqual([call.args for call in self.ended.await_args_list], [(True,), (False,)])

    async def test_positioning_skips_earlier_notes_and_stays_paused(self):
        self.player.current_composition = composition(SCALE)

        await asyncio.wait_for(self.player.goto_play_time(0.75), 3)

        self.assertEqual(self.sent(), [])
        self.assertAlmostEqual(self.player.play_time, 1.0, places=2)
        self.assertTrue(self.player.is_playable)

        await self.player.play()
        await self.finish()

        self.assertEqual(self.sent_note_ons(), [64])

    async def test_positioning_at_the_end_finishes_the_playback(self):
        await self.player.play(composition(SCALE))  # 1.5 s
        self.player.pause()
        await asyncio.sleep(0.05)

        await asyncio.wait_for(self.player.goto_play_time(1.5), 3)

        self.assertFalse(self.player.is_stoppable)
        self.ended.assert_awaited_once_with(False)

        await self.player.play()
        await self.finish()

        self.assertEqual(self.sent_note_ons(), [60, 62, 64])

    async def test_startup_jingle_plays_without_reporting_an_end(self):
        with open(os.path.join(self.directory.name, 'startup_jingle.mid'), 'wb') as jingle:
            jingle.write(midi_bytes(SHORT))

        with patch.dict(os.environ, {'DEPINUS_APP_PATH': self.directory.name}):
            await self.player.play_startup_jingle()

        self.assertEqual(self.sent_note_ons(), [60])
        self.ended.assert_not_awaited()

    async def test_switching_the_port_closes_the_previous_one(self):
        with patch.object(mido, 'open_output') as open_output:
            await self.player.set_midi_out_port('Synth')

        self.output.close.assert_called_once()
        self.player.play_midi_message(note_on(60))
        open_output.return_value.send.assert_called_once()

    async def test_a_port_which_cannot_be_opened_is_ignored(self):
        with patch.object(mido, 'open_output', side_effect=OSError('busy')), \
                self.assertLogs('depinus', 'ERROR'):
            await self.player.set_midi_out_port('Synth')

        self.player.play_midi_message(note_on(60))

        self.output.send.assert_not_called()


if __name__ == '__main__':
    unittest.main()
