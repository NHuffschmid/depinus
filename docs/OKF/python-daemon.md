---
type: Software Component
title: Depinus Python Piano Daemon
description: Describes MIDI handling, playback, recording, WebSocket commands, RPC, and configuration.
tags:
  - depinus
  - python
  - midi
  - piano-daemon
generated:
  by: copilot-sdk/gpt-6-luna
  at: "2026-12-23T21:22:27Z"
status: stable
sources:
  - id: daemon-entry
    resource: ../../python/depinus/piano_daemon.py
    title: Piano Daemon orchestration
  - id: websocket-server
    resource: ../../python/depinus/websocket_server.py
    title: Piano Daemon WebSocket server
  - id: player
    resource: ../../python/depinus/piano_player.py
    title: MIDI playback
  - id: recorder
    resource: ../../python/depinus/piano_recorder.py
    title: MIDI recording
---

# Python Piano Daemon

## Modules and responsibilities

The Python service is in [`python/depinus`](../../python/depinus). Its entry
point, [`piano_daemon.py`](../../python/depinus/piano_daemon.py), assembles the
runtime components:

| Module | Responsibility |
| --- | --- |
| `piano_daemon.py` | Control logic, settings, WebSocket RPC, and orchestration |
| `websocket_server.py` | WebSocket server, JSON messages, commands, and RPC |
| `piano_player.py` | MIDI playback, pause, stop, seeking, and playback adjustments |
| `piano_recorder.py` | MIDI input, live display, and recording |
| `negative_feedback.py` | Practice session: MIDI-IN evaluation and error tone |
| `score_follower.py` | Hardware-independent tracking of the player's position in a composition |
| `midi_interface_observer.py` | Detection of available MIDI inputs and outputs |
| `composition.py` | Data object for title, composer, duration, and MIDI data |
| `config_utils.py` | Reading and persisting `depinus.conf` |
| `midi/calculate_duration.py` | MIDI duration calculation helper |

## Runtime behavior

1. The daemon reads settings and ports from `depinus.conf`.
2. It starts a WebSocket server and periodically polls for MIDI ports.
3. `mido` manages the MIDI input and output connections. Playback and recording
   tasks are asynchronous.
4. WebSocket commands control transport, tempo, dynamics, transposition, MIDI
   port selection, seeking, and playlist state.
5. MIDI notes, playback status, and recording events are sent to connected
   frontends.
6. When recording ends, the daemon uploads the MIDI data through the backend
   REST API and makes the saved composition available to clients.

The daemon registers the RPC methods `PlayComposition`,
`CalculatePlayDuration`, and `GetCurrentMidiData`. Message types, fields, and
examples are documented in
[`WEBSOCKET_INTERFACE.md`](../../WEBSOCKET_INTERFACE.md).

## Negative Feedback practice mode

When enabled, the loaded composition can be practiced on the MIDI-IN keyboard
at any speed; on-screen keys are not evaluated. STOP ends the session, as does
changing a selected MIDI port, and transport commands and playback requests are
rejected meanwhile.

[`score_follower.py`](../../python/depinus/score_follower.py) keeps several
position hypotheses and only judges a key while the position is well known.
It stays silent at the start, after jumps and, following a longer pause, until
the player's position is confirmed again. Missing notes are never errors.
Tracks or channels of the MIDI file are treated as hands; a single track is
split at middle C. Its tuning constants are at the top of the module.

A wrong key sounds, for 0.4 s on MIDI channel 1, the keys four semitones below
and two above the *expected* note (E → C and F♯) in up to three octaves, except
keys the player holds. Echoes of the error tone on MIDI-IN are ignored.
Enablement and volume are persisted as `negative_feedback_enabled` and
`negative_feedback_volume` in the `[Settings]` section of `depinus.conf`
(defaults: disabled, volume 90 %).

## Configuration and platform-specific behavior

Tempo, dynamics, transposition, and selected MIDI ports are persisted to
`depinus.conf`. On Linux, the recorder can optionally contact the USB reset
daemon to work around MIDI/ALSA device issues during startup. The reset is
skipped on Windows.

Development and packaging require Python 3.11 or newer and the dependencies
listed in [`HowToBuild.md`](../../HowToBuild.md). That guide specifies
`websockets` 11.0.3 as a known compatibility requirement. PyInstaller packages
`piano_daemon.py` as the executable used by Electron.
