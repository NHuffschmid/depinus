---
type: Plan
title: Depinus TypeScript Migration and Web Edition Plan
description: Phased plan for replacing the Python Piano Daemon with TypeScript and adding a separate Web Edition.
tags:
  - depinus
  - plan
  - migration
  - web-midi
generated:
  by: copilot-sdk
  at: "2027-01-02T10:24:00Z"
status: draft
---

# TypeScript Migration and Web Edition Plan

This document describes planned work, not current behavior.

## 1. Goal

One TypeScript code base that produces two editions:

| Edition | Runs on | MIDI access | Archive | Remote control and headless |
| --- | --- | --- | --- | --- |
| Electron | Windows x64, Linux x64, Linux arm64 | `@julusian/midi` | Node.js backend and SQLite | Yes |
| Web | Browsers with Web MIDI | Web MIDI | Stored in the browser | No |

The Web Edition needs HTTPS or `localhost`. It does not work in Safari or on
iOS/iPadOS.

### Hosting: GitHub Pages

The Web Edition is published on GitHub Pages, including previews during
development.

* A [project page](https://nhuffschmid.github.io/depinus/) already exists. A
  repository has only one Pages site, so one GitHub Actions workflow has to
  deploy all parts together, for example:

  | Path | Content | Built from |
  | --- | --- | --- |
  | `/depinus/` | Existing project page | `main` |
  | `/depinus/app/` | Released Web Edition | `main` |
  | `/depinus/preview/` | Development preview | `develop` |

* The workflow has to check out the Git submodules.
* Pages has no fallback for single-page application routes. Use `HashRouter` in
  the Web Edition and set the Vite `base` to the published path.
* Pages cannot set COOP/COEP headers. For SQLite WebAssembly, use the
  `opfs-sahpool` storage, which allows only one open tab.
* All pages under `nhuffschmid.github.io` share one browser origin. Give
  preview and release separate storage names.
* Moving to a custom domain later changes the origin, and users lose the data
  stored in their browser. Decide on a domain before phase 7.

## 2. Starting point

* The [Python daemon](../python/depinus) has roughly 2,100 non-blank lines and
  [unit tests](../python/tests) for playback, recording, WebSocket server,
  daemon commands, score following and practice mode.
* The frontend and backend reach the daemon only through the
  [WebSocket protocol](../WEBSOCKET_INTERFACE.md). The daemon calls the backend
  REST API to save recordings.
* [`main.js`](../main.js) starts the daemon as a PyInstaller executable.
* The Linux [USB reset daemon](../scripts/midi_usb_reset_daemon.sh) is a Bash
  script. It stays.

## 3. Principles

1. **Replace one part at a time.** The Node engine speaks the same WebSocket
   protocol, so frontend and backend stay unchanged until phase 5.
2. **Keep Python until parity is proven.** Both engines remain selectable.
3. **Port first, improve later.** Behavior changes are listed explicitly and
   are not mixed into the port.
4. **Platform code stays at the edges.** The engine core imports no Node,
   Electron or browser APIs.
5. **Tests first.** Each module's tests are ported before the module.

### Hardware tests

* Test on the Windows development computer through the real USB MIDI adapter.
  loopMIDI and Pianoteq are not a real use case there.
* Keep hardware tests short. Do not run long test series without agreement.
* Announce audible tests and wait until the instrument is ready.
* [`usb_test.py`](../prototypes/phase0/usb_test.py) is the short check from
  phase 0.

## 4. Target structure

```text
engine/
  core/       player, recorder, score follower, practice mode, command handling
  midi/       messages and MIDI files (the subset of mido that Depinus uses)
  node/       @julusian/midi ports, WebSocket server, config, logging
  web/        Web MIDI ports, in-browser transport
```

The core receives everything platform-specific through interfaces: MIDI ports,
clock and scheduler, message transport, settings store, archive access and
logger.

The clock and scheduler interface matters from the start. Node can wait and
then send, whereas a browser has to schedule notes slightly ahead with
timestamps.

## 5. Phases

Sizes are relative: S, M, L.

| Phase | Result | Size |
| --- | --- | --- |
| 0 | Evaluation and go/no-go decision | S |
| 1 | MIDI layer verified against `mido` | M |
| 2 | Engine ported with tests | L |
| 3 | Electron runs either engine | M |
| 4 | **Milestone 1: Electron Edition without Python** | S |
| 5 | Frontend prepared for two editions | M |
| 6 | Web Edition for playback | M |
| 7 | **Milestone 2: complete hybrid edition** | L |

### Phase 0: Evaluation

**Status:** done on Windows. The Linux tests are postponed; run them before
Milestone 1. See the [results](phase0-results.md).

Throwaway prototypes that answer whether the approach works. The thresholds
were used as proposed.

| # | Question | Passes when |
| --- | --- | --- |
| E1 | Does `@julusian/midi` load in a packaged Electron `utilityProcess` on all three targets? | Loads and lists ports without a compiler, including on the Raspberry Pi |
| E2 | Are port names the same as with Python? | Saved selections still match, or a conversion rule is known |
| E3 | Is playback timing good enough? | Median and 95th percentile deviation are no worse than Python; no outliers above 30 ms, also under load |
| E4 | Is input latency good enough for practice mode? | Key-to-error-tone latency is no worse than Python |
| E5 | Can MIDI files be read equivalently? | Events and durations match `mido` for every file in the archive |
| E6 | What happens when the adapter is unplugged? | No crash while idle, playing or recording |
| E7 | Is Web MIDI playback stable? | Meets E3 in Chrome with the tab hidden |

Method for E3 and E4: send through a virtual loopback port (for example
loopMIDI on Windows, ALSA virtual ports on Linux), timestamp the arrivals and
run the same test files with both engines. Finish with a listening test on a
real piano.

The E7 prototype can be published as the first preview, using a self-made test
file.

E7 also decides where the browser engine runs. Web MIDI is not available in Web
Workers (confirmed in Chrome), so the engine runs on the main thread with a
Worker as timer.

**Decision gate:** continue if E1 to E6 pass. If only E7 fails, continue with
the Electron Edition and reconsider the Web Edition.

### Phase 1: Foundation and MIDI layer

- [ ] Set up `engine/` with TypeScript and Vitest
- [ ] Define the interfaces from section 4
- [ ] Implement messages: notes, control change, program change, required meta
      events, copy, bytes
- [ ] Implement files: read, save, merge tracks, apply tempo changes, duration
      (for example on top of `midi-file`)
- [ ] Implement ports: list, open, close, send, reset (all notes off and reset
      all controllers on all 16 channels)
- [ ] Generate reference results with `mido` and compare them in tests

**Starting point:**
[`lib/midifile.js`](../prototypes/phase0/lib/midifile.js) reads all archive
files like `mido` does. It cannot save files yet and has no `copy`.
[`e5_compare.js`](../prototypes/phase0/e5_compare.js) shows the comparison, and
[`lib/ports.js`](../prototypes/phase0/lib/ports.js) the port names.

`midi-file` reports "note on with velocity 0" as note off. The reader has to
restore it.

**Done when:** all archive files give matching results.

### Phase 2: Port the engine

In this order, each with its tests:

1. Settings and logging
2. Score follower
3. Negative Feedback
4. Player
5. Recorder and MIDI interface observer
6. WebSocket server
7. Command handling and recording upload (`piano_daemon.py`)

Known pitfalls:

| Topic | What to do |
| --- | --- |
| JavaScript has no `asyncio` task cancellation | Use `AbortController` and a cancellable wait |
| Python handles one message per client at a time; `ws` does not wait for async handlers | Queue messages per client |
| The recorder polls the input every millisecond | React to input events and timestamp on arrival (intentional change) |
| The player writes `composition.mid` to the home directory | Parse from memory (intentional change) |
| The port filter uses `python-rtmidi` client names | Check which names `@julusian/midi` reports |
| `mido` appends the port index on Windows | Report ports as `<name> <index>` |
| Sending to an unplugged port throws | Catch the exception and stop playback |
| `depinus.conf` is shared with Electron and edited by users | Keep keys and values such as `True`/`False`; test port names containing special characters |

**Done when:** the ported tests pass and the engine runs standalone with the
existing frontend and backend.

### Phase 3: Integrate into Electron

- [ ] Start the engine in an Electron `utilityProcess`, also in headless mode
- [ ] Raise the priority of the engine process (see phase 0, E3)
- [ ] Select the engine with a temporary switch, for example
      `DEPINUS_ENGINE=python|node`
- [ ] Add `@julusian/midi` to the root dependencies and mark it `external` in
      esbuild
- [ ] Update packaging and VS Code launch configurations
- [ ] Keep the USB reset trigger and retest the ALSA timing problem
- [ ] Use the Node engine in daily practice on all targets

**Done when:** all functions work on all three targets, E3 and E4 still pass in
the packaged app, and a longer session shows no hanging notes or growing delay.

### Phase 4: Remove Python (Milestone 1)

- [ ] Make the Node engine the only engine and remove the switch
- [ ] Delete `python/` and the PyInstaller build step
- [ ] Clean up `package.json` (including `prepackage`, which refers to a
      missing `scripts/prepackage.js`), `copy-esbuild-assets.js`,
      `scripts/clean.js` and `scripts/build_release_package.js`
- [ ] Update `HowToBuild.md`, OKF documents, launch configurations and
      `CHANGELOG.md`
- [ ] Check build agents and release all three packages

**Done when:** a fresh machine with only Node.js builds the release packages.

### Phase 5: Prepare the frontend

These steps change no behavior in the Electron Edition.

- [ ] Replace the scattered `fetch` calls with one archive interface
- [ ] Put a transport interface behind `useDepinusWebSocket`, so that the same
      JSON messages can go over a WebSocket or to an in-browser engine
- [ ] Bundle the Basic Pitch model, which is currently loaded from `unpkg.com`
- [ ] Add a build setting for the edition and hide unsupported functions

### Phase 6: Web Edition for playback

- [ ] Web MIDI ports and look-ahead scheduling. Keep the look-ahead short,
      because Chrome cannot discard messages that are already scheduled
- [ ] Use one `send()` per point in time, and play a nearly silent tone that
      starts before the first note (see phase 0, E7)
- [ ] Permission prompt and clear messages for unsupported browsers
- [ ] Read-only archive shipped with the application
- [ ] Playback, transport, tempo, dynamics, transposition, score display
- [ ] Deploy preview and release to GitHub Pages (see section 1)

**Done when:** testers can play from the archive on a real piano in supported
browsers.

### Phase 7: Complete Web Edition (Milestone 2)

- [ ] Editable archive, for example SQLite WebAssembly with `opfs-sahpool`
- [ ] Archive import and export compatible with the Electron Edition
- [ ] Recording and Negative Feedback
- [ ] Playlists
- [ ] Request persistent storage and offer backups
- [ ] Offline support as a Progressive Web App
- [ ] Build and test both editions automatically

## 6. Main risks

| Risk | Countermeasure | Checked in |
| --- | --- | --- |
| Timing worse than Python | Measure early; separate process | E3, phase 3 |
| Prebuilt MIDI binary unusable on a target | Test on real devices first | E1 |
| Subtle behavior differences | Ported tests, `mido` comparison, parallel operation | Phases 1 to 3 |
| Browser throttles hidden tabs | Worker timer, look-ahead and silent tone | E7, phase 6 |
| Browser data gets deleted | Persistent storage and export | Phase 7 |
| Two archive implementations drift apart | Shared schema and shared tests | Phases 5 and 7 |

## 7. Open decisions

1. **Archive in the Web Edition:** publishing it is distribution. The files by
   [Bernd Krueger](../midi_archive/BerndKrueger/license.txt) require
   attribution and identical license conditions. The rights to the other files
   and the composer images need to be checked. Decide before the first preview
   that contains archive content.
2. **Scope of the Web Edition:** is a playback-only version (phase 6) worth
   releasing on its own?
3. **Custom domain:** see hosting in section 1.
