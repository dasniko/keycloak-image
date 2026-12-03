# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

Container images for Keycloak LTS releases, maintained by Niko Köbler ([@dasniko](https://github.com/dasniko)). Licensed under Apache 2.0.

Status: the repository has only its initial commit. There is no Dockerfile/Containerfile, build tooling, CI workflow or test setup yet. Update this file (build commands, image layout, CI/release flow) as those are added.

## Conventions

- Formatting follows `.editorconfig`: **tabs** (width 2), LF line endings, final newline, max line length 140 (no limit for `*.md`).
- `.env` is git-ignored; use it for local secrets/config.
