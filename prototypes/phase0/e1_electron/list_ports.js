// E1: loads @julusian/midi inside a utilityProcess and reports the ports
const fs = require('fs');
const { Input, Output } = require('@julusian/midi');

function names(port) {
  return Array.from({ length: port.getPortCount() }, (_, i) => port.getPortName(i));
}

const result = JSON.stringify({
  electron: process.versions.electron,
  platform: `${process.platform}-${process.arch}`,
  inputs: names(new Input()),
  outputs: names(new Output())
});

if (process.env.PHASE0_RESULT) fs.writeFileSync(process.env.PHASE0_RESULT, result);
process.stdout.write(result + '\n', () => process.exit(0));
