---
title: Сравнение с Remnawave
description: Чем Gowave отличается от оригинального бэкенда Remnawave.
sidebar:
  order: 3
---

Gowave заменяет бэкенд Remnawave и держит его API. Различия в том, как он устроен внутри и что добавлено сверху.

| | Gowave | Remnawave |
| :--- | :--- | :--- |
| Язык | Go | TypeScript (Node.js) |
| Процессы | Один (на PostgreSQL можно запустить несколько реплик) | Три: API, обработчики очередей, планировщик |
| База данных | SQLite или PostgreSQL | PostgreSQL и Valkey (Redis) |
| Память под нагрузкой | около 40 МБ | около 1 ГБ |
| Готовность API после запуска | 0,15 с | 5,0 с |
| API | Все 218 команд `@remnawave/backend-contract` 3.4.21 | Эталон |
| Веб-интерфейс | Интерфейс Remnawave | Свой |
| Ноды | Go-нода и `remnawave/node` | `remnawave/node`, Go-нода тоже подключается |
| Установка | Установщик одной командой, бинарник или Docker | Docker Compose |
| Обновление | Кнопкой в панели (systemd) или `docker compose pull`, каналы stable и dev | `docker compose pull` |

Память и время запуска измерены на одинаковом стенде, методика на странице [бенчмарков](../../benchmarks/).

## Что есть только в Gowave

- Работа без Docker: один бинарник и база SQLite.
- [Установщик](../../install/installer/), который сам настраивает HTTPS и переносит данные с Remnawave и PasarGuard.
- [Переход с SQLite на PostgreSQL](../../migration/sqlite-to-docker/) одной командой с откатом при ошибке.
- Перенос из [PasarGuard](../../migration/pasarguard/) и [3x-ui](../../migration/3x-ui/).
- [Каналы обновлений](../../install/updating/#каналы-stable-и-dev): stable из релизов и dev из каждого коммита.
- Свой [путь веб-интерфейса](../../install/installer/#путь-панели) одной переменной, без настройки прокси.
- [Журнал](../../reference/logs/) со сводкой настроек при запуске и форматом JSON для сборщиков логов.

## Что работает иначе

- **Регулярные выражения** в [правилах ответа](../../features/subscription-rules/) и [шаблонах](../../features/templates/) работают в синтаксисе RE2 (Go), а не JavaScript. Lookahead, lookbehind и обратные ссылки не поддерживаются. Правило Remnawave с такими конструкциями в Gowave перестанет совпадать.
- **Обновление в Docker** не запускается из панели: она показывает команду для сервера, см. [обновление](../../install/updating/).
- **Заголовки в правилах ответа** (`responseModifications.headers`) - объект `{ "имя": "значение" }`. В Remnawave это массив пар, Gowave его тоже принимает и превращает в объект, см. [правила ответа](../../features/subscription-rules/#добавить-заголовок-для-клиента).
- **Redis не нужен.** Переменные Redis, `API_INSTANCES` и экспорт в Redis Streams Gowave пропускает, полный список - в [справочнике](../../reference/environment/#чего-в-gowave-нет). На PostgreSQL несколько реплик панели договариваются напрямую через базу (advisory locks и `LISTEN/NOTIFY`).

## Что совместимо

- **API.** Эндпоинты, форматы запросов и ответов, коды ошибок и статусы соответствуют `@remnawave/backend-contract`. Веб-интерфейс - фронтенд Remnawave.
- **Подписки.** Выдача для Xray JSON, Mihomo, sing-box, base64 и остальных клиентов сверяется с эталонным выводом оригинального бэкенда.
- **Ноды.** Оригинальная нода `remnawave/node` и [Go-нода](../../install/node/install/).
- **Страница подписки** `remnawave/subscription-page`.
- **Боты и интеграции**, которые ходят в API Remnawave по токену.

## Что Gowave добавляет к API

В разделе **Gowave extensions** запросы к нодам принимают API-токен из панели. При создании токена раскройте **Nodes** и выберите отдельные операции или сразу всю группу чтения или записи. Права `nodes:*` и `*` включают все четыре операции.

| Операция | Отдельное право | Группа |
| --- | --- | --- |
| [Трафик нод за всё время](../../api/#GetNodesTrafficSummary) | `nodes:get` | `nodes:read` |
| [Логи ноды или Xray](../../api/#GetNodeLogs) | `nodes:logs` | `nodes:read` |
| [Проверка обновлений ноды или Xray](../../api/#GetNodeUpdates) | `nodes:check-updates` | `nodes:read` |
| [Установка обновления ноды или Xray](../../api/#ApplyNodeUpdate) | `nodes:apply-update` | `nodes:write` |

Групповые права действуют и для ранее выданных токенов. Чтобы и проверять, и устанавливать обновления, выберите обе операции.

Остальные расширения требуют **JWT сессии администратора**. Даже с правом `*` API-токен получит `403 Forbidden`. После [входа в панель](../../api/#Login) передайте значение `response.accessToken` в заголовке `Authorization: Bearer <token>` для следующих операций.

- [Шаблоны профилей](../../api/#GetProfileTemplateCatalog) и [наборы переменных](../../api/#ListProfileVariables) доступны через `/api/profile-templates` и `/api/profile-variables`.
- Перед записью [проверьте изменения](../../api/#PreviewProfileChange). Передайте `response.token` вместе с теми же данными в [запросе на применение](../../api/#ApplyProfileChange). Если `response.operation` не пуст, по нему можно [проверить результат на каждой ноде](../../api/#GetProfileOperation).
- `GET /api/system/updates/check`, `POST /api/system/updates/apply` и `GET /api/system/updates/status` - [обновление панели](../../install/updating/) на systemd и его ход;
- `POST /api/system/actions/restore` - восстановление из бэкапа.

Сессия администратора нужна и для управления API-токенами, ключами доступа (passkeys), настройками панели и SSH-подключениями к нодам. Для [SSH WebSocket](../../api/#NodeSshSocket) дополнительно нужен одноразовый билет. Чтобы найти все такие операции в [справочнике API](../../api/#authentication), введите в поиске `Admin only`.

В `PATCH /api/nodes` есть поле `trafficTrackingStart`, которого нет в контракте. Оно задаёт, с чего начнётся счётчик, когда обновление включает учёт трафика: `keep` оставляет накопленное с последнего сброса (так делает Remnawave), `zero` начинает с нуля, `period` пересчитывает текущий период по истории.

Вход через Яндекс удалён. Поля `yandex` в настройках OAuth остались ради совместимости с контрактом, но провайдер всегда выключен, а сохранённые ключи панель отбрасывает. У остальных провайдеров регистр букв в email не важен, но адрес должен быть подтверждён, если вход не разрешён отдельным полем доступа в токене.

## Как это проверяется

- Тесты сверяют список маршрутов с контрактом и проверяют реальные ответы обработчиков JSON-схемами контракта - на SQLite и на PostgreSQL, в каждом CI.
- Вывод подписок сравнивается с зафиксированными эталонами, снятыми с оригинального бэкенда.

## Где что описано

Подписки Gowave описаны здесь: [правила ответа](../../features/subscription-rules/), [шаблоны Xray JSON, Mihomo и sing-box](../../features/templates/), [переменные](../../features/template-variables/). Профили конфигурации устроены как обычные конфиги Xray, поэтому протоколы и транспорты настраиваются по [документации Xray](https://xtls.github.io/config/).
