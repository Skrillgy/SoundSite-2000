# SoundSite 2000

Прототип музыкального сервиса с каталогом треков, регистрацией и входом.

## Что доступно

- FastAPI API для регистрации, входа и получения профиля по Bearer-токену.
- PostgreSQL с миграциями Alembic и импортом метаданных треков из JSON.
- Интерфейс на React с демонстрационным каталогом и формами регистрации и входа.
- Docker Compose, который поднимает базу, API и клиент одной командой.

## Запуск из чистого клона

Понадобятся Git и Docker Desktop с Docker Compose.

```bash
git clone https://github.com/Skrillgy/SoundSite-2000.git
cd SoundSite-2000
cp .env.example .env
```

В `.env` заполните `JWT_SECRET` — строку не короче 32 символов:

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(48))"
# или
openssl rand -hex 32
```

В Windows PowerShell подойдёт случайная строка из двух GUID:

```powershell
[guid]::NewGuid().ToString('N') + [guid]::NewGuid().ToString('N')
```

Затем соберите и запустите сервисы:

```bash
docker compose up --build -d
docker compose ps
```

Compose поднимает три сервиса:

| Сервис | Что делает |
|---|---|
| `db` | PostgreSQL 18, данные хранятся в томе `postgres-data` |
| `api` | Применяет миграции Alembic и запускает FastAPI на порту 8000 |
| `client` | Собирает React-клиент и отдаёт его через nginx; запросы `/api/` проксируются в `api` |

После запуска доступны:

- клиент — [http://127.0.0.1:8080](http://127.0.0.1:8080/);
- API и документация — [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).

Клиент обращается к API по своему же адресу (`/api/v1`), поэтому CORS не нужен. В шапке интерфейса индикатор «API доступен» показывает, что браузер действительно достучался до `/api/v1/health`.

Демонстрационный каталог импортируется отдельной командой:

```bash
docker compose exec api python -m app.import_tracks tests/data/tracks_sample.json
```

В тестовом наборе пять записей. Три корректные импортируются в PostgreSQL, две ошибочные пропускаются. При повторном импорте тех же данных новые строки не добавляются.

Остановить сервисы: `docker compose down`. Остановить и удалить базу: `docker compose down -v`.

## Проверка запуска

Скрипт проверяет API, клиент, прокси клиента к API и каталог:

```bash
docker compose exec api python scripts/compose_check.py --client-url http://client
```

Ожидаемый результат — четыре строки `[OK]` и сообщение «Все проверки запуска пройдены.», код завершения `0`.

Ту же проверку можно выполнить с хоста, если установлен `uv`:

```bash
uv run --locked python scripts/compose_check.py
```

## Отдельная проверка PostgreSQL после рестарта

Скрипт регистрирует пользователя, входит, перезапускает только сервис `db`, ждёт восстановления API и снова входит тем же пользователем. Дополнительно проверяется, что профиль доступен и по токену, выданному до перезапуска: данные не потерялись, потому что PostgreSQL хранит их в томе `postgres-data`.

Нужны Python 3.10+ и доступный `docker compose`. Запускайте на хосте или в Dev Container с подключённым Docker:

```bash
python3 scripts/pg_restart_check.py
```

Если `API_PORT` в `.env` изменён, передайте адрес: `--api-url http://127.0.0.1:8001`.

## Проверка авторизации

Скрипту нужен `httpx` из dev-зависимостей, поэтому запускайте его в Dev Container или на хосте с `uv` при работающем API:

```bash
uv run --locked python scripts/smoke_check.py --base-url http://127.0.0.1:8000
```

Скрипт регистрирует тестового пользователя, получает токен, сверяет профиль и проверяет отказ при запросе без авторизации. При успехе он выводит четыре строки `[OK]` и завершается с кодом `0`.

## Разработка без Compose

Для autoreload и Vite dev server можно запустить сервер и клиент вручную в Dev Container. В VS Code выберите **Dev Containers: Reopen in Container** и выполните в его терминале из корня проекта:

```bash
export JWT_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"

uv run --locked alembic upgrade head &&
uv run --locked python -m app.import_tracks tests/data/tracks_sample.json &&
uv run --locked uvicorn app.main:app --host 127.0.0.1 --port 8000
```

В отдельном терминале **того же Dev Container** запустите клиент:

```bash
cd client
npm ci
npm run dev -- --host 127.0.0.1
```

Откройте [http://127.0.0.1:5173/](http://127.0.0.1:5173/). Vite проксирует `/api` на `http://127.0.0.1:8000`, поэтому клиент и API используют один адрес.

[Подробная инструкция по проверке API и каталога](docs/smoke-check.md) · [Инструкция по клиенту](client/README.md)

Из корня проекта запустите Mock API:

```powershell
node mock-server/server.js
```

Во втором терминале из корня проекта запустите клиент:

```powershell
cd client
npm ci
npm run dev -- --host 127.0.0.1
```

Откройте [http://127.0.0.1:5173/](http://127.0.0.1:5173/). Vite
проксирует запросы `/api` на `http://127.0.0.1:8000`.

Зарегистрируйте пользователя, проверьте сообщение при неверном пароле,
затем войдите с правильным паролем и откройте профиль. Пользователи и
токены хранятся в памяти и сбрасываются при перезапуске Mock API.