---
type: Report
title: Depinus Migration Phase 0 Results
description: Measured results of the evaluation phase of the TypeScript migration plan.
tags:
  - depinus
  - migration
  - evaluation
  - web-midi
generated:
  by: copilot-sdk
  at: "2027-01-02T12:45:00Z"
status: draft
---

# Phase 0 Results

Evaluation for the [migration plan](typescript-migration-plan.md), measured
with the [prototypes](../prototypes/phase0/README.md).

## Summary

| # | Question | Windows x64 | Linux x64 and arm64 |
| --- | --- | --- | --- |
| E1 | `@julusian/midi` in a packaged `utilityProcess` | Passed | Postponed |
| E2 | Port names | Passed with a conversion rule | Postponed |
| E3 | Playback timing | Passed, no worse than Python | Postponed |
| E4 | Input latency | Passed | Postponed |
| E5 | MIDI file reading | Passed (platform independent) | - |
| E6 | Adapter unplugged | Passed with the real adapter | Postponed |
| E7 | Web MIDI in a hidden Chrome tab | Passed with workarounds | Not tested |

**The approach works on Windows.** The Linux tests are postponed, so the
project continues with Windows results only.

The loopback measurements do not represent daily use on the Windows
development computer. See [Real USB adapter](#real-usb-adapter), which also
corrects the absolute timing values.

Test system: Windows 11 (build 26300), 8 logical cores, Python 3.11.9 with
`mido` 1.3.3, Node.js 22.18.0, Electron 37.3.1, `@julusian/midi` 3.9.0, Chrome,
loopMIDI as virtual loopback. "Under load" means 6 busy processes.

## Real USB adapter

A short test through the connected USB MIDI adapter, without loopMIDI running.
Python used the real `PianoPlayer`, Node ran in an Electron `utilityProcess`
with raised priority. Both played the first 12 s of "Für Elise" (111 notes).
The values are the deviation of the `send()` calls from the nominal time, not
the arrival at the instrument.

| Engine | 95th percentile | Worst | Longest `send()` call |
| --- | --- | --- | --- |
| Python | 7.2 ms | 8.0 ms | 1.0 ms |
| Node in Electron | 8.3 ms | 8.9 ms | 1.5 ms |

* **Key input:** 7 keys pressed and answered. The instrument did not echo the
  sent notes.
* **Unplugging:** Node noticed that the port disappeared and came back, and
  reopened it.
* **Listening test:** everything sounded good.
* **Timer resolution:** in this state a 10 ms wait takes 15.6 ms in both
  Python and Node (`timer_resolution.js`). This explains the values of about
  8 ms. During the loopback measurements the system timer was evidently finer,
  so the deviations in E3 are lower than in daily use, for both engines.

Waiting only until shortly before a note and then polling would make the Node
engine more exact than Python is today. This is a possible later improvement,
not part of the port.

## E1: Loading in Electron

The package loads in a `utilityProcess`, both unpackaged and packaged with
`electron-packager`. The prebuilt binary is used; nothing is compiled or
rebuilt. The package contains the binaries of all platforms.

## E2: Port names

`mido` appends the port index, `@julusian/midi` does not:

| `mido` | `@julusian/midi` |
| --- | --- |
| `USB Midi Cable 1` | `USB Midi Cable` |

Reporting `<name> <index>` gives the same names as `mido`, so saved selections
in `depinus.conf` stay valid.

## E3: Playback timing

Python uses the real `PianoPlayer`. Node and Electron use a port of its timing
loop. Deviation from the nominal time, six runs per engine under load:

| Engine | 95th percentile (typical) | Notes off by more than 30 ms | Worst |
| --- | --- | --- | --- |
| Python, as today | 1.7 ms | 9 | 58 ms |
| Node, normal priority | 2.6 ms | 8 | 47 ms |
| Electron, normal priority | 1.8 ms | 21 | 53 ms |
| **Node, raised priority** | 1.7 ms | **0** | 4 ms |
| **Electron, raised priority** | 1.2 ms | **0** | 3 ms |

Without load all engines were equal, apart from single notes (worst: Python
28 ms, Electron with normal priority 55 ms).

The engine process should raise its priority with
`os.setPriority(os.constants.priority.PRIORITY_HIGH)`. This needs no extra
rights on Windows.

## E4: Input latency

Time from a key press on the loopback port to the response, 200 keys. Python
uses the real `PianoRecorder`.

| Engine | Idle median / worst | Under load median / worst |
| --- | --- | --- |
| Python | 1.3 / 4.0 ms | 1.0 / 1.8 ms |
| Node | 0.9 / 1.5 ms | 0.3 / 1.1 ms |
| Electron | 1.0 / 2.3 ms | 0.3 / 0.8 ms |

## E5: MIDI file reading

All 615 files (archive database, `midi_archive`, startup jingle) give the same
tracks, merged events, times and lengths as `mido`: 3.8 million merged events.

`midi-file` reports "note on with velocity 0" as note off. The reader has to
restore it to behave like `mido`.

The "Kaiserwalzer" file from `backlog.txt` is corrupt and is not tested.

## E6: Port disappears

Simulated by closing loopMIDI while the port was idle, playing or recording.
The real adapter was unplugged once, see above.

* Node and Electron did not crash, noticed that the port disappeared and came
  back, and could reopen it.
* Sending to a removed port throws an exception on every call. The player has
  to catch it and stop.
* With Python, playback ended with an exception. Whether the complete daemon
  crashes was not tested.

## E7: Web MIDI

Playback in a hidden Chrome tab, timed by a Web Worker, with 100 ms look-ahead.

| Finding | Result |
| --- | --- |
| Web MIDI in a Web Worker | Not available |
| Plain `setTimeout` | Up to 18 s late |
| Several messages with the same timestamp | Reordered, including note off and note on of the same key |
| One `send()` per point in time | Order correct |
| Under load, tab visible | Worst 3 ms |
| Under load, tab hidden | Delays of several seconds |
| Under load, tab hidden, nearly silent tone | Worst 4 ms, 6 runs |
| Tab hidden for 7 minutes, silent tone, idle | Worst 3 ms, 4570 notes |

The tone (30 Hz, about -60 dB) keeps Chrome from lowering the priority of the
hidden tab. It has to start about 1.5 s before the first note; otherwise notes
in the first seconds were up to 0.9 s late.

This relies on Chrome's current behavior. Chrome will show the tab as playing
audio. Firefox, Edge and Android were not tested.

## Open points

* E1 to E4 and E6 on Linux x64 and the Raspberry Pi (postponed). Raising the
  priority usually needs extra rights on Linux.
