# SoundSite 2000

Прототип музыкального сервиса с каталогом треков, регистрацией и входом.

## Что доступно

- FastAPI API для регистрации, входа, автоматического продления сессии и получения профиля по Bearer-токену.
- PostgreSQL с миграциями Alembic и импортом метаданных треков из JSON.
- Каталог с поиском и фильтрацией, защищённое воспроизведение MP3 и глобальный плеер.
- Избранное, личные плейлисты, история прослушиваний и события дослушивания.
- Рекомендации «Популярное» и «Похожие треки», а также режим Sound Blind.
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

### Полный музыкальный релиз

Готовый релиз [audio-library-v2.0](https://github.com/Skrillgy/SoundSite-2000/releases/tag/audio-library-v2.0)
содержит 242 композиции Jamendo, `catalog.json`, сведения об авторах и
лицензиях (`ATTRIBUTION.md`) и результаты проверки аудиофайлов.

1. Скачайте `SoundSite-2000-audio.zip` из раздела Assets релиза.
2. Распакуйте архив в `../SoundSite-2000-audio` относительно корня
   репозитория (или в каталог `AUDIO_HOST_DIR`). `catalog.json` и MP3 должны
   оказаться непосредственно в этом каталоге.
3. Запустите Compose и импортируйте каталог:

```bash
docker compose up --build -d
docker compose exec -T api python -m app.import_tracks /media/audio/catalog.json
```

Первый импорт добавляет 242 записи в пустую БД. Повторный импорт того же
каталога должен показать `без изменений: 242, пропущено: 0`. Обложки уже
включены в метаданные релиза. SHA-256 опубликованного архива:
`f70eb65413e9c9e0a2d5f04d10efd2bccc7a065b0ecb5b159426b99c8b0b8db7`.

### Подготовка каталога Jamendo из CSV

Положите общий `tracks.csv` и распакованные файлы релиза в папку
`../SoundSite-2000-audio` рядом с репозиторием (или в свой `AUDIO_HOST_DIR`).
MP3 должны лежать в корне этой папки. Из корня проекта выполните:

```sh
uv run --locked python -m scripts.prepare_catalog ../SoundSite-2000-audio/tracks.csv ../SoundSite-2000-audio
```

Команда перезаписывает `catalog.json` и отчёт `skipped.tsv` в папке с музыкой.
Исходный `tracks.json` сохраняется. Проверьте отчёт до импорта.
Для каждой строки с `download_allowed=True` нужен один непустой
`jamendo-<source_id>-<название>.mp3`. Для ID 1204669 используется
`demo-melanie-ungar-what-is-love.mp3` с прежним ID демотрека.
Длительность берётся из CSV в секундах и переводится в миллисекунды.
При совпадении пути и расхождении менее секунды используется длительность из `tracks.json`.

Если исходный `tracks.json` содержит `cover_url`, скрипт сохраняет ссылку
на обложку; при отсутствии ссылки поле остаётся `null`. Исходные данные
также сохраняются в `tracks.csv`.

Для запущенного Compose:

```sh
docker compose exec api python -m app.import_tracks /media/audio/catalog.json
```

Повторный импорт обновляет записи по ID. Пропущенные записи из БД не удаляются.

### Демонстрационный каталог

Демонстрационный каталог импортируется отдельной командой:

```bash
docker compose exec api python -m app.import_tracks tests/data/tracks_sample.json
```

В тестовом наборе пять записей. Три корректные импортируются в PostgreSQL, две ошибочные пропускаются. При повторном импорте тех же данных новые строки не добавляются.

Остановить сервисы: `docker compose down`. Остановить и удалить базу: `docker compose down -v`.

## Демотрек для проверки аудиоплеера

Демотрек Melanie Ungar - What Is Love распространяется по лицензии [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/). Возьмите подготовленный для демо MP3 у команды. Источник записи - [Jamendo](https://www.jamendo.com/track/1204669/what-is-love).

1. Положите MP3 под именем `demo-melanie-ungar-what-is-love.mp3` в папку `SoundSite-2000-audio` рядом с папкой репозитория. Если в `.env` задан `AUDIO_HOST_DIR`, используйте эту папку. Compose подключает её к API по пути `/media/audio`.
2. Положите рядом `demo-track.json`, подготовленный для демо. Если файла под рукой нет, сохраните этот JSON в UTF-8 под тем же именем.

   ```json
   [
     {
       "id": "demo-melanie-ungar-what-is-love",
       "title": "What Is Love",
       "artist": "Melanie Ungar",
       "album": "What Is Love",
       "genre": "pop",
       "duration_ms": 212023,
       "cover_url": null,
       "audio_file": "audio/demo-melanie-ungar-what-is-love.mp3",
       "license": "CC BY 3.0",
       "license_url": "https://creativecommons.org/licenses/by/3.0/",
       "source_url": "https://www.jamendo.com/track/1204669/what-is-love"
     }
   ]
   ```

3. Запустите сервисы по инструкции выше и выполните из корня репозитория:

   ```bash
   docker compose exec api python -m app.import_tracks /media/audio/demo-track.json
   ```

   При первом импорте ожидается `Добавлено: 1`, при повторном импорте того же файла — `без изменений: 1`. В обоих случаях ожидается `пропущено: 0`.

4. Откройте [метаданные трека](http://127.0.0.1:8080/api/v1/tracks/demo-melanie-ungar-what-is-love). Проверьте название, исполнителя и `duration_ms: 212023`.
5. Войдите в аккаунт на [сайте](http://127.0.0.1:8080/). В том же браузере откройте [карточку трека](http://127.0.0.1:8080/tracks/demo-melanie-ungar-what-is-love) и проверьте воспроизведение, паузу, громкость и перемотку. Отдачу файла можно отдельно проверить по [прямой ссылке на аудио](http://127.0.0.1:8080/api/v1/tracks/demo-melanie-ungar-what-is-love/audio).
6. Откройте карточку в приватном окне. Плеер должен показать сообщение о необходимости войти в аккаунт, а прямая ссылка на аудио — вернуть `401 UNAUTHORIZED`.

Для всех шагов используйте `127.0.0.1`. Если в `.env` задан другой `CLIENT_PORT`, подставьте его в ссылки.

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

## История прослушиваний

`GET /api/v1/users/me/history?limit=20&offset=0` возвращает историю пользователя
из Bearer-токена. Cookie для аудио не заменяет Bearer. Параметр `limit` — от 1
до 100, `offset` — от 0. Ответ содержит `items`, `total`, `limit`, `offset`;
для пустой истории или страницы за её концом `items` пустой.

Один элемент соответствует одному воспроизведению (`playback_id`), включая
незавершённое. Повторные запуски одного трека остаются отдельными элементами.
Сначала идут новые запуски по `started_at` по убыванию; при одинаковом времени
используется `playback_id` по возрастанию. Этот порядок выбран для стабильной
пагинации, поскольку контракт явно не задаёт сортировку истории.
Вложенная карточка трека использует общую схему; даты возвращаются в UTC с `Z`.

Проверка API: `uv run --locked pytest tests/test_history.py`.
Тестовые воспроизведения создаются напрямую в БД. Сквозная проверка
`POST /api/v1/listening-events` → история выполняется после интеграции PR 2 и
PR 3 шестой недели: проверить `start`, `progress`, `completed`, `stop`, повторную
отправку событий и отсутствие чужих воспроизведений в истории.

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

[Подробная инструкция по проверке API и каталога](docs/smoke-check.md) · [Инструкция по клиенту](client/README.md) · [Сценарий демонстрации](docs/demo-script.md) · [Итоговая приёмка](docs/final-acceptance.md)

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

## Запуск тестов в Docker (Development)

Для разработки и автоматического тестирования предусмотрен отдельный development-образ, включающий dev-зависимости и все файлы тестов.

Запуск development-окружения:

```bash
docker compose -f compose.yaml -f compose.dev.yaml up -d --build
```

Запуск полного набора тестов:

```bash
docker compose -f compose.yaml -f compose.dev.yaml exec api pytest
```

Запуск отдельного файла тестов:

```bash
docker compose -f compose.yaml -f compose.dev.yaml exec api pytest tests/test_popular_tracks.py -v
```

Остановка development-окружения:

```bash
docker compose -f compose.yaml -f compose.dev.yaml down
```

Development использует отдельный Compose-проект `soundsite-2000-dev` с независимыми контейнерами, сетью и томом PostgreSQL.

Production и development используют одинаковые порты по умолчанию, поэтому перед переключением между режимами необходимо остановить текущее окружение.

Обычный запуск production-окружения остаётся без изменений:

```bash
docker compose up -d --build
```

Production-образ не содержит тестовых зависимостей и файлов тестов.

## Базовое нагрузочное тестирование

Сценарий `scripts/load_test.py` измеряет время ответа, пропускную способность
и ошибки при параллельных запросах каталога, рекомендаций, Sound Blind
и аудио (полная выдача и Range).
Инструкция запуска с изолированной тестовой БД, параметрами нагрузки
и результатами прогона находится в [docs/load-test.md](docs/load-test.md).
