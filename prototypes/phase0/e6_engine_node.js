// E6: keeps ports open while the port disappears; errors must be catchable
const { Input, Output } = require('@julusian/midi');
const { openByName, portNames } = require('./lib/ports');

const report = text => process.stdout.write(text + '\n');
const scenario = process.env.PHASE0_SCENARIO;
const outputName = process.env.PHASE0_OUTPUT;
const inputName = process.env.PHASE0_INPUT;

let output = openByName(new Output(), outputName);
let input = openByName(new Input(), inputName);
input.on('message', () => {});

let sendErrors = 0;
let note = 0;
const playing = scenario === 'playing' && setInterval(() => {
  try {
    output.sendMessage([0x90, 40 + (note++ % 40), 1]);
    output.sendMessage([0x80, 40 + (note % 40), 0]);
  } catch (error) {
    if (sendErrors++ === 0) report('send failed: ' + error.message);
  }
}, 50);

let second = 0;
const heartbeat = setInterval(() => {
  const present = portNames(new Output()).includes(outputName);
  report(`alive ${second} port=${present}`);
  if (++second < 14) return;

  clearInterval(heartbeat);
  clearInterval(playing);
  output.closePort();
  input.closePort();
  output = openByName(new Output(), outputName);
  input = openByName(new Input(), inputName);
  output.sendMessage([0x90, 60, 1]);
  output.sendMessage([0x80, 60, 0]);
  report(`reconnected (send errors: ${sendErrors})`);
  output.closePort();
  input.closePort();
  process.exit(0);
}, 1000);
