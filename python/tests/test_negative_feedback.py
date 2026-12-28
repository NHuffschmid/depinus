import asyncio
import io
import unittest

import mido

from depinus import negative_feedback
from depinus.negative_feedback import NegativeFeedback, error_tone_pitches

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


if __name__ == '__main__':
    unittest.main()
