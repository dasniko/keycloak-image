# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

Container images for Keycloak releases, maintained by Niko Köbler ([@dasniko](https://github.com/dasniko)). Licensed under Apache 2.0.
Upstream only publishes images (quay.io) for the newest releases; backport tags on the `release/X.Y` branches of `keycloak/keycloak` get no image and **no GitHub release / dist tarball**. This repo fills that gap and publishes to `ghcr.io/dasniko/keycloak` (docker.io mirroring is planned, not in scope yet).

The Keycloak source is available locally at `~/dev/keycloak` (may be behind upstream; `git fetch --tags` before relying on tags).

## How it works

Everything lives in `.github/workflows/keycloak-image.yml` (no Dockerfile in this repo):

- **discover** job: `git ls-remote` against upstream lists the non-archived `release/X.Y` branches ("maintained") and all `X.Y.Z` tags; `skopeo list-tags` lists what already exists in GHCR. A maintained line without any image in GHCR is built completely; a line that already has images only gets patches *newer* than its newest image (older gaps are deliberately not backfilled). So the **registry is the state** (no tracker issue, unlike the older tag-watcher approach in `keycloak-extensions-demo`). Branches moving to `archive/release/*` automatically stop being considered.
- Floating tags are computed from *all upstream tags*, not from what was built: `X.Y` goes on the highest patch of a line, `latest` on the highest version overall. This keeps parallel matrix builds consistent.
- **build** job (matrix, max 4 parallel): checks out upstream at the tag, uses the JDK version from that tag's `.github/actions/java-setup/action.yml` (fallback 21), builds the distribution with `./mvnw package -DskipTests -pl quarkus/dist -am`, then builds the image with the **tag's own** `quarkus/container/Dockerfile`, passing the local tarball via `KEYCLOAK_DIST` (the upstream-documented local build path). A single-arch amd64 smoke test (`--version`) runs before the multi-arch (amd64 + arm64 via QEMU) push.
- Upstream labels (maintainer, vendor, `org.opencontainers.image.source`) are overridden: the image must not look like an official Keycloak build, and `image.source` must point at this repo so GHCR links the package to it.

Manual runs (`workflow_dispatch`): `versions` = space-separated list to force (re)build (bypasses the existence and maintained-branch check), `dry-run` = only print the plan in the job summary.

## Conventions

- Formatting follows `.editorconfig`: **tabs** (width 2), LF line endings, final newline, max line length 140 (no limit for `*.md`). YAML cannot use tabs, so workflows use 2 spaces.
- Third-party actions are pinned to their major version tag (e.g. `@v7`), not to a full version or commit SHA.
- `.env` is git-ignored; use it for local secrets/config.
