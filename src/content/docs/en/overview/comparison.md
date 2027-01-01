---
title: Comparison with Remnawave
description: How Gowave differs from the original Remnawave backend.
sidebar:
  order: 3
---

Gowave replaces the Remnawave backend and keeps its API. The differences are in how it works inside and in what it adds on top.

| | Gowave | Remnawave |
| :--- | :--- | :--- |
| Language | Go | TypeScript (Node.js) |
| Processes | One (multiple replicas supported on PostgreSQL) | Three: API, queue workers, scheduler |
| Database | SQLite or PostgreSQL | PostgreSQL and Valkey (Redis) |
| Memory under load | about 40 MB | about 1 GB |
| API ready after start | 0.15 s | 5.0 s |
| API | All 218 `@remnawave/backend-contract` 3.4.21 commands | Reference |
| Web interface | The Remnawave interface | Its own |
| Nodes | Go node and `remnawave/node` | `remnawave/node`; the Go node connects too |
| Installation | One-command installer, binary or Docker | Docker Compose |
| Updates | A button in the panel (systemd) or `docker compose pull`, stable and dev channels | `docker compose pull` |

Memory and startup were measured on the same setup; the methodology is on the [benchmarks](../../benchmarks/) page.

## Only in Gowave

- Running without Docker: one binary and an SQLite database.
- An [installer](../../install/installer/) that sets up HTTPS and moves data from Remnawave and PasarGuard.
- [Moving from SQLite to PostgreSQL](../../migration/sqlite-to-docker/) in one command, with rollback on failure.
- Importing from [PasarGuard](../../migration/pasarguard/) and [3x-ui](../../migration/3x-ui/).
- [Update channels](../../install/updating/#stable-and-dev-channels): stable from releases and dev from every commit.
- A custom [dashboard path](../../install/installer/#dashboard-path) with one variable and no proxy changes.
- A [log](../../reference/logs/) with a settings summary at startup and a JSON format for log collectors.

## What works differently

- **Regular expressions** in [response rules](../../features/subscription-rules/) and [templates](../../features/templates/) use RE2 (Go) syntax rather than JavaScript. Lookahead, lookbehind and backreferences are not supported, so a Remnawave rule that uses them stops matching in Gowave.
- **Docker updates** are not started from the panel: it shows the command to run on the server, see [updating](../../install/updating/).
- **Response rule headers** (`responseModifications.headers`) are an object, `{ "name": "value" }`. Remnawave uses an array of pairs; Gowave accepts it too and converts it, see [response rules](../../features/subscription-rules/#add-a-header-for-a-client).
- **No Redis.** Gowave skips the Redis variables, `API_INSTANCES` and the Redis Streams export; the full list is in the [reference](../../reference/environment/#what-gowave-ignores). On PostgreSQL, multiple panel replicas coordinate directly through the database (advisory locks and `LISTEN/NOTIFY`).

## What is compatible

- **API.** Endpoints, request and response formats, error codes and statuses follow `@remnawave/backend-contract`. The web interface is the Remnawave frontend.
- **Subscriptions.** Output for Xray JSON, Mihomo, sing-box, base64 and other clients is compared with reference output from the original backend.
- **Nodes.** The original `remnawave/node` and the [Go node](../../install/node/install/).
- **The subscription page** `remnawave/subscription-page`.
- **Bots and integrations** that use the Remnawave API with a token.

## What Gowave adds to the API

The node endpoints in **Gowave extensions** accept panel API tokens. When creating a token, expand **Nodes** and select individual operations or the whole read or write group. Both `nodes:*` and `*` cover all four operations.

| Operation | Individual scope | Group |
| --- | --- | --- |
| [Lifetime node traffic](../../../api/#GetNodesTrafficSummary) | `nodes:get` | `nodes:read` |
| [Node or Xray logs](../../../api/#GetNodeLogs) | `nodes:logs` | `nodes:read` |
| [Check for node or Xray updates](../../../api/#GetNodeUpdates) | `nodes:check-updates` | `nodes:read` |
| [Install a node or Xray update](../../../api/#ApplyNodeUpdate) | `nodes:apply-update` | `nodes:write` |

Group permissions also apply to existing tokens. Select both update operations to check for and install updates.

The other extensions require an **administrator session JWT**. An API token receives `403 Forbidden` even with the `*` scope. After [administrator login](../../../api/#Login), send the value of `response.accessToken` in the `Authorization: Bearer <token>` header for the following operations.

- Manage [profile templates](../../../api/#GetProfileTemplateCatalog) and [variable sets](../../../api/#ListProfileVariables) through `/api/profile-templates` and `/api/profile-variables`.
- [Preview the change](../../../api/#PreviewProfileChange) before saving. Send the same draft with `response.token` to [apply it](../../../api/#ApplyProfileChange). If `response.operation` is nonempty, use it to [check each node](../../../api/#GetProfileOperation).
- `GET /api/system/updates/check`, `POST /api/system/updates/apply` and `GET /api/system/updates/status` - [panel updates](../../install/updating/) on systemd and their progress;
- `POST /api/system/actions/restore` - restore from a backup.

Managing API tokens, passkeys, panel settings and node SSH connections also requires an administrator session. The [SSH WebSocket](../../../api/#NodeSshSocket) also requires a one-time ticket. Search for `Admin only` in the [API reference](../../../api/#authentication) to find all these operations.

`PATCH /api/nodes` accepts `trafficTrackingStart`, a field the contract does not have. It sets where the counter starts when the update turns traffic tracking on: `keep` keeps what was counted since the last reset (as Remnawave does), `zero` starts from nothing, `period` recounts the current period from the history.

Yandex sign-in is removed. The `yandex` fields in the OAuth settings remain for contract compatibility, but the provider is always disabled and the panel discards saved credentials. For the other providers, email matching is case-insensitive and requires a verified email unless a custom access claim grants login.

## How it is verified

- Tests compare the route list with the contract and validate real handler responses against the contract's JSON schemas on both SQLite and PostgreSQL in every CI run.
- Subscription output is compared with committed reference fixtures captured from the original backend.

## Where things are documented

Gowave subscriptions are covered here: [response rules](../../features/subscription-rules/), [Xray JSON, Mihomo and sing-box templates](../../features/templates/), [variables](../../features/template-variables/). Config profiles are regular Xray configs, so protocols and transports follow the [Xray documentation](https://xtls.github.io/config/).
