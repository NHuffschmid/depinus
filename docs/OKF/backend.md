---
type: Software Component
title: Depinus Backend
description: Describes the REST API, archive persistence, and communication with the Piano Daemon.
tags:
  - depinus
  - backend
  - rest-api
generated:
  by: copilot-sdk/gpt-6-luna
  at: "2026-12-23T21:22:27Z"
status: stable
sources:
  - id: backend-entry
    resource: ../../www/server/app.js
    title: Backend application entry point
  - id: api-contract
    resource: ../../www/server/api/swagger/swagger.yaml
    title: REST API specification
  - id: database-helper
    resource: ../../www/server/api/controllers/helpers/db.js
    title: SQLite access helpers
---

# Backend

## Structure

The backend is in [`www/server`](../../www/server). It uses Node.js,
Express 5, and `swagger-express-mw`. The entry point
[`app.js`](../../www/server/app.js) loads the OpenAPI 2.0 definition,
registers the controllers, and serves Swagger UI at `/api-docs/`.

The API contract is
[`api/swagger/swagger.yaml`](../../www/server/api/swagger/swagger.yaml).
Controllers in `api/controllers/` are broadly grouped around:

* Archive management: composers, images, and compositions.
* MIDI and archive import/export.
* Playlist management.
* Playback requests forwarded to the Piano Daemon.
* System information and shutdown.

Key routes include:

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

Refer to the Swagger definition for exact methods, parameters, and response
models.

## Persistence and daemon communication

The archive is stored in SQLite in `depinus.db` under `DEPINUS_HOME`. The
database helpers in
[`api/controllers/helpers/db.js`](../../www/server/api/controllers/helpers/db.js)
open the database for individual queries, enable foreign-key checks, and close
the connection afterward.

The backend does not communicate directly with MIDI hardware. It uses a
WebSocket RPC client,
[`api/controllers/helpers/rpcClient.js`](../../www/server/api/controllers/helpers/rpcClient.js),
to ask the Piano Daemon to play compositions or calculate MIDI duration.
Recordings are uploaded to the backend by the Python Daemon.

## Build and tests

Run backend commands from `www/server`. `npm run build:es` bundles the backend
to `www/server/dist`. The package's test script is defined in
[`package.json`](../../www/server/package.json).
