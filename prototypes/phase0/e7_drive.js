// E7: plays a file in Chrome, by default in a hidden tab, controlled through the DevTools protocol
// Usage: node e7_drive.js <url> <midi file> <port name> <lookahead|lookahead-audio|timeout>
const { spawn } = require('child_process');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { readMidi } = require('./lib/midifile');

const CHROME = process.env.PHASE0_CHROME || 'C:\\Program Files (x86)\\Google\\Chrome\\Application\\chrome.exe';
const sleep = milliseconds => new Promise(resolve => setTimeout(resolve, milliseconds));

function events(file) {
  let now = 0;
  const result = [];
  for (const message of readMidi(fs.readFileSync(file)).messages) {
    now += message.time;
    if (message.type === 'note_on' || message.type === 'note_off') result.push([now, message.bytes]);
  }
  return result;
}

async function connect(profile) {
  const portFile = path.join(profile, 'DevToolsActivePort');
  for (let i = 0; i < 100 && !fs.existsSync(portFile); i++) await sleep(100);
  await sleep(200);
  const [port, endpoint] = fs.readFileSync(portFile, 'utf8').split('\n');
  const socket = new WebSocket(`ws://127.0.0.1:${port}${endpoint}`);
  await new Promise((resolve, reject) => { socket.onopen = resolve; socket.onerror = reject; });

  const pending = new Map();
  let id = 0;
  socket.onmessage = event => {
    const message = JSON.parse(event.data);
    pending.get(message.id)?.(message);
    pending.delete(message.id);
  };
  return (method, params = {}, sessionId) => new Promise((resolve, reject) => {
    pending.set(++id, message =>
      message.error ? reject(new Error(message.error.message)) : resolve(message.result));
    socket.send(JSON.stringify({ id, method, params, sessionId }));
  });
}

async function main() {
  const [url, file, portName, strategy] = process.argv.slice(2);
  const profile = fs.mkdtempSync(path.join(os.tmpdir(), 'depinus-e7-'));
  const chrome = spawn(CHROME, [
    `--user-data-dir=${profile}`, '--remote-debugging-port=0', '--no-first-run',
    '--no-default-browser-check', '--window-size=600,400', 'about:blank'
  ], { stdio: 'ignore' });
  const closed = new Promise(resolve => chrome.on('exit', resolve));

  try {
    const send = await connect(profile);
    await send('Browser.grantPermissions', { origin: new URL(url).origin, permissions: ['midi', 'midiSysex'] });
    const { targetId } = await send('Target.createTarget', { url });
    const { sessionId } = await send('Target.attachToTarget', { targetId, flatten: true });
    const evaluate = async expression => {
      const { result, exceptionDetails } = await send('Runtime.evaluate',
        { expression, awaitPromise: true, returnByValue: true, userGesture: true }, sessionId);
      if (exceptionDetails) throw new Error(exceptionDetails.exception.description);
      return result.value;
    };

    await sleep(1000);
    await evaluate('connect()');
    const midiInWorkers = await evaluate('midiInWorkers()');
    await evaluate(`window.job = play(${JSON.stringify(events(file))}, ${JSON.stringify(portName)}, ${JSON.stringify(strategy)}); 0`);
    if (process.env.PHASE0_VISIBLE !== '1') await send('Target.createTarget', { url: 'about:blank' });
    await sleep(500);
    const visibility = await evaluate('document.visibilityState');
    await evaluate('window.job');
    console.log(JSON.stringify({ midiInWorkers, visibility }));
    await send('Browser.close');
    await closed;
  } finally {
    chrome.kill();
    await sleep(1000);
    fs.rmSync(profile, { recursive: true, force: true, maxRetries: 10, retryDelay: 500 });
  }
}

main().then(() => process.exit(0), error => {
  console.error(error);
  process.exit(1);
});
