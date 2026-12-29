# Negative feedback: sounds a dissonant tritone when the player hits a wrong key

import asyncio
import mido
import time

from depinus import logger
from depinus.score_follower import ScoreFollower, read_notes

TONE_SECONDS = 0.4
ECHO_SECONDS = 0.2       # instruments may send the error tone back to MIDI IN
ERROR_TONE_CHANNEL = 0
LOWEST_KEY = 21          # A0
HIGHEST_KEY = 108        # C8
MIN_VOLUME = 10          # percent
MAX_VOLUME = 100


def clamp_volume(volume):
    '''Limits an error tone volume to the supported range.'''
    return max(MIN_VOLUME, min(MAX_VOLUME, int(volume)))


def error_tone_pitches(expected, held=()):
    '''Keys of the error tone: a tritone around the missed note in three octaves.

        Parameters:
        expected: MIDI note number which should have been played
        held: Keys pressed by the player, which must not be touched
    '''
    pitches = (expected + octave + offset for octave in (-12, 0, 12) for offset in (-4, 2))
    return [pitch for pitch in pitches if LOWEST_KEY <= pitch <= HIGHEST_KEY and pitch not in held]


class NegativeFeedback:
    '''Practice session comparing the MIDI input with a composition'''

    def __init__(self, midi_data, send, transposition, volume, clock=time.monotonic):
        '''Constructor

        Parameters:
            midi_data: Binary content of the MIDI file to practice
            send: Routine sending a mido message to the MIDI output
            transposition: Callable returning the semitone offset
            volume: Callable returning the error tone volume in percent
            clock: Callable returning the time in seconds
        '''
        notes = read_notes(midi_data)
        if not notes:
            raise ValueError('Composition contains no notes')
        self._follower = ScoreFollower(notes)
        self._send = send
        self._transposition = transposition
        self._volume = volume
        self._clock = clock
        self._held = set()
        self._echoes = []        # (note, velocity, deadline) possibly returning via MIDI IN
        self._tone = []
        self._tone_started = 0
        self._release_task = None

    @property
    def is_synchronized(self):
        '''True if the player's position is known.'''
        return self._follower.is_synchronized

    def handle(self, message):
        '''Processes a note_on or note_off message of the MIDI input.'''
        now = self._clock()
        pressed = message.type == 'note_on' and message.velocity > 0
        if not pressed and message.note in self._held:
            self._held.discard(message.note)
            return
        if self._is_echo(message.note, message.velocity if pressed else 0, now) or not pressed:
            return

        self._held.add(message.note)
        transposition = self._transposition()
        expected = self._follower.note_on(message.note - transposition, message.velocity, now)
        if expected is not None:
            logger.info('Wrong key %d, expected %d' % (message.note, expected + transposition))
            self._sound(expected + transposition, now)

    def stop(self):
        '''Silences a sounding error tone.'''
        if self._release_task is not None:
            self._release_task.cancel()
            self._release_task = None
        for pitch in self._tone:
            self._send_note('note_off', pitch, 0)
        self._tone = []

    def _is_echo(self, note, velocity, now):
        self._echoes = [echo for echo in self._echoes if echo[2] >= now]
        for echo in self._echoes:
            if echo[0] == note and echo[1] == velocity:
                self._echoes.remove(echo)
                return True
        return False

    def _sound(self, expected, now):
        # a wrong chord gives a single signal only
        if self._tone and now - self._tone_started < TONE_SECONDS / 2:
            return
        self.stop()
        velocity = max(1, min(127, round(127 * self._volume() / 100)))
        self._tone = error_tone_pitches(expected, self._held)
        self._tone_started = now
        for pitch in self._tone:
            self._send_note('note_on', pitch, velocity)
        self._release_task = asyncio.get_running_loop().create_task(self._release())

    async def _release(self):
        await asyncio.sleep(TONE_SECONDS)
        self._release_task = None
        self.stop()

    def _send_note(self, message_type, note, velocity):
        # the release velocity of an echoed note_off is irrelevant
        self._echoes.append((note, velocity if message_type == 'note_on' else 0,
                             self._clock() + ECHO_SECONDS))
        self._send(mido.Message(message_type, note=note, velocity=velocity, channel=ERROR_TONE_CHANNEL))
