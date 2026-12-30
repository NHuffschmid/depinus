---
type: Release Guide
title: Depinus Release Management
description: Defines the repeatable branch, version, build, tag, and publication process for Depinus releases.
tags:
  - depinus
  - release
  - deployment
generated:
  by: copilot-sdk/gpt-6-luna
status: draft
sources:
  - id: package-scripts
    resource: ../../package.json
    title: Build and packaging scripts
  - id: release-builder
    resource: ../../scripts/build_release_package.js
    title: Local release package build
  - id: build-agent
    resource: ../../scripts/build_agent.js
    title: Local and remote release package task
  - id: release-zip
    resource: ../../scripts/release.js
    title: Versioned ZIP creation
  - id: version-config
    resource: ../../depinus.conf
    title: Product version and edition
  - id: changelog
    resource: ../../CHANGELOG.md
    title: Product release notes
  - id: build-guide
    resource: ../../HowToBuild.md
    title: Build prerequisites
---

# Depinus Release Management

## Scope and sources of truth

Use this procedure for each Depinus release. It defines how work is promoted,
versioned, packaged, tagged, and published. The checked-in build scripts,
[`package.json`](../../package.json), [`depinus.conf`](../../depinus.conf),
and [`CHANGELOG.md`](../../CHANGELOG.md) are authoritative for current
commands, supported targets, product version, and release notes. If those
sources change, update this guide in the same change.

The build mechanics are described in
[`electron-deployment.md`](./electron-deployment.md); local prerequisites and
tests are in [`testing-debugging.md`](./testing-debugging.md) and
[`HowToBuild.md`](../../HowToBuild.md).

## Branching and release preparation

The project release flow promotes tested work from `develop` to `main`.
Feature and fix changes are merged into `develop` through pull requests. Do
not publish a release from a feature branch or from unmerged work.

For each release:

1. Agree on the release version and edition name.
2. On `develop`, update the pending release entry in `CHANGELOG.md` with the
   user-facing changes. Set `[Default] version` and `edition` in
   `depinus.conf` to the same release identity.
3. Confirm the working tree is clean and all intended release changes are
   committed.
4. Run the relevant component tests and exercise the release candidate using
   the procedures in [`testing-debugging.md`](./testing-debugging.md).
5. Open a pull request from `develop` to `main`. Review the complete diff,
   confirm that the changelog and configuration agree, and merge only after
   release validation passes.

The repository's package task checks out a branch and pulls its latest
contents on remote build machines. Therefore, keep `main` unchanged until
packages for every intended target have been built from the release commit.
If the branch has advanced, stop and reconcile the source commit before
continuing; do not mix packages built from different commits.

## Build and verify release packages

Read the current package scripts in `package.json` to determine the supported
platform/architecture targets. They may change over time; do not assume a
fixed target list.

Use the VS Code task **Build Depinus release package** for each target. It
builds locally when the target matches the current machine, or uses the
configured `DEPINUS_BUILD_AGENTS` SSH target for a remote build. The task
cleans and builds the application, packages the selected target, and creates
a versioned ZIP under `package/` on the machine where that build runs. Collect
remote ZIPs from their build machines before publication. See
[`HowToBuild.md`](../../HowToBuild.md) for machine prerequisites and build-agent
configuration.

For every target:

1. Confirm the task reports success and that its output corresponds to the
   release commit recorded above.
2. Check that the archive name contains the release version from
   `depinus.conf` and identifies the intended platform/architecture.
3. Inspect the archive contents and perform an appropriate smoke test on the
   target platform. Do not publish a missing, corrupt, or untested package.

`npm run release` only creates a ZIP from an existing package directory; it
does not create a GitHub Release or upload assets.

## Tag and GitHub Release

Create one lightweight tag for the release commit on `main`, following the
repository's `v<major>.<minor>.<patch>` convention. Replace the placeholder
with the version agreed for this release:

```sh
git fetch origin
git tag "v<major>.<minor>.<patch>" "<release-commit-sha>"
git push origin "v<major>.<minor>.<patch>"
```

Replace both placeholders with the agreed version and recorded commit SHA.
Before tagging, confirm that the SHA belongs to the merged `main` history and
that the tag does not already exist locally or on the remote. Check with
`git tag --list "<release-tag>"` locally and
`git ls-remote --tags origin "refs/tags/<release-tag>"` on the remote. Do not
move or reuse a published tag. If a release must be corrected after
publication, follow the repository's established owner-approved recovery
procedure rather than silently replacing the tag.

On GitHub, create a Release from the pushed tag:

1. Use the agreed product version and edition in the release title.
2. Prepare release notes from the corresponding `CHANGELOG.md` entry.
3. Upload every verified platform ZIP produced from the same release commit.
4. Publish the release, then verify that each asset is present and downloadable.

In the documented workflow, packages are created locally or through the
VS Code/SSH task; package creation and GitHub asset upload are separate steps.
If repository automation is introduced or changed, verify its behavior and
update this procedure rather than assuming it publishes the packages.

## Complete the release cycle

After publication, confirm that the published tag points to the recorded
release commit, all intended assets are attached, and the release notes match
the changelog. Resume development on `develop`; set its pending version and
edition markers according to the project's development-version convention,
without changing the published `main` release. Keep the changelog's
next-release section clearly separate from the published entry.

If the branch strategy, package targets, build task, version source, or GitHub
publishing mechanism changes, update this procedure and the linked
deployment/build documentation together.
