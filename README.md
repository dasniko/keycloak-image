# Community Container Images for Keycloak

Maintained and provided by _Mr. Keycloak_ - [Niko Köbler](https://www.n-k.de) - [@dasniko](https://github.com/dasniko)

The official Keycloak project only publishes container images for the latest releases.
Bugfix releases of older, still maintained release lines (backports) are tagged in [keycloak/keycloak](https://github.com/keycloak/keycloak), but no image and binaries are published for them.

This repository builds images from these tags, using the upstream `Dockerfile` of the respective tag, and publishes them to `ghcr.io/dasniko/keycloak` for `linux/amd64` and `linux/arm64`:

| Tag | Points to |
|---|---|
| `X.Y.Z-N` | exactly this build of this Keycloak version, e.g. `26.4.18-0`; never changes |
| `X.Y.Z` | the latest build of this Keycloak version, e.g. `26.4.18` |
| `X.Y` | the latest build of the latest patch version of this release line, e.g. `26.4` |
| `latest` | the latest build of the latest Keycloak version overall |

When the base images (Red Hat UBI 9) get updated, e.g. with security fixes, the latest patch version of each release line is rebuilt automatically with an incremented build number `N`.
Use `X.Y.Z-N` (or the image digest) if you need an image that never changes.

All available builds, the tags currently pointing to them and their digests are listed at **<https://dasniko.github.io/keycloak-image/>**.
As there are no release notes for backport versions, each version links its upstream changes there: the commits since the previous patch version and, if there are any, the upgrade notes from the version's sources.

```shell
docker run -p 8080:8080 ghcr.io/dasniko/keycloak:latest start-dev
```

## Disclaimer

This is a community project, not affiliated with or endorsed by the Keycloak project.
These images are not official Keycloak images; they are provided as is, without warranties or support of any kind. Use at your own risk.

Keycloak™ is a trademark of The Linux Foundation®. Keycloak is a Cloud Native Computing Foundation incubating project.
For the trademarks of The Linux Foundation, see its [Trademark Usage](https://www.linuxfoundation.org/legal/trademark-usage) page.
