# Depinus — Technical Documentation

This document describes the Depinus project, focusing on its frontend, backend,
Python services, and Electron packaging. It reflects the current source code;
implementation details may change over time.

## Overview

Depinus is an application for playing and recording piano music through MIDI
devices. Its user interface runs as a React application in a browser or an
Electron window. A Node.js backend provides the REST API for the archive and
playlists. A separate Python process, the Piano Daemon, handles MIDI input and
output as well as playback and recording.

```text
React frontend
  ├── REST/HTTP ───────────────> Node.js/Express backend ──> SQLite archive
  └── WebSocket ───────────────> Python Piano Daemon ──────> MIDI devices
                                      │
                                      └── REST requests to the backend

The Electron main process starts and coordinates the services and frontend.
```

The default ports are configured in [`depinus.conf`](../depinus.conf):

| Service | Default port | Purpose |
| --- | ---: | --- |
| Piano Daemon WebSocket | 1770 | Real-time control and MIDI events |
| Backend REST API | 5000 | Archive, playlist, and system API |
| Frontend HTTP server | 8080 | User interface and local-network remote control |
| USB reset daemon | 1732 | Optional Linux MIDI device reset |

## Frontend

### Technology and entry points

The frontend is located in [`www/client`](../www/client). It uses React 18,
TypeScript, Vite, and React Router. The entry point
[`src/main.tsx`](../www/client/src/main.tsx) renders [`App`](../www/client/src/App.tsx).
Vite is configured in [`vite.config.ts`](../www/client/vite.config.ts).

The main navigation provides the following areas:

| Route | Page | Purpose |
| --- | --- | --- |
| `/` | Home | Home view and navigation |
| `/Archive` | Archive | Composer and composition archive |
| `/Playlist` | Playlist | Playlists |
| `/Score` | Score | Music notation display |
| `/Settings` | Settings | Settings |
| `/About` | About | Version and system information |

The shared view in `App.tsx` also contains the virtual keyboard, transport and
dashboard controls, progress bar, and circle of fifths. It waits for an active
connection to the Piano Daemon and checks backend availability before showing
the main interface.

### Communication

The backend base URL is read from `window._env_.VITE_BACKEND_URL`; without a
runtime configuration, it defaults to `http://localhost:5000`
([`src/config.js`](../www/client/src/config.js)). At startup, Electron creates
this runtime configuration so the frontend can use the installation's backend
host and port.

* **REST/HTTP** is used for the archive, composers, compositions, playlists, and
  system information.
* **WebSocket** is used for real-time control and status messages. The frontend
  first fetches the WebSocket URL via `GET /info`, then connects to the Piano
  Daemon. The
  [`useDepinusWebSocket`](../www/client/src/custom-hooks/useDepinusWebsocket.ts)
  hook encapsulates connection handling, reconnection, and message dispatch.
* Language and labels are managed with `i18next` and resources in `src/locales/`.
* MIDI-to-sheet-music conversion is implemented in
  [`src/modules/midi2musicxml`](../www/client/src/modules/midi2musicxml).
  Audio-to-MIDI functionality uses Spotify Basic Pitch.

The WebSocket message format is documented separately in
[`WEBSOCKET_INTERFACE.md`](../WEBSOCKET_INTERFACE.md). For local development,
builds, and tests, see [`www/client/package.json`](../www/client/package.json).
The production build is run with `npm run build:es` in the client directory and
outputs to `www/client/dist`.

## Backend

### Structure

The backend is located in [`www/server`](../www/server). It uses Node.js,
Express 5, and `swagger-express-mw`. The entry point
[`app.js`](../www/server/app.js) loads the OpenAPI 2.0 specification, registers
the API controllers, and serves Swagger UI at `/api-docs/`. The API contract is
defined in [`api/swagger/swagger.yaml`](../www/server/api/swagger/swagger.yaml).

The controllers in `api/controllers/` are broadly organized into:

* **Archive:** composers, images, and compositions; MIDI import and export.
* **Playlists:** playlists and their composition order.
* **Playback:** forwarding a composition to the Piano Daemon.
* **Info/Shutdown:** system information and controlled shutdown.

Key API routes include:

| Route | Function |
| --- | --- |
| `GET /archive/composers` | Retrieve archive composers |
| `/archive/composer` and `/archive/composer/{id}` | Create, update, and delete composers |
| `/archive/composition` and `/archive/composition/{id}` | Retrieve, create, update, and delete compositions |
| `/archive/composition/{id}/export` | Export a composition as MIDI |
| `/archive/import`, `/archive/inspect`, `/archive/export` | Inspect, import, and export archive files |
| `/playlist` and `/playlist/{id}` | Retrieve, create, update, and delete playlists |
| `/playlist/{id}/compositions` | Manage playlist contents |
| `GET /info` | Version, edition, system information, and Piano Daemon WebSocket URL |
| `POST /play` | Forward playback to the Piano Daemon |
| `POST /shutdown` | Trigger backend/application shutdown |

The Swagger specification is the authoritative source for exact HTTP methods,
parameters, and response models.

### Persistence and interfaces

The archive is stored in SQLite. The database file is named `depinus.db` and is
located in the application directory (`DEPINUS_HOME`). The database helpers in
[`helpers/db.js`](../www/server/api/controllers/helpers/db.js) open the
database for individual queries, enable foreign-key checks, and close the
connection afterward.

