---
type: Software Component
title: Depinus Frontend
description: Describes the React interface, routes, runtime connections, and client build and tests.
tags:
  - depinus
  - frontend
  - react
generated:
  by: copilot-sdk/gpt-6-luna
  at: "2026-12-23T21:22:27Z"
status: stable
sources:
  - id: app-entry
    resource: ../../www/client/src/App.tsx
    title: Frontend application and routes
  - id: websocket-hook
    resource: ../../www/client/src/custom-hooks/useDepinusWebsocket.ts
    title: Frontend Piano Daemon WebSocket client
  - id: client-package
    resource: ../../www/client/package.json
    title: Frontend dependencies and scripts
---

# Frontend

## Technology and entry points

The frontend is in [`www/client`](../../www/client) and uses React 18,
TypeScript, Vite, and React Router. The entry point
[`src/main.tsx`](../../www/client/src/main.tsx) renders
[`App`](../../www/client/src/App.tsx), which establishes application state,
connections, and the top-level layout. Vite is configured in
[`vite.config.ts`](../../www/client/vite.config.ts).

The main routes are:

| Route | Page | Purpose |
| --- | --- | --- |
| `/` | Home | Home view and navigation |
| `/Archive` | Archive | Composer and composition archive |
| `/Playlist` | Playlist | Playlists |
| `/Score` | Score | Music notation display |
| `/Settings` | Settings | Settings |
| `/About` | About | Version and system information |

The shared application view includes the virtual piano keyboard, transport and
dashboard controls, progress bar, and circle of fifths.

The [`Settings`](../../www/client/src/Pages/Settings.tsx) page is split into
the tabs Playback (tempo, transposition, dynamics), Practice (Negative
Feedback), Appearance (colors, circle of fifths, key labels, language) and MIDI
(ports). The active tab is taken from the `tab` query parameter (for example
`/Settings?tab=practice`), otherwise from the `settingsTab` cookie. All panels
stay mounted and inactive ones are only hidden, so each control keeps its state
and Piano Daemon connection. Label/control pairs use
[`SettingsRow`](../../www/client/src/components/SettingsRow.tsx).
[`SettingsSlider`](../../www/client/src/components/SettingsSlider.tsx) has a
touch-sized black-key thumb with the value in its upper part.

With Negative Feedback enabled (Settings page) and a composition loaded, the
dashboard's record button becomes an alarm bell button which starts the
practice mode.
While it runs, the dashboard shows whether the daemon is synchronized and only
STOP is usable.

## Backend and Piano Daemon connections

The REST base URL is read from `window._env_.VITE_BACKEND_URL`, with
`http://localhost:5000` as the fallback
([`src/config.js`](../../www/client/src/config.js)). Electron generates the
runtime configuration when starting the packaged application. The UI checks
backend availability before presenting its active state.

The frontend obtains the Piano Daemon WebSocket URL from `GET /info`. The
[`useDepinusWebSocket`](../../www/client/src/custom-hooks/useDepinusWebsocket.ts)
hook manages connection and reconnection behavior, sends keyboard, transport,
settings, playlist, and RPC commands, and dispatches daemon messages to
callers. The complete message contract is in
[`WEBSOCKET_INTERFACE.md`](../../WEBSOCKET_INTERFACE.md).

Other frontend capabilities include:

* Internationalized labels using `i18next` and resources in `src/locales/`.
* MIDI-to-sheet-music conversion in
  [`src/modules/midi2musicxml`](../../www/client/src/modules/midi2musicxml).
* Audio-to-MIDI conversion using Spotify Basic Pitch.

## Build and tests

Run client commands from `www/client`. `npm run build:es` creates the
production frontend in `www/client/dist`; the root build invokes this as part
of the application bundle. Tests use Vitest and are defined in
[`package.json`](../../www/client/package.json). Existing tests are under
`src/__tests__` and relevant module directories.
