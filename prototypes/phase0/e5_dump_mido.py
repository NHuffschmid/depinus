"""E5: extracts all MIDI files and dumps how mido reads them"""
import io
import json
import sqlite3
from pathlib import Path

import mido

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
OUT = HERE / 'results' / 'e5'
META_NAMES = {'set_tempo': 'setTempo', 'text': 'text', 'copyright': 'copyrightNotice',
              'track_name': 'trackName', 'end_of_track': 'endOfTrack'}


def sources():
    database = sqlite3.connect((ROOT / 'depinus.db').as_uri() + '?mode=ro', uri=True)
    query = ('SELECT composer.surname, composition.name, composition.midifile FROM composition '
             'JOIN composer ON composer.id = composition.composer_id ORDER BY composition.id')
    for surname, name, data in database.execute(query):
        yield f'db: {surname} - {name}', bytes(data)
    database.close()
    for path in sorted([*ROOT.glob('midi_archive/**/*.mid'), ROOT / 'startup_jingle.mid']):
        yield str(path.relative_to(ROOT)), path.read_bytes()


def canonical(message):
    if message.is_meta:
        value = None
        if message.type == 'set_tempo':
            value = message.tempo
        elif message.type in ('text', 'copyright'):
            value = message.text
        elif message.type == 'track_name':
            value = message.name
        return ['meta', META_NAMES.get(message.type), value, message.time]
    if message.type == 'sysex':
        return ['sysex', list(message.data), message.time]
    return ['midi', list(message.bytes()), message.time]


def main():
    (OUT / 'files').mkdir(parents=True, exist_ok=True)
    result = []
    for index, (name, data) in enumerate(sources()):
        (OUT / 'files' / f'{index}.mid').write_bytes(data)
        entry = {'index': index, 'name': name}
        try:
            midi_file = mido.MidiFile(file=io.BytesIO(data))
            entry['tracks'] = [[canonical(m) for m in track] for track in midi_file.tracks]
            entry['messages'] = [canonical(m) for m in midi_file]
            entry['length'] = midi_file.length
        except Exception as error:
            entry['error'] = f'{type(error).__name__}: {error}'
        result.append(entry)
    (OUT / 'mido.json').write_text(json.dumps(result), encoding='utf-8')
    print(f'{len(result)} files dumped, {sum("error" in e for e in result)} errors')


if __name__ == '__main__':
    main()
