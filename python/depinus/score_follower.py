# Score follower: locates the player within a composition and spots wrong keys

import io
import mido

from bisect import bisect_left, bisect_right
from collections import deque
from statistics import median
from typing import NamedTuple

CHORD_SECONDS = 0.035         # score notes this close together form one onset
BACK_SECONDS = 0.5            # reach behind the position (late or repeated notes)
AHEAD_SECONDS = 3.0           # reach beyond the next onset
MAX_SKIPPED = 1               # onsets of a voice the player may leave out
SKIP_PENALTY = 0.5
OTHER_VOICE_PENALTY = 0.25    # per onset of the other hand passed without playing it
FORGETTING = 0.85             # weight of the past for the evidence of a position
LOCK_SCORE = 3.0              # evidence needed before a position is trusted
LOCK_ONSETS = 3
AMBIGUITY_MARGIN = 1.0
MAX_PLAUSIBLE = 8             # different continuations; identical repeats count once
SIGNATURE_ONSETS = 4          # upcoming onsets which tell continuations apart
MAX_MISSES = 3
MAX_HYPOTHESES = 500
SOFT_VELOCITY = 20            # softer wrong keys are regarded as grazed
MIN_PAUSE_SECONDS = 1.5
PAUSE_FACTOR = 3.0
CONFIRMING_KEYS = 2           # fitting keys needed after a pause before judging again
PLAYED_CHORD_SECONDS = 0.15   # keys pressed this close together belong to one chord
REMEMBERED_ONSETS = 16
REMEMBERED_VOICES = 6
DRUM_CHANNEL = 9


def read_notes(midi_data):
    '''Extracts the notes of a MIDI file.

        Parameters:
        midi_data: Binary content of the MIDI file

        Returns:
        A list of (seconds, pitch, voice) tuples. A voice is usually one hand.
    '''
    midi_file = mido.MidiFile(file=io.BytesIO(midi_data))
    notes = []
    tempos = []
    for track_index, track in enumerate(midi_file.tracks):
        tick = 0
        for message in track:
            tick += message.time
            if message.type == 'set_tempo':
                tempos.append((tick, message.tempo))
            elif message.type == 'note_on' and message.velocity > 0 and message.channel != DRUM_CHANNEL:
                notes.append((tick, message.note, (track_index, message.channel)))

    changes = [(0, 0.0, 500000)]  # tick, seconds, tempo
    for tick, tempo in sorted(tempos):
        last_tick, last_seconds, last_tempo = changes[-1]
        seconds = last_seconds + mido.tick2second(tick - last_tick, midi_file.ticks_per_beat, last_tempo)
        changes.append((tick, seconds, tempo))
    change_ticks = [change[0] for change in changes]

    def to_seconds(tick):
        base_tick, base_seconds, tempo = changes[bisect_right(change_ticks, tick) - 1]
        return base_seconds + mido.tick2second(tick - base_tick, midi_file.ticks_per_beat, tempo)

    # without separate tracks or channels the registers stand in for the hands
    single_voice = len({voice for _, _, voice in notes}) == 1
    return [(to_seconds(tick), pitch, int(pitch >= 60) if single_voice else voice)
            for tick, pitch, voice in notes]


class Hypothesis(NamedTuple):
    '''A possible position of the player'''

    position: int       # index of the latest onset reached
    score: float        # evidence for this position
    onsets: int         # number of onsets passed
    misses: int         # key presses in a row which did not fit
    used: frozenset     # (onset, pitch) already played
    voices: tuple       # voices of the latest matches


