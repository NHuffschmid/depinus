// E3: Node port of the timing loop in PianoPlayer._play_mididata (tempo 1.0)
// Runs under Node or inside an Electron utilityProcess.
const fs = require('fs');
const os = require('os');
const path = require('path');
const { performance } = require('perf_hooks');
const { Output } = require('@julusian/midi');
const { readMidi } = require('./lib/midifile');
const { openByName } = require('./lib/ports');

const PEDALS = new Set([64, 66, 67]);
const sleep = milliseconds => new Promise(resolve => setTimeout(resolve, milliseconds));

async function main() {
  if (process.env.PHASE0_PRIORITY === 'high') {
    os.setPriority(os.constants.priority.PRIORITY_HIGH);
  }
  const midi = readMidi(fs.readFileSync(process.env.PHASE0_MIDI));
  const output = openByName(new Output(), process.env.PHASE0_OUTPUT);

  let playTime = 0;
  let timeBase = performance.now();
  for (const message of midi.messages) {
    if (message.time > 0) {
      if (playTime === 0) timeBase = performance.now();
      playTime += message.time;
      await sleep(Math.max(0, timeBase + playTime * 1000 - performance.now()));
    }
    if (message.type === 'note_on' || message.type === 'note_off' ||
        (message.type === 'control_change' && PEDALS.has(message.bytes[1]))) {
      output.sendMessage(message.bytes);
    }
  }
  await sleep(200);
  output.closePort();
}

main().then(() => process.exit(0), error => {
  console.error(error);
  process.exit(1);
});
