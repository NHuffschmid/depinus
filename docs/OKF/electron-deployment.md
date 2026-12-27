---
type: Deployment Guide
title: Depinus Electron and Deployment
description: Describes Electron startup, packaging targets, release workflow, runtime files, and logs.
tags:
  - depinus
  - electron
  - deployment
generated:
  by: copilot-sdk/gpt-6-luna
  at: "2026-12-23T21:22:27Z"
status: stable
sources:
  - id: electron-main
    resource: ../../main.js
    title: Electron main process
  - id: package-scripts
    resource: ../../package.json
    title: Build and packaging scripts
  - id: release-builder
    resource: ../../scripts/build_release_package.js
    title: Complete local release workflow
  - id: build-guide
    resource: ../../HowToBuild.md
    title: Build prerequisites and instructions
---

# Electron and Deployment

## Electron main process

The Electron entry point is [`main.js`](../../main.js). It loads application
configuration, starts and coordinates the Python Daemon and backend, and
serves the built frontend from an HTTP server.

The startup sequence is:

1. Resolve application/resource paths and read `depinus.conf`.
2. Start the platform-specific Piano Daemon executable if it is available.
3. Wait for the Piano Daemon WebSocket to become available.
4. Load the bundled backend and wait for its REST API.
5. Write `www/client/dist/config.js` with the backend address.
6. Start the frontend HTTP server.
7. Open an Electron `BrowserWindow` in graphical mode. With `--headless`, the
   services start without the splash screen and main window.

The frontend listens on port 8080 by default and can also be opened from
another device on the local network, subject to host network settings. The
command-line options include `--headless`, `--help`, and `-p`/`--port`.

## Build and packaging

The root [`package.json`](../../package.json) defines the build commands:

1. `npm run build-piano_daemon` creates the Python executable with PyInstaller.
2. `npm run build:es` bundles the Electron main process, backend, and frontend.
3. [`copy-esbuild-assets.js`](../../copy-esbuild-assets.js) copies the built
   applications, configuration, database, startup jingle, and splash screen to
   `dist/`, then installs production dependencies there.
4. `npm run package-win32-x64`, `npm run package-linux-x64`, or
   `npm run package-linux-arm64` packages `dist/` with `electron-packager` and
   includes platform-specific resources.
5. `scripts/postpackage.js` adjusts file permissions and package metadata.
   `npm run release` creates a ZIP from the package directory.

The full local workflow is
[`scripts/build_release_package.js`](../../scripts/build_release_package.js):
it cleans, builds, packages for the current platform, and creates the ZIP.
`npm run release` performs only the ZIP step. The VS Code task
[`Build Depinus release package`](../../.vscode/tasks.json) uses
`scripts/build_agent.js` and can build locally or delegate to a configured
remote build agent. See [`HowToBuild.md`](../../HowToBuild.md) for prerequisites
and manual instructions. Branch promotion, version tags, and GitHub Release
publishing are documented in [`release-management.md`](./release-management.md).

Configured package targets are Windows x64, Linux x64, and Linux arm64.
Although `HowToBuild.md` lists macOS among general build environments,
`main.js` currently supports starting the Piano Daemon only on Windows and
Linux.

## Runtime files and logs

`depinus.conf` and `depinus.db` are shipped as package resources. Both are
located in the installed application area, so update procedures should account
for preserving user configuration and archive data.

Python logs are written to platform-specific locations under the user profile:
`%APPDATA%\Depinus\logs` on Windows and `~/.config/Depinus/logs` on Linux.
