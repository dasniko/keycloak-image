# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

Container images for Keycloak releases, maintained by Niko Köbler ([@dasniko](https://github.com/dasniko)). Licensed under Apache 2.0.
Upstream only publishes images (quay.io) for the newest releases; backport tags on the `release/X.Y` branches of `keycloak/keycloak` get no image and **no GitHub release / dist tarball**. This repo fills that gap and publishes to `ghcr.io/dasniko/keycloak` (docker.io mirroring is planned, not in scope yet).

The Keycloak source is available locally at `~/dev/keycloak` (may be behind upstream; `git fetch --tags` before relying on tags).

## How it works

Everything lives in `.github/workflows/keycloak-image.yml`, its helpers in `.github/scripts/` and the static Pages files in `pages/` (no Dockerfile in this repo):

- **discover** job: `git ls-remote` against upstream lists the non-archived `release/X.Y` branches ("maintained") and all `X.Y.Z` tags; `skopeo list-tags` lists what already exists in GHCR. A maintained line without any image in GHCR is built completely; a line that already has images only gets patches *newer* than its newest image (older gaps are deliberately not backfilled). So the **registry is the state** (no tracker issue, unlike the older tag-watcher approach in `keycloak-extensions-demo`). Branches moving to `archive/release/*` automatically stop being considered.
- **Base image check**: if a line has no new patch, discover compares the current digests of the base images in the newest image's upstream Dockerfile (`.github/scripts/base-images.sh list`) with the label `de.n-k.keycloak.base-images` of that image, and rebuilds it on mismatch (a missing label counts as mismatch). The build pins the Dockerfile's `FROM` lines to those digests (`base-images.sh pin`) so the label matches what was really used. Limitation: package updates in the UBI repos (e.g. OpenJDK) that don't come with a new base image are not detected.
- **Tagging** (same scheme as upstream quay.io): every build gets the immutable `X.Y.Z-N` (N = highest existing build number of that version + 1, starting at 0) plus the moving `X.Y.Z`. Floating tags are computed from *all upstream tags*, not from what was built: `X.Y` goes on the highest patch of a line, `latest` on the highest version overall. This keeps parallel matrix builds consistent, and a manual rebuild of an older patch moves only its own `X.Y.Z`.
- **build** job (matrix, max 4 parallel): checks out upstream at the tag, uses the JDK version from that tag's `.github/actions/java-setup/action.yml` (fallback 21), builds the distribution with `./mvnw package -DskipTests -pl quarkus/dist -am`, then builds the image with the **tag's own** `quarkus/container/Dockerfile`, passing the local tarball via `KEYCLOAK_DIST` (the upstream-documented local build path). A single-arch amd64 smoke test (`--version`) runs before the multi-arch (amd64 + arm64 via QEMU) push.
- Upstream labels (maintainer, vendor, `org.opencontainers.image.source`) are overridden: the image must not look like an official Keycloak build, and `image.source` must point at this repo so GHCR links the package to it.
- **Schedule** is hourly on purpose: GitHub runs scheduled workflows only best-effort. In this repo the schedule never fired at all at first (0 `schedule` runs from 2026-12-03 21:00 UTC to 2026-12-04 17:00 UTC, ~9 slots); disabling and re-enabling the workflow (2026-12-04 ~17:05 UTC) did not help either. The reliable trigger is therefore external: a Forgejo Actions workflow on the maintainer's own Forgejo server calls the `workflow_dispatch` API hourly at minute 41 (first successful run 2026-12-04 18:41 UTC). Its file is deliberately not part of this repo; it uses a fine-grained GitHub PAT (only this repo, "Actions: Read and write") stored as Forgejo secret `GH_DISPATCH_TOKEN_KEYCLOAK_IMAGE`, which expires and must be renewed. The GitHub cron stays in place in case it starts firing; parallel triggers are harmless thanks to the `concurrency` group. Missed runs lose nothing, since the registry is the state; more attempts just mean less latency. Webhooks for tags of a foreign repo don't exist, so polling is the only option.
- **tag-overview** job: `.github/scripts/tag-overview.py` (stdlib-only Python, anonymous registry API, so it can be run locally too) renders a static HTML page of all `X.Y.Z-N` builds with their digests, moving tags, build date and base images, deployed to GitHub Pages (`https://dasniko.github.io/keycloak-image/`). Layout is the HTML5 UP **Miniport** theme (CC BY 3.0: keep the "Design: HTML5 UP" credit): `pages/` holds the static files copied into the site (`assets/css/main.css` = original theme CSS with only its local Font Awesome import removed, `overview.css` = our additions, theme license); Font Awesome 5.15.4 (the theme's version) comes from cdnjs, the theme's JS isn't used. Gotcha: the theme forces `color: #fff !important` on every `button`. Runs after every run that built something (also partially failed ones), or on request via the `tag-overview` input. No JSON output on purpose: tools should query the registry directly.
- The GHCR package is public; it became public automatically on the first push from this (public) repo's workflow, despite GitHub docs saying new packages start private.

Manual runs (`workflow_dispatch`): `versions` = space-separated list to (re)build as next build number (bypasses all automatic selection), `dry-run` = only print the plan in the job summary, `tag-overview` = regenerate the Pages overview even without builds.

## Conventions

- Naming/trademark: the project is called "Community Container Images for Keycloak", never "Keycloak <something>" (Linux Foundation trademark guidelines forbid the mark as part of a product name, referential "for Keycloak" is fine) and without "LTS" (upstream has none). README and the Pages footer carry a non-affiliation disclaimer and the LF trademark notice.

- Formatting follows `.editorconfig`: **tabs** (width 2), LF line endings, final newline, max line length 140 (no limit for `*.md`). YAML cannot use tabs, so workflows use 2 spaces.
- Third-party actions are pinned to their major version tag (e.g. `@v7`), not to a full version or commit SHA.
- `.env` is git-ignored; use it for local secrets/config.
