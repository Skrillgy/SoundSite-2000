# Проверка API и каталога SoundSite 2000

Команды выполняются из корня репозитория в терминале Dev Container. Подготовка окружения и запуск сервера описаны в [корневом README](../README.md).

Проверка запуска всего стека описана в README (`scripts/compose_check.py`); она не требует зависимостей проекта и может выполняться внутри контейнера API. Для `smoke_check.py` нужен `httpx` из dev-зависимостей, поэтому запускайте его в Dev Container или на хосте с `uv`. Проверка входа после перезапуска PostgreSQL описана в README (`scripts/pg_restart_check.py`).

## Автоматические тесты

```bash
uv run --locked pytest -q
```

Тесты проверочного скрипта используют `httpx.MockTransport`. Для проверки запущенного сервера выполните следующий сценарий.

## Проверка регистрации и авторизации

Оставьте FastAPI запущенным. Во втором терминале того же Dev Container выполните:

```bash
uv run --locked python scripts/smoke_check.py --base-url http://127.0.0.1:8000
echo "Код завершения: $?"
```

Ожидаемый результат:

```text
[OK] Регистрация пользователя
[OK] Вход и получение токена
[OK] Получение своего профиля по Bearer-токену
[OK] Доступ к профилю без авторизации запрещён
Все проверки авторизации пройдены.
Код завершения: 0
```

Каждый запуск создаёт нового тестового пользователя. Запускайте скрипт на демонстрационной или тестовой БД.

| Код завершения | Значение |
|---|---|
| `0` | Все проверки прошли |
| `1` | Ошибка соединения, тайм-аут или неожиданный ответ API |
| `2` | Ошибка в параметрах команды |

`--base-url` принимает адрес сервера без `/api/v1`. Тайм-аут сетевых операций по умолчанию — 5 секунд. Его можно изменить параметром `--timeout`.

## Проверка каталога в PostgreSQL

После запуска по README импортируйте тестовый каталог. Для Compose выполните команду ниже:

```bash
docker compose exec api python -m app.import_tracks tests/data/tracks_sample.json
```

Для запуска без Compose в терминале с теми же настройками `POSTGRES_*`:

```bash
uv run --locked python -m app.import_tracks tests/data/tracks_sample.json
```

При первом импорте в пустую БД добавляются 3 трека, 2 записи пропускаются при валидации. При повторном импорте ожидаем Добавлено: 0, обновлено: 0, без изменений: 3, пропущено: 2

Проверьте количество строк и метаданные:

```bash
docker compose exec db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" "$@"' sh \
  -c 'SELECT count(*) AS total, count(DISTINCT id) AS unique_ids FROM tracks;' \
  -c 'SELECT id, title, artist, duration_ms FROM tracks ORDER BY id;'
```

Без Compose используйте `psql` с переменными `POSTGRES_*` запущенного окружения:

```bash
PGPASSWORD="$POSTGRES_PASSWORD" psql \
  -h "$POSTGRES_HOST" -p "$POSTGRES_PORT" -U "$POSTGRES_USER" -d "$POSTGRES_DB" \
  -c 'SELECT count(*) AS total, count(DISTINCT id) AS unique_ids FROM tracks;' \
  -c 'SELECT id, title, artist, duration_ms FROM tracks ORDER BY id;'
```

В чистой демонстрационной БД ожидаются `total = 3`, `unique_ids = 3` и три строки с метаданными. Этот сценарий использует тестовый набор `tests/data/tracks_sample.json`.