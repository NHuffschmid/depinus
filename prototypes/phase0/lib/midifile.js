// Minimal stand-in for the parts of mido.MidiFile that Depinus uses (prototype)
const { parseMidi } = require('midi-file');

const DEFAULT_TEMPO = 500000;

function toMessage(event) {
  const time = event.deltaTime;
  if (event.meta) {
    const message = { time, type: 'meta', meta: event.type };
    if (event.type === 'setTempo') message.tempo = event.microsecondsPerBeat;
    if (event.type === 'text' || event.type === 'copyrightNotice' || event.type === 'trackName') {
      message.text = event.text;
    }
    return message;
  }
  const channel = event.channel;
  const channelMessage = (type, status, ...data) => ({ time, type, channel, bytes: [status | channel, ...data] });
  switch (event.type) {
    case 'noteOn':
      return channelMessage('note_on', 0x90, event.noteNumber, event.velocity);
    case 'noteOff':
      // midi-file turns "note on, velocity 0" into noteOff; mido keeps it as note_on
      return event.byte9
        ? channelMessage('note_on', 0x90, event.noteNumber, 0)
        : channelMessage('note_off', 0x80, event.noteNumber, event.velocity);
    case 'noteAftertouch':
      return channelMessage('polytouch', 0xA0, event.noteNumber, event.amount);
    case 'controller':
      return channelMessage('control_change', 0xB0, event.controllerType, event.value);
    case 'programChange':
      return channelMessage('program_change', 0xC0, event.programNumber);
    case 'channelAftertouch':
      return channelMessage('aftertouch', 0xD0, event.amount);
    case 'pitchBend': {
      const value = event.value + 8192;
      return channelMessage('pitchwheel', 0xE0, value & 0x7f, value >> 7);
    }
    case 'sysEx':
    case 'endSysEx':
      return { time, type: 'sysex', data: Array.from(event.data) };
    default:
      throw new Error('Unsupported event: ' + event.type);
  }
}

function mergeTracks(tracks) {
  const absolute = [];
  for (const track of tracks) {
    let tick = 0;
    for (const message of track) {
      tick += message.time;
      absolute.push({ tick, message });
    }
  }
  absolute.sort((a, b) => a.tick - b.tick); // stable, like Python's sorted()

  const merged = [];
  let previousTick = 0;
  let carried = 0;
  for (const { tick, message } of absolute) {
    const delta = tick - previousTick;
    previousTick = tick;
    if (message.meta === 'endOfTrack') {
      carried += delta;
    } else {
      merged.push({ ...message, time: delta + carried });
      carried = 0;
    }
  }
  merged.push({ time: carried, type: 'meta', meta: 'endOfTrack' });
  return merged;
}

function readMidi(buffer) {
  const data = parseMidi(buffer);
  const ticksPerBeat = data.header.ticksPerBeat;
  const tracks = data.tracks.map(track => track.map(toMessage));

  // Same as iterating over a mido.MidiFile: merged tracks, delta times in seconds
  let tempo = DEFAULT_TEMPO;
  const messages = mergeTracks(tracks).map(message => {
    const seconds = message.time > 0 ? message.time * tempo * 1e-6 / ticksPerBeat : 0;
    if (message.meta === 'setTempo') tempo = message.tempo;
    return { ...message, time: seconds };
  });
  const length = messages.reduce((sum, message) => sum + message.time, 0);

  return { ticksPerBeat, tracks, messages, length };
}

module.exports = { readMidi };
