# Keycloak LTS Container Images

Maintained and provided by Mr. Keycloak - [@dasniko](https://github.com/dasniko) - [Niko Köbler](https://www.n-k.de)

The official Keycloak project only publishes container images for the latest releases.
Bugfix releases of older, still maintained release lines (backports) are tagged in [keycloak/keycloak](https://github.com/keycloak/keycloak), but no image is published for them.

This repository builds images from these tags, using the upstream `Dockerfile` of the respective tag, and publishes them to `ghcr.io/dasniko/keycloak` for `linux/amd64` and `linux/arm64`:

| Tag | Points to |
|---|---|
| `X.Y.Z` | exactly this Keycloak version, e.g. `26.4.18` |
| `X.Y` | the latest patch version of this release line, e.g. `26.4` |
| `latest` | the latest Keycloak version overall |

```shell
docker run -p 8080:8080 ghcr.io/dasniko/keycloak:26.4 start-dev
```

These images are not official Keycloak images.