class ScoreFollower:
    '''Follows a player at any speed, tracking several candidate positions'''

    def __init__(self, notes):
        '''Constructor

        Parameters:
            notes: List of (seconds, pitch, voice) tuples
        '''
        self._times = []      # start time of each onset
        self._pitches = []    # {pitch: voice} of each onset
        for seconds, pitch, voice in sorted(notes, key=lambda note: note[0]):
            if not self._times or seconds - self._times[-1] > CHORD_SECONDS:
                self._times.append(seconds)
                self._pitches.append({})
            self._pitches[-1][pitch] = voice

        self._pitch_onsets = {}
        self._voice_onsets = {}
        for onset, pitches in enumerate(self._pitches):
            for pitch, voice in pitches.items():
                self._pitch_onsets.setdefault(pitch, []).append(onset)
                voice_onsets = self._voice_onsets.setdefault(voice, [])
                if not voice_onsets or voice_onsets[-1] != onset:
                    voice_onsets.append(onset)

        self._hypotheses = []   # best first
        self._unconfirmed = 0
        self._last_note_time = None
        self._last_miss_time = None
        self._tempo_ratios = deque(maxlen=8)  # played seconds per score second

    @property
    def is_synchronized(self):
        '''True if the position is known well enough to judge key presses.'''
        return bool(self._plausible())

    def note_on(self, pitch, velocity, time):
        '''Processes a key press.

            Parameters:
            pitch: MIDI note number as written in the score
            velocity: MIDI velocity of the key press
            time: Time of the key press in seconds

            Returns:
            The pitch which should have been played if the key is certainly wrong,
            otherwise None.
        '''
        plausible = self._plausible()
        if plausible and self._is_after_pause(plausible[0], time):
            self._unconfirmed = CONFIRMING_KEYS
        wrong = bool(plausible) and not any(
            self._find(hypothesis, pitch, allow_used=True) for hypothesis in plausible)

        if wrong and velocity < SOFT_VELOCITY:
            return None
        if wrong and self._unconfirmed:
            # the player may have jumped elsewhere => search again
            self._hypotheses = []
            self._unconfirmed = 0
            wrong = False
        elif not wrong:
            self._unconfirmed = max(0, self._unconfirmed - 1)

        expected = self._expected_pitch(plausible[0], pitch, time) if wrong else None
        self._advance(pitch, time)
        self._last_note_time = time
        return expected

    def _plausible(self):
        '''Hypotheses to judge the next key with; empty while unsynchronized.'''
        if not self._hypotheses:
            return []
        best = self._hypotheses[0]
        if best.score < LOCK_SCORE or best.onsets < LOCK_ONSETS or best.misses > 1:
            return []
        plausible = [h for h in self._hypotheses if h.score >= best.score - AMBIGUITY_MARGIN]
        continuations = {
            tuple(frozenset(pitches) for pitches in self._pitches[h.position:h.position + SIGNATURE_ONSETS])
            for h in plausible}
        return plausible if len(continuations) <= MAX_PLAUSIBLE else []

    def _find(self, hypothesis, pitch, allow_used=False):
        '''Finds the score note a key press belongs to, assuming a given position.

            Returns:
            A (penalty, onset) tuple or None if the key does not fit.
        '''
        position = hypothesis.position
        following = min(position + 1, len(self._times) - 1)
        latest = self._times[following] + AHEAD_SECONDS
        # the next notes of a played hand are in reach, however long it rests in between
        for voice in set(hypothesis.voices):
            voice_onsets = self._voice_onsets[voice]
            index = bisect_right(voice_onsets, position) + MAX_SKIPPED
            latest = max(latest, self._times[voice_onsets[min(index, len(voice_onsets) - 1)]])
        first_onset = bisect_left(self._times, self._times[position] - BACK_SECONDS)
        onsets = self._pitch_onsets.get(pitch, [])

        best = None
        for index in range(bisect_left(onsets, first_onset), len(onsets)):
            onset = onsets[index]
            if self._times[onset] > latest:
                break
            if not allow_used and (onset, pitch) in hypothesis.used:
                continue
            penalty = 0.01 * abs(onset - position)
            if best is not None and penalty >= best[0]:
                if onset > position:
                    break  # farther notes cannot be any better
                continue
            if onset > position:
                voice = self._pitches[onset][pitch]
                skipped = self._count_between(voice, position, onset)
                if skipped > MAX_SKIPPED:
                    continue
                penalty += SKIP_PENALTY * skipped
                for other in set(hypothesis.voices) - {voice}:
                    passed = self._count_between(other, position, onset)
                    penalty += OTHER_VOICE_PENALTY * max(0, passed - 1)
            if best is None or penalty < best[0]:
                best = (penalty, onset)
        return best

    def _count_between(self, voice, first, last):
        '''Number of onsets of a voice strictly between two onsets.'''
        onsets = self._voice_onsets[voice]
        return bisect_left(onsets, last) - bisect_right(onsets, first)

    def _advance(self, pitch, time):
        previous = self._hypotheses[0] if self._hypotheses else None
        # the keys of a wrong chord count as one miss
        count_miss = self._last_miss_time is None or time - self._last_miss_time > PLAYED_CHORD_SECONDS
        missed = False
        successors = {}

        def keep(hypothesis):
            other = successors.get(hypothesis.position)
            if other is None or (hypothesis.score, -hypothesis.misses) > (other.score, -other.misses):
                successors[hypothesis.position] = hypothesis

        for hypothesis in self._hypotheses:
            found = self._find(hypothesis, pitch)
            if found:
                keep(self._matched(hypothesis, found, pitch))
            elif self._find(hypothesis, pitch, allow_used=True):
                keep(hypothesis)  # key struck again
            else:
                missed = missed or hypothesis is previous
                if count_miss:
                    hypothesis = hypothesis._replace(
                        score=hypothesis.score - 1, misses=hypothesis.misses + 1)
                if hypothesis.misses < MAX_MISSES and hypothesis.score > 0:
                    keep(hypothesis)

        for onset in self._pitch_onsets.get(pitch, []):
            keep(Hypothesis(onset, 1.0, 1, 0, frozenset({(onset, pitch)}),
                            (self._pitches[onset][pitch],)))

        self._hypotheses = sorted(
            successors.values(), key=lambda h: (-h.score, h.misses, h.position))[:MAX_HYPOTHESES]

        if missed:
            self._last_miss_time = time
        elif previous and self._hypotheses and self._last_note_time is not None:
            score_seconds = self._times[self._hypotheses[0].position] - self._times[previous.position]
            if 0.05 < score_seconds < AHEAD_SECONDS:
                self._tempo_ratios.append((time - self._last_note_time) / score_seconds)

    def _matched(self, hypothesis, found, pitch):
        penalty, onset = found
        position = max(hypothesis.position, onset)
        used = frozenset(entry for entry in hypothesis.used if entry[0] >= position - REMEMBERED_ONSETS)
        return Hypothesis(
            position,
            FORGETTING * hypothesis.score + 1 - penalty,
            hypothesis.onsets + (onset > hypothesis.position),
            0,
            used | {(onset, pitch)},
            (hypothesis.voices + (self._pitches[onset][pitch],))[-REMEMBERED_VOICES:])

    def _is_after_pause(self, hypothesis, time):
        if self._last_note_time is None:
            return False
        upcoming = []
        for voice in set(hypothesis.voices):
            onsets = self._voice_onsets[voice]
            index = bisect_right(onsets, hypothesis.position)
            if index < len(onsets):
                upcoming.append(self._times[onsets[index]] - self._times[hypothesis.position])
        ratio = median(self._tempo_ratios) if self._tempo_ratios else 1.0
        threshold = max(MIN_PAUSE_SECONDS, PAUSE_FACTOR * ratio * min(upcoming, default=0))
        return time - self._last_note_time > threshold

    def _expected_pitch(self, hypothesis, pitch, time):
        '''The not yet played note of the played voices closest to the wrong key.'''
        position = hypothesis.position
        chord_open = time - self._last_note_time < PLAYED_CHORD_SECONDS
        candidates = []
        for voice in set(hypothesis.voices):
            onsets = self._voice_onsets[voice]
            start = bisect_left(onsets, position) if chord_open else bisect_right(onsets, position)
            for onset in onsets[start:]:
                unplayed = [p for p, v in self._pitches[onset].items()
                            if v == voice and (onset, p) not in hypothesis.used]
                if unplayed:
                    candidates.extend(unplayed)
                    break
        if not candidates:
            candidates = list(self._pitches[position])
        # on equal distance the higher note wins
        return min(candidates, key=lambda candidate: (abs(candidate - pitch), -candidate))
