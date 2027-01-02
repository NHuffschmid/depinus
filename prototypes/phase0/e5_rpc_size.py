"""E5: size of the Kaiserwalzer files as sent by the CalculatePlayDuration RPC"""
import json
from pathlib import Path

OUT = Path(__file__).resolve().parent / 'results' / 'e5'

entries = json.loads((OUT / 'mido.json').read_text(encoding='utf-8'))
velocity_zero = sum(1 for e in entries for m in e.get('messages', [])
                    if m[0] == 'midi' and m[1][0] & 0xF0 == 0x90 and m[1][2] == 0)
print(f'note_on with velocity 0 in merged events: {velocity_zero}')

rows = []
for entry in entries:
    data = (OUT / 'files' / f"{entry['index']}.mid").read_bytes()
    rpc = json.dumps({'commandType': 'rpc', 'method': 'CalculatePlayDuration',
                      'params': {'mididata': list(data)}}, separators=(',', ':'))
    rows.append((len(rpc), len(data), entry['name'], entry.get('length')))

limit = 2 ** 20  # default max_size of the Python websockets server
print(f'files whose RPC message exceeds {limit} bytes: {sum(r[0] > limit for r in rows)}')
for row in sorted(rows, reverse=True)[:4]:
    print(row)
for row in rows:
    if 'kaiser' in row[2].lower():
        print('Kaiserwalzer:', row)
