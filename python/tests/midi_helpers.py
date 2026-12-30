import io

import mido


def midi_bytes(messages):
    '''Builds a single track MIDI file (480 ticks = 0.5 s) from mido messages.'''
    midi_file = mido.MidiFile(ticks_per_beat=480)
    midi_file.tracks.append(mido.MidiTrack(messages))
    buffer = io.BytesIO()
    midi_file.save(file=buffer)
    return buffer.getvalue()


def note_on(note, time=0, velocity=60):
    return mido.Message('note_on', note=note, velocity=velocity, time=time)


def note_off(note, time=0):
    return mido.Message('note_off', note=note, velocity=0, time=time)
