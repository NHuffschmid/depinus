---
type: Development Guide
title: Local Testing and Debugging
description: Explains local setup, component test commands, VS Code launch configurations, and debugging diagnostics.
tags:
  - depinus
  - development
  - testing
  - debugging
generated:
  by: copilot-sdk/gpt-6-luna
  at: "2026-12-24T11:05:07Z"
status: draft
sources:
  - id: vscode-launch-config
    resource: ../../.vscode/launch.json
    title: VS Code launch and debug configurations
  - id: client-package
    resource: ../../www/client/package.json
    title: Frontend scripts
  - id: server-package
    resource: ../../www/server/package.json
    title: Backend scripts
  - id: root-package
    resource: ../../package.json
    title: Root scripts
  - id: build-guide
    resource: ../../HowToBuild.md
    title: Build prerequisites
---

# Local Testing and Debugging

## Prerequisites and setup

Open the repository root as the VS Code workspace. The build guide lists
Python 3.11 or newer and Node.js 22.18.0 or newer. Initialize the repository's
submodules and install dependencies for the root tools, backend, and frontend:

```powershell
git submodule update --init --recursive
npm install
npm --prefix .\www\server install
npm --prefix .\www\client install
```

Create and activate the Python virtual environment from the repository root.
The project build guide identifies `websockets` 11.0.3 as the compatible
version:

```powershell
py -3.11 -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install python-rtmidi mido "websockets==11.0.3" requests pyinstaller
```

Install any additional platform dependencies listed in
[`HowToBuild.md`](../../HowToBuild.md), especially on Linux.

The backend reads `depinus.conf` from
`$env:DEPINUS_HOME\depinus.conf`. Set `DEPINUS_HOME` to the repository root
before starting VS Code so its launch configurations inherit it. Setting the
variable only in an already-open integrated terminal does not change the
environment inherited by VS Code's debugger processes.

The backend uses `depinus.db` under `DEPINUS_HOME`. Back up the database or use
a disposable copy when exercising tests or manual flows that create, update,
or delete archive data.

## Start the local development stack

The repository defines a **Windows DEV environment** compound in
[`launch.json`](../../.vscode/launch.json). Select it in VS Code's Run and
Debug panel and press F5. It starts:

1. The Python Piano Daemon under `debugpy`.
2. The Node.js backend.
3. The Vite frontend.
4. Chrome at `http://localhost:5173`, with source maps enabled.

Select the project's `venv` Python interpreter in VS Code first. The frontend
connects to the backend at `http://localhost:5000` by default. The backend
Swagger UI is available at `http://localhost:5000/api-docs/`.

The default development ports are configured in
[`depinus.conf`](../../depinus.conf): Piano Daemon WebSocket 1770, backend
REST API 5000, and the production frontend server 8080. Vite uses port 5173
for the development server. Ensure these ports are available.

The Piano Daemon can discover MIDI ports without a device, but testing actual
playback or recording requires a working MIDI input/output device. Check the
MIDI-port status in the UI and the Piano Daemon terminal output.

## Run tests

Run frontend tests from `www/client`:

```powershell
npm test -- --run
npm run test:midi -- --run
```

The first command runs the main Vitest suite; the second targets the
`midi2musicxml` module. The main Vitest configuration excludes that module and
some embedded component packages from its default test run.

Run backend API tests from `www/server`:

```powershell
npm test
```

This invokes the Swagger test runner. The controller tests are under
`www/server/test/api/controllers/`. VS Code also provides a **Backend Test
launcher** configuration for running this command under the Node debugger.

The root `npm test` command is only a placeholder and exits with an error; use
the component-specific commands above. The repository currently does not
define a Python test command or Python test files. Test Python changes with
focused manual flows and the relevant service integrations.

## Debug by component

The existing VS Code launch configurations support:

| Configuration | What it debugs |
| --- | --- |
| `Frontend launcher` | Vite development server |
| `Launch Chrome against Vite dev server` | Frontend code in Chrome with source maps |
| `Backend launcher` | Standalone Node.js backend |
| `Backend Test launcher` | Backend API tests |
| `PianoDaemon launcher` | Python daemon using `debugpy` |
| `Windows DEV environment` | The frontend, backend, Piano Daemon, and Chrome together |

Use the integrated terminal output to see startup errors and service logs.
Frontend runtime errors and failed HTTP/WebSocket requests are visible in
Chrome DevTools. The backend and Python components also write rotating log
files under the user's Depinus application-data directory; on Windows this is
under `%APPDATA%\Depinus\logs`.

The current launch configuration does not define a dedicated Electron
main-process debugger. For a full Electron runtime smoke test, build from the
repository root with the Python virtual environment active, then run
`npm start` or `npm run startheadless`:

```powershell
npm run build
npm start
# Or run without opening a desktop window:
npm run startheadless
```

These commands use the built files and PyInstaller daemon; they are separate
from the Vite/Chrome development compound.

## Troubleshooting checklist

* Confirm `DEPINUS_HOME` points to the directory containing the intended
  `depinus.conf` and `depinus.db`.
* Check the VS Code Debug Console and integrated terminals for the component
  that failed to start.
* Open `/api-docs/` to verify that the backend is responding. Check `/info`
  for version and Piano Daemon WebSocket information.
* If the UI remains inactive, inspect the `webSocketUrl` returned by `/info`;
  it should resolve to the configured Piano Daemon host and port. The URL is
  assembled in
  [`helpers/utils.js`](../../www/server/api/controllers/helpers/utils.js).
* Confirm the configured ports are free and match `depinus.conf`.
* For MIDI issues, verify that the OS exposes the intended input and output
  ports; hardware playback and recording cannot be fully tested without MIDI
  devices.
* Stop the `Windows DEV environment` compound from VS Code to stop its
  launched debug sessions.
