# SoundSite 2000

Прототип музыкального сервиса с каталогом треков, регистрацией и входом.

## Что доступно

- FastAPI API для регистрации, входа и получения профиля по Bearer-токену.
- PostgreSQL с миграциями Alembic и импортом метаданных треков из JSON.
- Интерфейс на React с демонстрационным каталогом и формами регистрации и входа. Подключение форм и каталога к FastAPI запланировано отдельно.

## Запуск из чистого клона

Понадобятся Git, Docker Desktop, VS Code с расширением Dev Containers и Node.js 24 для запуска интерфейса.

```powershell
git clone https://github.com/Skrillgy/SoundSite-2000.git
cd SoundSite-2000
code .
```

### Сервер и PostgreSQL

В VS Code выберите **Dev Containers: Reopen in Container**. После запуска контейнера выполните в его терминале из корня проекта:

```bash
export JWT_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"

uv run --locked alembic upgrade head &&
uv run --locked python -m app.import_tracks tests/data/tracks_sample.json &&
uv run --locked uvicorn app.main:app --host 127.0.0.1 --port 8000
```

В тестовом наборе пять записей. Три корректные импортируются в PostgreSQL, две ошибочные пропускаются. При повторном импорте тех же данных новые строки не добавляются.

### Интерфейс

Откройте отдельный **Windows PowerShell** в корне клона и выполните:

```powershell
cd client
npm.cmd ci
npm.cmd run dev -- --host 127.0.0.1
```

Откройте [http://127.0.0.1:5173/](http://127.0.0.1:5173/) или адрес, который выведет Vite.

## Проверка авторизации

Оставьте сервер запущенным. Во втором терминале **того же Dev Container** выполните из корня проекта:

```bash
uv run --locked python scripts/smoke_check.py --base-url http://127.0.0.1:8000
```

Скрипт регистрирует тестового пользователя, получает токен, сверяет профиль и проверяет отказ при запросе без авторизации. При успехе он выводит четыре строки `[OK]` и завершается с кодом `0`.

[Подробная инструкция по проверке API и каталога](docs/smoke-check.md) · [Инструкция по клиенту](client/README.md)