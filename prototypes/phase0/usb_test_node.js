// Part of usb_test.py: playback, key input and optionally unplugging, in a utilityProcess
const fs = require('fs');
const os = require('os');
const { performance } = require('perf_hooks');
const { Input, Output } = require('@julusian/midi');
const { readMidi } = require('./lib/midifile');
const { openByName, portNames } = require('./lib/ports');

const PEDALS = new Set([64, 66, 67]);
const sleep = milliseconds => new Promise(resolve => setTimeout(resolve, milliseconds));
const report = text => process.stdout.write(text + '\n');
let output = openByName(new Output(), process.env.PHASE0_OUTPUT);

function silence() {
  for (let channel = 0; channel < 16; channel++) {
    output.sendMessage([0xB0 | channel, 64, 0]);
    output.sendMessage([0xB0 | channel, 123, 0]);
  }
}

async function tones(notes) {
  for (const note of notes) {
    output.sendMessage([0x90, note, 60]);
    await sleep(180);
    output.sendMessage([0x80, note, 0]);
  }
}

async function play() {
  const sent = [];
  let playTime = 0;
  let timeBase = performance.now();
  for (const message of readMidi(fs.readFileSync(process.env.PHASE0_MIDI)).messages) {
    if (message.time > 0) {
      if (playTime === 0) timeBase = performance.now();
      playTime += message.time;
      await sleep(Math.max(0, timeBase + playTime * 1000 - performance.now()));
    }
    const isNote = message.type === 'note_on' || message.type === 'note_off';
    if (isNote || (message.type === 'control_change' && PEDALS.has(message.bytes[1]))) {
      const before = performance.now();
      output.sendMessage(message.bytes);
      if (isNote) sent.push([before / 1000, (performance.now() - before) / 1000]);
    }
  }
  silence();
  report('node-sent ' + JSON.stringify(sent));
}

// Every key is answered with the fifth above. Echoes of the answers are not answered again.
async function keys(seconds) {
  const input = openByName(new Input(), process.env.PHASE0_INPUT);
  const answers = new Map();
  let pressed = 0;
  let echoes = 0;
  const other = new Set();
  input.on('message', (deltaTime, [status, note, velocity]) => {
    if ((status & 0xF0) !== 0x90 || velocity === 0) {
      if ((status & 0xF0) !== 0x80 && (status & 0xF0) !== 0x90) other.add(status.toString(16));
      return;
    }
    if (performance.now() - (answers.get(note) ?? -1000) < 300) {
      echoes++;
      return;
    }
    if (++pressed > 100) return;
    const answer = Math.min(127, note + 7);
    answers.set(answer, performance.now());
    output.sendMessage([0x90, answer, 50]);
    setTimeout(() => output.sendMessage([0x80, answer, 0]), 200);
  });
  await tones([72, 79]);
  await sleep(seconds * 1000);
  input.closePort();
  silence();
  await tones([79, 72]);
  report(`keys pressed: ${pressed}, echoes of sent notes: ${echoes}, other status bytes: ${[...other]}`);
}

const find = port => portNames(port).findIndex(name => name.startsWith('USB Midi Cable'));

// Ticks until the cable is pulled, then waits for it to return and plays three notes
async function unplug(seconds) {
  const deadline = performance.now() + seconds * 1000;
  let errors = 0;
  let gone = false;
  while (performance.now() < deadline && find(new Output()) >= 0) {
    try {
      await tones([60]);
    } catch {
      errors++;
    }
    await sleep(320);
  }
  gone = find(new Output()) < 0;
  if (!gone) return report('unplug: the cable was not pulled');
  report(`unplug: port disappeared, send errors: ${errors}`);
  output.closePort();
  while (performance.now() < deadline && find(new Output()) < 0) await sleep(500);
  if (find(new Output()) < 0) return report('unplug: port did not come back');
  await sleep(1000);
  output = new Output();
  output.openPort(find(output));
  await tones([60, 64, 67]);
  report('unplug: port came back and was reopened');
}

async function main() {
  os.setPriority(os.constants.priority.PRIORITY_HIGH);
  await play();
  await sleep(1000);
  await keys(20);
  if (process.env.PHASE0_UNPLUG === '1') {
    await sleep(1000);
    await unplug(45);
  }
  output.closePort();
}

main().then(() => process.exit(0), error => {
  console.error(error);
  process.exit(1);
});
