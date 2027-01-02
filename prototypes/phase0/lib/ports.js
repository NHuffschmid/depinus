// Port names like mido reports them (on Windows: "<name> <index>")
function portNames(port) {
  return Array.from({ length: port.getPortCount() }, (_, index) => {
    const name = port.getPortName(index);
    return process.platform === 'win32' ? `${name} ${index}` : name;
  });
}

function openByName(port, wanted) {
  const index = portNames(port).indexOf(wanted);
  if (index < 0) throw new Error(`MIDI port not found: ${wanted}`);
  port.openPort(index);
  return port;
}

module.exports = { portNames, openByName };
