import io
import random
import unittest

import mido

from depinus.score_follower import ScoreFollower, read_notes

E4 = 64
BEAT = 0.5


def two_hand_score(length=80):
    '''A melody in eighths with a bass note on every second melody note.'''
    rng = random.Random(1)
    notes = []
    for index in range(length):
        notes.append((index * BEAT, rng.choice([60, 62, 64, 65, 67, 69, 71, 72, 74, 76]), 'right'))
        if index % 2 == 0:
            notes.append((index * BEAT, rng.choice([36, 40, 41, 43, 45, 47, 48]), 'left'))
    return notes


class Player:
    '''Feeds a follower with score notes at a given speed'''

    def __init__(self, notes):
        self.notes = sorted(notes, key=lambda note: note[0])
        self.follower = ScoreFollower(notes)
        self.clock = 0.0
        self.score_time = None
        self.errors = []

    def play(self, notes, speed=1.0):
        for seconds, pitch, _ in notes:
            if self.score_time is not None:
                self.clock += max(0, seconds - self.score_time) / speed
            self.score_time = seconds
            self.press(pitch)

    def press(self, pitch, velocity=70):
        expected = self.follower.note_on(pitch, velocity, self.clock)
        if expected is not None:
            self.errors.append(expected)
        return expected

    def next_beat(self, notes):
        '''Lets time pass until the first of the notes is due.'''
        self.clock += notes[0][0] - self.score_time
        self.score_time = notes[0][0]


class ScoreFollowerTest(unittest.TestCase):

    def test_reports_the_note_which_should_have_been_played(self):
        melody = [60, 67, 65, 62, 72, 69, E4, 71, 74, 76]
        player = Player([(i * BEAT, pitch, 'right') for i, pitch in enumerate(melody)])
        player.play(player.notes[:6])
        player.next_beat(player.notes[6:])

        self.assertEqual(player.press(E4 - 1), E4)

    def test_follows_any_speed_and_speed_changes_without_errors(self):
        player = Player(two_hand_score())
        player.play(player.notes[:30], speed=0.3)
        player.play(player.notes[30:70], speed=2.5)
        player.play(player.notes[70:], speed=0.8)

        self.assertTrue(player.follower.is_synchronized)
        self.assertEqual(player.errors, [])

    def test_missing_notes_and_playing_one_hand_are_no_errors(self):
        player = Player(two_hand_score())
        melody = [note for note in player.notes if note[2] == 'right']
        player.play([note for index, note in enumerate(melody) if index % 7 != 3])

        self.assertTrue(player.follower.is_synchronized)
        self.assertEqual(player.errors, [])

    def test_stays_silent_before_the_position_is_known(self):
        player = Player(two_hand_score())

        for pitch in (61, 66, 73):
            self.assertIsNone(player.press(pitch))
            player.clock += BEAT
        self.assertFalse(player.follower.is_synchronized)

    def test_wrong_keys_are_detected_while_playing_on(self):
        player = Player(two_hand_score())
        player.play(player.notes[:30])
        player.play([(player.notes[30][0], 61, 'wrong')])
        player.play(player.notes[31:60])
        player.play([(player.notes[60][0], 61, 'wrong')])

        self.assertEqual(len(player.errors), 2)

    def test_restarting_elsewhere_after_a_pause_is_silent_and_resynchronizes(self):
        player = Player(two_hand_score())
        player.play(player.notes[:60])
        player.clock += 5
        player.score_time = None
        player.play(player.notes[9:40])

        self.assertEqual(player.errors, [])
        self.assertTrue(player.follower.is_synchronized)

    def test_grazed_keys_are_ignored(self):
        player = Player(two_hand_score())
        player.play(player.notes[:30])

        self.assertIsNone(player.press(61, velocity=10))
        self.assertIsNotNone(player.press(61, velocity=60))


class ReadNotesTest(unittest.TestCase):

    def test_reads_seconds_across_tempo_changes_and_hands_from_tracks(self):
        midi_file = mido.MidiFile(ticks_per_beat=480)
        tempo_and_right = mido.MidiTrack([
            mido.MetaMessage('set_tempo', tempo=500000, time=0),
            mido.Message('note_on', note=72, velocity=60, time=0),
            mido.Message('note_on', note=72, velocity=0, time=480),
            mido.MetaMessage('set_tempo', tempo=1000000, time=0),
            mido.Message('note_on', note=74, velocity=60, time=480)])
        left = mido.MidiTrack([
            mido.Message('note_on', note=48, velocity=60, time=480),
            mido.Message('note_on', channel=9, note=35, velocity=60, time=0)])
        midi_file.tracks.extend([tempo_and_right, left])
        buffer = io.BytesIO()
        midi_file.save(file=buffer)

        notes = sorted(read_notes(buffer.getvalue()))

        self.assertEqual([(seconds, pitch) for seconds, pitch, _ in notes], [(0.0, 72), (0.5, 48), (1.5, 74)])
        self.assertEqual(notes[0][2], notes[2][2])
        self.assertNotEqual(notes[0][2], notes[1][2])


if __name__ == '__main__':
    unittest.main()
