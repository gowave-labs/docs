---
title: Сборка из исходников
description: Как собрать панель Gowave, Docker-образ и Gowave Node самостоятельно.
sidebar:
  order: 1
---

Исходники панели и ноды лежат в двух репозиториях:

- [gowave-labs/gowave](https://github.com/gowave-labs/gowave) - панель (`backend/` на Go, `frontend/` на Svelte, TypeScript и Vite).
- [gowave-labs/node](https://github.com/gowave-labs/node) - нода на Go (модуль `github.com/gowave-labs/node`).

## Панель Gowave

Для сборки возьмите версию Bun из `frontend/package.json` (`packageManager`), версию Go из `backend/go.mod` и [just](https://just.systems) для команд проекта.

```bash
git clone https://github.com/gowave-labs/gowave.git
cd gowave

# Зависимости и веб-интерфейс
just install
just build-frontend-release

# Бэкенд
cd backend
CGO_ENABLED=0 GOOS=linux GOARCH=amd64 go build -ldflags="-s -w" -o gowave-linux-amd64 ./cmd/server
CGO_ENABLED=0 GOOS=linux GOARCH=arm64 go build -ldflags="-s -w" -o gowave-linux-arm64 ./cmd/server
```

Чтобы собрать панель локально под текущую систему, запустите `just build` из корня репозитория - появятся `bin/gowave` и `frontend/dist`.

Веб-интерфейс в бинарник не встраивается, поэтому панель ищет `frontend/dist` рядом с рабочей папкой. Если собирать без `-ldflags`, бинарник покажет версию из исходников и канал `stable`. Релизные сборки подставляют версию, канал и коммит явно:

```bash
cd backend
go build -trimpath -ldflags="-s -w \
  -X gowave/internal/system.AppVersion=v1.2.3 \
  -X gowave/internal/system.Channel=stable \
  -X gowave/internal/system.CommitSha=$(git rev-parse HEAD)" \
  -o gowave-linux-amd64 ./cmd/server
```

### Docker-образ панели

Чтобы собрать образ из локальных исходников вместо готового из `ghcr.io`, подключите дополнительный compose-файл:

```bash
docker compose -f docker-compose.yml -f docker-compose.build.yml up -d --build
```

Сборка идёт в три этапа. Сначала на `oven/bun` один раз собирается фронтенд, потому что от архитектуры он не зависит. Потом на `golang` кросс-компилируется бэкенд без QEMU, а в конце всё пакуется в образ на `alpine`. Версию передают аргументы `VERSION`, `CHANNEL` (`stable` или `dev`) и `COMMIT_SHA`.

## Gowave Node

Нода собирается обычным компилятором Go версии из `go.mod`. В работе ей не нужны Node.js, Python, CGO или LMDB.

```bash
git clone https://github.com/gowave-labs/node.git
cd node

CGO_ENABLED=0 GOOS=linux GOARCH=amd64 go build -trimpath -ldflags="-s -w" -o gowave-node-linux-amd64 ./cmd/gowave-node
CGO_ENABLED=0 GOOS=linux GOARCH=arm64 go build -trimpath -ldflags="-s -w" -o gowave-node-linux-arm64 ./cmd/gowave-node
```

Релизы передают номер версии через `-X main.AppVersion=...` без ведущей буквы `v`, иначе `gowave-node version` покажет значение из исходников:

```bash
CGO_ENABLED=0 GOOS=linux GOARCH=amd64 go build -trimpath \
  -ldflags="-s -w -X main.AppVersion=1.1.7" \
  -o gowave-node-linux-amd64 ./cmd/gowave-node
```

Кроме `amd64` и `arm64`, в релизах собираются бинарники под `386`, `armv7`, `armv6`, `armv5` (через `GOARM`), `riscv64`, а ещё `mips`, `mipsle` (`GOMIPS=softfloat`), `mips64` и `mips64le`.

Если для плагинов нужен свежий индекс ASN-префиксов `asn-prefixes.zip`, соберите его отдельно - для скрипта понадобятся Node.js с npm, Python 3, `curl` и `zstd`:

```bash
bash scripts/build-asn.sh dist/asn-prefixes.zip
```

## Публикация сборок

Основная публикация в обоих репозиториях устроена похоже.

- Пуш в `main` запускает `dev.yml` (изменения только в Markdown workflow пропускает; у ноды ещё исключён `LICENSE`). После CI пересобирается пре-релиз `dev`, а для панели дополнительно обновляются Docker-образы `:dev` и `:dev-<sha>`.
- По тегу вида `v1.2.3` срабатывает `release.yml`. Панель сначала прогоняет CI, потом прикрепляет бинарники, архив фронтенда, `SHA256SUMS` и пушит образы `:1.2.3` и `:latest` (тег с дефисом вроде `v1.2.3-beta.1` уходит в пре-релиз и `latest` не двигает). Нода выкладывает бинарники для всех Linux-архитектур, `asn-prefixes.zip`, `install.sh` и файлы контрольных сумм `checksums.txt` и `sha256sums.txt`.

## Проверки и тесты

Перед отправкой pull request прогоняйте проверки локально. Для новых крупных функций и заметных изменений поведения добавляйте автотесты в тот же PR - это правило общее для панели и ноды.

### Панель

Из корня `gowave-labs/gowave`:

```bash
just check
just test
```

Отдельно по бэкенду:

```bash
cd backend
go vet ./...
go test -race -count=1 ./...
```

По умолчанию тесты панели работают на SQLite в памяти. Чтобы прогнать их на PostgreSQL, передайте DSN в переменной окружения:

```bash
GOWAVE_TEST_POSTGRES='postgres://gowave:gowave@localhost:5432/gowave_test?sslmode=disable' go test -count=1 ./...
```

### Нода

Из корня `gowave-labs/node`:

```bash
go vet ./...
go test -race ./...
shellcheck install.sh scripts/*.sh
python3 tests/test_scripts.py
```

Интеграционный тест с настоящим ядром Xray запускается отдельно - без переменной `GOWAVE_NODE_TEST_CORE` он пропускается:

```bash
python3 scripts/fetch-test-core.py v26.7.28 /tmp/gowave-node-core
GOWAVE_NODE_TEST_CORE=/tmp/gowave-node-core/rw-core go test -race ./internal/xray -run RealCore -v
```
