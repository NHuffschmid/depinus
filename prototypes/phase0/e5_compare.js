// E5: compares the Node reader with the mido dump (run e5_dump_mido.py first)
const fs = require('fs');
const path = require('path');
const { readMidi } = require('./lib/midifile');

const OUT = path.join(__dirname, 'results', 'e5');
const KNOWN_META = new Set(['setTempo', 'text', 'copyrightNotice', 'trackName', 'endOfTrack']);

function canonical(message) {
  if (message.type === 'meta') {
    const known = KNOWN_META.has(message.meta);
    return ['meta', known ? message.meta : null, message.tempo ?? message.text ?? null, message.time];
  }
  if (message.type === 'sysex') return ['sysex', message.data, message.time];
  return ['midi', message.bytes, message.time];
}

function firstDifference(expected, actual) {
  const count = Math.max(expected.length, actual.length);
  for (let i = 0; i < count; i++) {
    const a = expected[i];
    const b = actual[i];
    const same = a && b &&
      JSON.stringify(a.slice(0, -1)) === JSON.stringify(b.slice(0, -1)) &&
      Math.abs(a.at(-1) - b.at(-1)) < 1e-9;
    if (!same) return `#${i}: mido ${JSON.stringify(a)} / node ${JSON.stringify(b)}`;
  }
  return null;
}

const expected = JSON.parse(fs.readFileSync(path.join(OUT, 'mido.json'), 'utf8'));
const failures = [];
let matching = 0;
let events = 0;

for (const entry of expected) {
  let midi;
  try {
    midi = readMidi(fs.readFileSync(path.join(OUT, 'files', `${entry.index}.mid`)));
  } catch (error) {
    if (!entry.error) failures.push(`${entry.name}: node fails: ${error.message}`);
    else matching++;
    continue;
  }
  if (entry.error) {
    failures.push(`${entry.name}: only mido fails: ${entry.error}`);
    continue;
  }

  let difference = null;
  if (entry.tracks.length !== midi.tracks.length) difference = 'different number of tracks';
  entry.tracks.forEach((track, i) => {
    difference ??= firstDifference(track, (midi.tracks[i] ?? []).map(canonical));
  });
  difference ??= firstDifference(entry.messages, midi.messages.map(canonical));
  if (!difference && Math.abs(entry.length - midi.length) > 1e-6) {
    difference = `length ${entry.length} / ${midi.length}`;
  }

  if (difference) failures.push(`${entry.name}: ${difference}`);
  else matching++;
  events += entry.messages.length;
}

console.log(`${matching} of ${expected.length} files match (${events} merged events compared)`);
failures.slice(0, 20).forEach(failure => console.log(' - ' + failure));
if (failures.length > 20) console.log(` ... and ${failures.length - 20} more`);
fs.writeFileSync(path.join(OUT, 'failures.json'), JSON.stringify(failures, null, 1));
process.exitCode = failures.length ? 1 : 0;
