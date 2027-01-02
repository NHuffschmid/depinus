// E4: answers note-ons on channel 1 with channel 2, driven by input events
const { Input, Output } = require('@julusian/midi');
const { openByName } = require('./lib/ports');

const output = openByName(new Output(), process.env.PHASE0_OUTPUT);
const input = new Input();

input.on('message', (deltaTime, [status, note, velocity]) => {
  if (status !== 0x90 || velocity === 0) return;
  if (note === 127) {
    input.closePort();
    output.closePort();
    process.exit(0);
  }
  output.sendMessage([0x91, note, 1]);
});

openByName(input, process.env.PHASE0_INPUT);
process.stdout.write('ready\n');
setTimeout(() => process.exit(1), 120000);
