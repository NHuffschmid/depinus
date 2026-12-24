---
name: depinus-project-context
description: Consult Depinus OKF documentation before implementing or changing a feature, use it to find the relevant source areas, and keep the documentation aligned with behavior changes.
---

# Depinus Project Context

Use this skill when implementing or modifying Depinus features.

## Required workflow

1. Read [`docs/OKF.md`](../../../docs/OKF.md) to understand the component map.
2. Read only the linked OKF pages relevant to the requested feature:
   - Frontend: `docs/OKF/frontend.md`
   - REST API and persistence: `docs/OKF/backend.md`
   - MIDI, playback, recording, and WebSocket RPC: `docs/OKF/python-daemon.md`
   - Process startup and packaging: `docs/OKF/electron-deployment.md`
   - Local setup, test runners, and debugging: `docs/OKF/testing-debugging.md`
   - Cross-component boundaries and startup flow:
     `docs/OKF/architecture.md`
3. Use the docs to identify likely files and contracts before searching the
   repository. Prefer targeted inspection of the relevant implementation and
   tests over broad, repeated scans of unrelated code.
4. Treat the source code, tests, and API/interface specifications as
   authoritative. If they disagree with the OKF pages, follow the verified
   implementation and correct the documentation when appropriate.
5. Before finishing, update the relevant OKF page when the change alters
   behavior, architecture, API contracts, configuration, or deployment.
6. Run the smallest relevant tests or checks and report any unverified
   assumptions.