For playback, the backend communicates with the Piano Daemon through its own
WebSocket client. RPC calls such as `PlayComposition` and
`CalculatePlayDuration` are encapsulated in
[`helpers/rpcClient.js`](../www/server/api/controllers/helpers/rpcClient.js).
The backend is not responsible for direct MIDI device communication.

For local development and tests, see
[`www/server/package.json`](../www/server/package.json). `npm run build:es`
creates the bundled backend in `www/server/dist`.

## Python Code and Piano Daemon

The Python code is located in [`python/depinus`](../python/depinus). The entry
point [`piano_daemon.py`](../python/depinus/piano_daemon.py) creates and wires
up the runtime components:

| Module | Responsibility |
| --- | --- |
| `piano_daemon.py` | Control logic, settings, WebSocket RPC, and orchestration |
| `websocket_server.py` | WebSocket server, JSON messages, commands, and RPC |
| `piano_player.py` | MIDI playback, pause, stop, seeking, and playback adjustments |
| `piano_recorder.py` | MIDI input, live display, and recording |
| `midi_interface_observer.py` | Detection of available MIDI inputs and outputs |
| `composition.py` | Data object for title, composer, duration, and MIDI data |
| `config_utils.py` | Reading and persisting `depinus.conf` |
| `midi/calculate_duration.py` | MIDI duration calculation helper |

### Runtime flow

1. The daemon reads settings and ports from `depinus.conf`.
2. It starts the WebSocket server and periodically monitors available MIDI
   ports.
3. MIDI input and output are managed through `mido`. Playback and recording
   run asynchronously.
4. Control commands and RPCs update transport, tempo, dynamics, transposition,
   MIDI ports, or playlist state.
5. MIDI notes, status changes, and recording data are sent to connected
   frontends as WebSocket messages.
6. After a recording, the daemon sends the MIDI file to the backend, which
   stores it in the archive.

Registered RPC methods include `PlayComposition`, `CalculatePlayDuration`, and
`GetCurrentMidiData`. The complete message contract, including examples, is in
[`WEBSOCKET_INTERFACE.md`](../WEBSOCKET_INTERFACE.md).

Tempo, dynamics, and transposition settings are saved by the daemon in
`depinus.conf`. Selected MIDI ports are persisted there as well. On Linux, the
recorder can optionally contact a local USB reset daemon to work around MIDI
device or ALSA issues during startup. This reset is skipped on Windows.

Developing and packaging the Python daemon requires Python 3.11 or newer and
the dependencies listed in [`HowToBuild.md`](../HowToBuild.md). In particular,
that guide specifies `websockets` 11.0.3 as a known compatibility requirement.
The release build uses PyInstaller to package `piano_daemon.py` as an
executable.

## Electron and Deployment

### Electron main process responsibilities

The Electron entry point is [`main.js`](../main.js). At startup, it:

1. determines application and resource paths and loads `depinus.conf`;
2. starts the Piano Daemon as a child process, depending on the platform;
3. waits for the Piano Daemon WebSocket, then starts the bundled backend;
4. writes `www/client/dist/config.js` with the backend address and starts a
   simple HTTP server for the frontend files;
5. opens a BrowserWindow in graphical mode. In headless mode, the splash screen
   and main window are omitted, but the services still start.

The frontend is served on port 8080 by default. Other devices on the local
network can also open it as a remote control. The application supports
`--headless`, `--help`, and `-p`/`--port` to set the frontend port. Configuration
is stored in `depinus.conf`.

### Build and packaging workflow

The root [`package.json`](../package.json) defines the following steps:

1. `npm run build-piano_daemon` builds the Python executable with PyInstaller.
2. `npm run build:es` bundles the Electron main process, backend, and frontend.
3. [`copy-esbuild-assets.js`](../copy-esbuild-assets.js) copies the builds,
   configuration, database, startup jingle, and splash screen into `dist/`,
   then installs production dependencies there.
4. `npm run package-win32-x64`, `npm run package-linux-x64`, or
   `npm run package-linux-arm64` packages `dist/` with `electron-packager` and
   adds platform-specific resources.
5. `scripts/postpackage.js` adjusts file permissions and package metadata.
   `npm run release` creates a ZIP archive from the package directory.

The complete local workflow is run by
[`scripts/build_release_package.js`](../scripts/build_release_package.js): it
cleans, builds, and packages for the current platform, then creates the ZIP.
`npm run release` runs only the ZIP step. The VS Code task
[`Build Depinus release package`](../.vscode/tasks.json) uses
`scripts/build_agent.js` and can delegate the build to a configured build
agent. See [`HowToBuild.md`](../HowToBuild.md) for details.

The configured package targets are Windows x64, Linux x64, and Linux arm64.
Although `HowToBuild.md` mentions general build requirements for macOS,
`main.js` currently supports only Windows and Linux when starting the Piano
Daemon process.

### Runtime data and logs

`depinus.conf` and `depinus.db` are shipped as package resources. Configuration
and the database are therefore part of the installed application directory;
consider data preservation when updating an installation. Python logs are
written to platform-specific locations under the user profile
(`%APPDATA%\Depinus\logs` on Windows and `~/.config/Depinus/logs` on Linux).

## Development and Validation

The main prerequisites and manual build steps are described in
[`HowToBuild.md`](../HowToBuild.md). Client tests use Vitest; test files are
located under `www/client/src/__tests__` and the module directories. The server
package defines a test script. The root test command is not currently
configured as a test suite.

This document describes the inspected entry points and interfaces. Changes to
the API, configuration, WebSocket messages, or packaging workflow should be
checked against the corresponding source files.
