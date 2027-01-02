// E1/E3: runs a script inside an Electron utilityProcess and exits with its code
const { app, utilityProcess } = require('electron');
const path = require('path');

if (process.platform === 'linux') {
  app.commandLine.appendSwitch('no-sandbox');
  if (!process.env.DISPLAY) {
    // same switches as main.js in headless mode
    app.commandLine.appendSwitch('headless');
    app.commandLine.appendSwitch('disable-gpu');
  }
}

app.whenReady().then(() => {
  const script = process.env.PHASE0_SCRIPT || path.join(__dirname, 'list_ports.js');
  const child = utilityProcess.fork(script, [], { stdio: 'pipe', env: process.env });
  child.stdout.on('data', data => process.stdout.write(data));
  child.stderr.on('data', data => process.stderr.write(data));
  child.on('exit', code => app.exit(code));
});
