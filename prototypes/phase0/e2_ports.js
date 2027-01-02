// E2: prints the port names reported by @julusian/midi as JSON
const { Input, Output } = require('@julusian/midi');

function names(port) {
  return Array.from({ length: port.getPortCount() }, (_, i) => port.getPortName(i));
}

console.log(JSON.stringify({ inputs: names(new Input()), outputs: names(new Output()) }));
