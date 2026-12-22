# Living Tissue Dynamics · API экспериментов

Сервис хранит конфигурации и результаты прогонов прогноза траекторий клеток. Можно сравнить модели на одном тестовом окне, записать метрики нового прогона и удалить свою запись. ADE — средняя ошибка положения за горизонт прогноза, FDE — средняя ошибка на последнем кадре. Обе величины выражены в пикселях.

## Запуск

Понадобятся Docker с Compose v2 и Python 3 для однократной генерации настроек. Из корня репозитория перейдите в каталог сервиса и создайте локальный `.env`. Команда генерирует три разных секрета и при повторном запуске сохраняет существующий файл.

```bash
cd api
python3 - <<'PY'
import os
from pathlib import Path
from secrets import token_hex

env = Path(".env")
if not env.exists():
    lines = Path(".env.example").read_text().splitlines()
    secret_fields = {"POSTGRES_PASSWORD=", "APP_PASSWORD=", "JWT_SECRET="}
    lines = [line + token_hex(32) if line in secret_fields else line for line in lines]
    with os.fdopen(os.open(env, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as file:
        file.write("\n".join(lines) + "\n")
PY
docker compose up --build --wait
```

Swagger UI доступен по адресу [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs), схема OpenAPI — по адресу [http://127.0.0.1:8000/openapi.json](http://127.0.0.1:8000/openapi.json). Порт меняется через `APP_PORT`. PostgreSQL 16 хранит данные в именованном томе `pgdata`. Приложение дожидается готовности БД, применяет миграцию и запускает Uvicorn с UID 10001.

```bash
curl -fsS http://127.0.0.1:8000/info
```

Пример ответа с кодом `200`

```json
{"name":"Living Tissue Dynamics","scenario":"experiment-registry","description":"Реестр экспериментов по прогнозированию траекторий клеток.","version":"1.0.0"}
```

## Миграции и архив экспериментов

```bash
docker compose exec -T app alembic upgrade head
docker compose exec -T app python -m app.seed
curl -fsSG http://127.0.0.1:8000/experiments --data-urlencode 'model=No noise' --data limit=1
```

При первом импорте команда добавляет 45 записей, при повторном — 0. Архив воспроизводит таблицу из раздела 28 исследовательского ноутбука. Это пять вариантов обучения, три seed и три тестовых окна в последовательности 02 набора Fluo-N2DH-SIM+. В нём сохранены ошибки для динамического графа с горизонтом 50 кадров. Значения в CSV имеют точность опубликованной таблицы. Например, у `No noise` при seed 11 в окне с кадра 26 на четырёх клетках ADE равна 43.420 px, FDE — 81.897 px. [Таблица проекта](../eda/Living_Tissue_GNN.ipynb) · [CSV, включённый в образ](app/data/rollouts.csv)

Данные для повтора обучения загружает сам исследовательский ноутбук, раздел 1. Для API достаточно включённого CSV либо результатов собственных экспериментов. Запись сохраняет уже измеренные метрики, поэтому для запуска сервиса веса GNN и GPU не требуются. [Исходные данные Cell Tracking Challenge](https://data.celltrackingchallenge.net/training-datasets/Fluo-N2DH-SIM+.zip)

## Запись результата через API

В Swagger отправьте JSON с `username` и `password` из локального `.env` на `POST /auth/token`. Скопируйте `access_token` в **Authorize**. Для терминала этот же запрос можно выполнить из контейнера, где уже доступны настройки пользователя.

```bash
TOKEN=$(docker compose exec -T app python - <<'PY'
import json, os
from urllib.request import Request, urlopen
credentials = {"username": os.environ["APP_USERNAME"], "password": os.environ["APP_PASSWORD"]}
request = Request("http://127.0.0.1:8000/auth/token", json.dumps(credentials).encode(),
                  headers={"Content-Type": "application/json"})
with urlopen(request) as response:
    print(json.load(response)["access_token"])
PY
)
curl -sS -i http://127.0.0.1:8000/experiments \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"dataset":"demo","model":"my-baseline","seed":7,"window_start":26,"horizon":50,"cells":4,"ade_px":12.5,"fde_px":19.0}'
```

Ожидается `201 Created`. В ответе будут переданные поля, `graph_mode: "dynamic"`, назначенный базой `id` и `owner: "student"` при стандартном имени пользователя. Здесь `demo` обозначает пример ввода. Сохранённую запись можно получить через `GET /experiments/{id}`.

| Маршрут | Что делает |
|---|---|
| `GET /info` | Описание сервиса и версия |
| `POST /auth/token` | Выдаёт подписанный JWT с идентификатором пользователя `sub` и сроком действия `exp` |
| `POST /experiments` | Сохраняет конфигурацию и метрики от имени владельца токена |
| `GET /experiments` | Фильтр по точному значению `model`, сортировка по `id` по возрастанию, затем `offset` и `limit` |
| `GET /experiments/{id}` | Читает один сохранённый результат |
| `DELETE /experiments/{id}` | Удаляет собственную запись и возвращает `204` с пустым телом |

Публичное чтение позволяет сравнивать результаты команды. У `limit` допустим диапазон 1–100, по умолчанию 20. Отсутствие совпадений даёт `[]`. При неизменных данных `?model=No%20noise&limit=2&offset=0` и `?model=No%20noise&limit=2&offset=2` возвращают две последовательные страницы.

Запросы на запись и удаление требуют заголовка `Authorization: Bearer <token>`. Отсутствующий, недействительный или просроченный токен даёт `401`. Удаление чужой или архивной записи даёт `403`, обращение к отсутствующему положительному ID — `404`, ошибка проверки входных полей или границ страницы — `422`.

## Как проходит запрос

При `POST /experiments` FastAPI проверяет тело по схеме `ExperimentCreate`. Через `Depends` обработчик получает сессию SQLAlchemy и имя пользователя после проверки JWT. Сервисный модуль создаёт ORM-объект, присваивает владельца из токена и фиксирует транзакцию. FastAPI сериализует результат по `ExperimentRead`. За схемы отвечают `app/schemas.py` и `app/auth_schemas.py`, за маршруты — `app/experiments.py` и `app/auth_routes.py`, за бизнес-правила — `app/experiment_service.py`, за хранение — `app/db.py`, `app/models.py` и `migrations/`.

## Проверка

Выполните из каталога `api`.

```bash
docker build --target test -t living-tissue-api-tests .
docker run --rm living-tissue-api-tests
```

В локальном окружении с Python 3.12 используются те же тесты.

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m pytest -q
```

Pytest использует собственные учётные данные и временную SQLite с миграцией Alembic. Проверяются выдача и истечение JWT, права, валидация, отсутствие изменений при отказе, две страницы после фильтрации, повторный импорт и сохранность данных между экземплярами приложения.

Для проверки контейнерной БД создайте запись, сохраните её `id`, выполните `docker compose down` и `docker compose up -d --wait`. По этому же ID вернётся запись. После `DELETE` с действительным токеном и повторного перезапуска запрос к ней вернёт `404`. Команда `docker compose down` сохраняет том.
