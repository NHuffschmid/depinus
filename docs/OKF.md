---
type: Index
title: Depinus Technical Knowledge Index
description: Navigation to the Depinus architecture and component knowledge documents.
tags:
  - depinus
  - documentation
  - index
generated:
  by: copilot-sdk/gpt-6-luna
  at: "2026-12-24T11:05:07Z"
status: draft
sources:
  - id: okf-v0.2-spec
    resource: https://github.com/GoogleCloudPlatform/open-knowledge-format/blob/main/SPEC.md
    title: Open Knowledge Format specification version 0.2
---

# Depinus — Technical Knowledge Index

This index maps the Depinus architecture and implementation notes. Use it to
find the smallest relevant documentation set before investigating or changing
a feature.

## System overview

Depinus plays and records piano music through MIDI devices. The React frontend
uses the REST API for archive and playlist operations and connects directly to
the Python Piano Daemon over WebSocket for real-time playback and MIDI events.
The Node.js backend stores archive data in SQLite. Electron starts and
coordinates the application services and serves the frontend.

```text
React frontend ──REST/HTTP──> Node.js backend ──> SQLite
      │                            ▲
      └────WebSocket────> Python Piano Daemon ──┘
                            │
                         MIDI devices

Electron starts the daemon, backend, and frontend HTTP server.
```

## Documentation map

| Document | Read when working on |
| --- | --- |
| [Architecture and runtime](OKF/architecture.md) | Component boundaries, process startup, ports, configuration, and data flow |
| [Frontend](OKF/frontend.md) | React pages, UI state, REST/WebSocket clients, and client builds/tests |
| [Backend](OKF/backend.md) | Express routes, controllers, database access, and backend-to-daemon calls |
| [Python Piano Daemon](OKF/python-daemon.md) | MIDI input/output, playback, recording, WebSocket commands, and RPC |
| [Electron and deployment](OKF/electron-deployment.md) | Desktop/headless startup, packaging, release builds, and runtime files |
| [Release management](OKF/release-management.md) | Release branches, version and tag conventions, package publishing, and recent release history |
| [Testing and debugging](OKF/testing-debugging.md) | Local setup, test commands, VS Code launch configurations, and diagnostics |
| [TypeScript migration plan](typescript-migration-plan.md) | Planned replacement of the Python daemon and the Web Edition (not current behavior) |

The detailed WebSocket contract is maintained separately in
[`WEBSOCKET_INTERFACE.md`](../WEBSOCKET_INTERFACE.md). Build prerequisites and
manual packaging instructions are in [`HowToBuild.md`](../HowToBuild.md).

## Using and maintaining this knowledge base

The concept documents use the
[OKF v0.2 specification](https://github.com/GoogleCloudPlatform/open-knowledge-format/blob/main/SPEC.md).
Each has the required `type` field, descriptive `title` and `description`,
and applicable tags, provenance, and lifecycle metadata. The Copilot skill
uses its own skill-specific frontmatter because it is agent configuration,
not an OKF concept document.

For a feature change, first read this index and then the documents relevant to
the affected components. Use those documents to narrow code exploration; verify
the actual behavior in the implementation and tests before editing. Source code
and executable API specifications remain authoritative if they disagree with
the documentation.

When a change affects behavior, API contracts, component boundaries,
configuration, or deployment, update the corresponding document and this index
if its navigation or architecture summary changes. Keep these pages focused on
stable concepts and links to the implementation rather than duplicating large
amounts of source code.

The repository skill in
[`../.github/skills/depinus-project-context/SKILL.md`](../.github/skills/depinus-project-context/SKILL.md)
describes this workflow for coding agents. Repository-wide Copilot instructions
also require consulting this index before feature implementation.
