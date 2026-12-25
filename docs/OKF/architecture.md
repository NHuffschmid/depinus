---
type: System Architecture
title: Depinus Architecture and Runtime
description: Describes component boundaries, startup flow, configuration, ports, and cross-component interfaces.
tags:
  - depinus
  - architecture
  - runtime
generated:
  by: copilot-sdk/gpt-6-luna
  at: "2026-12-23T21:22:27Z"
status: stable
sources:
  - id: electron-main
    resource: ../../main.js
    title: Electron main process
  - id: configuration
    resource: ../../depinus.conf
    title: Default application configuration
  - id: root-package
    resource: ../../package.json
    title: Root build and package scripts
---

# Architecture and Runtime

## Component boundaries

Depinus is split into a browser-based React frontend, a Node.js REST backend,
and a Python MIDI service called the Piano Daemon. The Electron main process
starts and coordinates these services. The frontend communicates with the
backend for archive and playlist operations, and connects directly to the
Piano Daemon for low-latency state and MIDI events.

| Component | Main responsibility | Implementation |
| --- | --- | --- |
| React frontend | User interface and remote control | [`www/client`](../../www/client) |
| Node.js backend | REST API and archive persistence | [`www/server`](../../www/server) |
| Piano Daemon | MIDI input/output, playback, and recording | [`python/depinus`](../../python/depinus) |
| Electron main process | Process orchestration and desktop window | [`main.js`](../../main.js) |
| SQLite database | Compositions, composers, and playlists | `depinus.db` in `DEPINUS_HOME` |

```text
React frontend ──REST/HTTP──> Node.js backend ──> SQLite
      │                            ▲
      └────WebSocket────> Python Piano Daemon ──┘
                            │
                         MIDI devices
```

The frontend is served by an HTTP server started by Electron. The Python
Daemon also calls the backend REST API when it saves a completed recording.

## Startup sequence

The Electron main process performs the following initialization:

1. Resolves the application paths and reads `depinus.conf`.
2. Starts the platform-specific Piano Daemon executable when it is present.
3. Waits for the Piano Daemon WebSocket to accept connections.
4. Loads the bundled backend and waits for its REST API to respond.
5. Writes the frontend's runtime `config.js` with the backend URL.
6. Starts the frontend HTTP server.
7. In graphical mode, opens the Electron window; in headless mode, leaves the
   services running without a window.

The startup implementation is in [`main.js`](../../main.js). The frontend
server also makes the same built UI available to browsers on the local network,
subject to the host's network and firewall configuration.

## Configuration and ports

The shared configuration file is [`depinus.conf`](../../depinus.conf). Its
default network ports are:

| Service | Default port | Purpose |
| --- | ---: | --- |
| Piano Daemon WebSocket | 1770 | Real-time control and MIDI events |
| Backend REST API | 5000 | Archive, playlist, and system API |
| Frontend HTTP server | 8080 | UI and local-network remote control |
| USB reset daemon | 1732 | Optional Linux MIDI device reset |

Tempo, dynamics, transposition, and selected MIDI ports are also persisted in
the configuration by the Python Daemon. The backend database path is based on
`DEPINUS_HOME`; Electron sets this environment variable differently in packaged
and development runs.

## Cross-component contracts

* REST routes and schemas are defined in
  [`www/server/api/swagger/swagger.yaml`](../../www/server/api/swagger/swagger.yaml).
* The Piano Daemon WebSocket messages and RPC methods are documented in
  [`WEBSOCKET_INTERFACE.md`](../../WEBSOCKET_INTERFACE.md).
* The frontend obtains its backend base URL from `window._env_`, which Electron
  writes into `www/client/dist/config.js` at runtime.

See the component documents for implementation details:
[frontend](frontend.md), [backend](backend.md),
[Python Piano Daemon](python-daemon.md), and
[Electron/deployment](electron-deployment.md).
