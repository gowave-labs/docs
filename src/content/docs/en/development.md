---
title: Building from source
description: Building Gowave, its Docker image, and Gowave Node yourself.
sidebar:
  order: 1
---

The panel and node live in two separate repositories:

- [gowave-labs/gowave](https://github.com/gowave-labs/gowave) - the panel (`backend/` in Go, `frontend/` on Svelte, TypeScript, and Vite).
- [gowave-labs/node](https://github.com/gowave-labs/node) - the Go node agent (module `github.com/gowave-labs/node`).

## Gowave panel

Use the Bun version from `frontend/package.json` (`packageManager`), the Go version from `backend/go.mod`, and [just](https://just.systems) for build recipes.

```bash
git clone https://github.com/gowave-labs/gowave.git
cd gowave

# Dependencies and web interface (with precompressed editor assets)
just install
just build-frontend-release

# Backend
cd backend
CGO_ENABLED=0 GOOS=linux GOARCH=amd64 go build -ldflags="-s -w" -o gowave-linux-amd64 ./cmd/server
CGO_ENABLED=0 GOOS=linux GOARCH=arm64 go build -ldflags="-s -w" -o gowave-linux-arm64 ./cmd/server
```

For a local build targeting the current platform, run `just build` from the repository root (outputs `bin/gowave` and `frontend/dist`).

The web interface is not embedded in the binary, so the panel looks for `frontend/dist` next to its working directory. Without `-ldflags`, the binary reports the version written in the source and the `stable` channel. Releases inject the version, channel, and commit explicitly:

```bash
cd backend
go build -trimpath -ldflags="-s -w \
  -X gowave/internal/system.AppVersion=v1.2.3 \
  -X gowave/internal/system.Channel=stable \
  -X gowave/internal/system.CommitSha=$(git rev-parse HEAD)" \
  -o gowave-linux-amd64 ./cmd/server
```

### Panel Docker image

Build the image from local sources instead of pulling from `ghcr.io`:

```bash
docker compose -f docker-compose.yml -f docker-compose.build.yml up -d --build
```

The image builds in three stages: the web interface on `oven/bun` (once, since it does not depend on the architecture), the backend on `golang` with cross-compilation instead of QEMU, and the final image on `alpine`. The `VERSION`, `CHANNEL` (`stable` or `dev`), and `COMMIT_SHA` build arguments set the version.

## Gowave Node

Build the node with the standard Go toolchain version from `go.mod`. At runtime, it does not need Node.js, Python, CGO, or LMDB.

```bash
git clone https://github.com/gowave-labs/node.git
cd node

CGO_ENABLED=0 GOOS=linux GOARCH=amd64 go build -trimpath -ldflags="-s -w" -o gowave-node-linux-amd64 ./cmd/gowave-node
CGO_ENABLED=0 GOOS=linux GOARCH=arm64 go build -trimpath -ldflags="-s -w" -o gowave-node-linux-arm64 ./cmd/gowave-node
```

Releases pass the version via `-X main.AppVersion=...` without a leading `v`; otherwise `gowave-node version` prints the default value from source:

```bash
CGO_ENABLED=0 GOOS=linux GOARCH=amd64 go build -trimpath \
  -ldflags="-s -w -X main.AppVersion=1.1.7" \
  -o gowave-node-linux-amd64 ./cmd/gowave-node
```

Besides `amd64` and `arm64`, releases build Linux binaries for `386`, `armv7`, `armv6`, `armv5` (via `GOARM`), `riscv64`, `mips`, `mipsle` (`GOMIPS=softfloat`), `mips64`, and `mips64le`.

If you need a fresh ASN prefix index (`asn-prefixes.zip`) for plugins, build it separately (this script requires Node.js with npm, Python 3, `curl`, and `zstd`):

```bash
bash scripts/build-asn.sh dist/asn-prefixes.zip
```

## Publishing builds

Both repositories share a similar release layout in GitHub Actions.

- A push to `main` runs `dev.yml` (Markdown-only pushes skip it; the node repo also ignores `LICENSE`). After CI passes, the rolling `dev` pre-release is rebuilt; the panel also updates the `:dev` and `:dev-<sha>` Docker images.
- A tag like `v1.2.3` runs `release.yml`. The panel runs CI first, then publishes binaries, the frontend archive, `SHA256SUMS`, and the `:1.2.3` and `:latest` images (a hyphenated tag like `v1.2.3-beta.1` becomes a pre-release and does not move `latest`). The node publishes binaries for all Linux architectures, `asn-prefixes.zip`, `install.sh`, and checksum manifests (`checksums.txt` and `sha256sums.txt`).

## Checks and tests

Run checks locally before opening a pull request. Add automated tests for major new functionality and behavioral changes in the same PR - this policy applies to both the panel and the node.

### Panel

From the root of `gowave-labs/gowave`:

```bash
just check
just test
```

Or for the backend only:

```bash
cd backend
go vet ./...
go test -race -count=1 ./...
```

Panel tests use in-memory SQLite by default. For PostgreSQL:

```bash
GOWAVE_TEST_POSTGRES='postgres://gowave:gowave@localhost:5432/gowave_test?sslmode=disable' go test -count=1 ./...
```

### Node

From the root of `gowave-labs/node`:

```bash
go vet ./...
go test -race ./...
shellcheck install.sh scripts/*.sh
python3 tests/test_scripts.py
```

Real-core Xray integration tests are opt-in and skipped unless `GOWAVE_NODE_TEST_CORE` is set:

```bash
python3 scripts/fetch-test-core.py v26.7.28 /tmp/gowave-node-core
GOWAVE_NODE_TEST_CORE=/tmp/gowave-node-core/rw-core go test -race ./internal/xray -run RealCore -v
```
