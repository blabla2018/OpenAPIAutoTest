# OpenAPI-driven API Testing Framework

Фреймворк строит тесты от OpenAPI-спеки и разделяет их по назначению:

- `smoke`:
  маленький и максимально стабильный верхнеуровневый набор для быстрого сигнала "API вообще живо и базовые ручки работают"
- `generated`:
  deterministic кейсы, которые проект сам собирает из OpenAPI. Это основной прикладной слой
- `negative`:
  специальные негативные проверки и auth coverage, не дублирующие основной generated-слой
- `contract`:
  более исследовательский property-based слой через `Schemathesis`
- `workflows`:
  ручные бизнес-сценарии и цепочки вызовов

## Что умеет

- читает локальную или удаленную OpenAPI 3 spec
- валидирует spec перед генерацией тестов
- автоматически обнаруживает paths, параметры, request body, response schemas и security
- генерирует deterministic позитивные и негативные кейсы из OpenAPI
- использует `Schemathesis` для более плотного simple contract coverage
- умеет подхватывать изменения спеки без ручного добавления тестов под каждый endpoint
- поддерживает `JUnit XML`, `Allure` и HTML-отчеты

## Слои тестов

- `tests/smoke`
  самый короткий и стабильный слой. Подходит для локального quick check и первого CI-сигнала.
- `tests/generated`
  основной автогенерируемый слой.
- `tests/generated/test_generated_positive.py`
  позитивные deterministic кейсы: валидные запросы, boundary-позитивы, format-позитивы и heuristic-позитивы.
- `tests/generated/test_generated_negative.py`
  негативные deterministic кейсы: missing required, wrong type, invalid enum, invalid format, field-level проверки, path/query/body negative scenarios.
- `tests/negative`
  только специальные негативные проверки, которые не стоит смешивать с общим generated-слоем.
  Сейчас здесь auth-negative тесты по всем защищенным endpoint-ам.
- `tests/contract`
  слой `Schemathesis`. Это не фиксированный список кейсов, а property-based contract coverage, где одна операция может прогоняться много раз с разными входными данными. Для публичных demo API этот слой стоит считать исследовательским, а не основным KPI pass rate.
- `tests/workflows`
  ручные сценарии вида `create -> get -> update -> delete`. Они не генерируются из OpenAPI автоматически.

## Рекомендуемый порядок запуска

```bash
pytest tests/smoke
pytest tests/generated tests/negative
pytest tests/contract
pytest tests/workflows
```

Практический смысл слоев:

- `smoke`
  быстрый ответ "API поднято и базовый happy-path жив"
- `generated`
  основной контролируемый слой, который удобно держать зеленым
- `negative`
  целевые негативные и auth-проверки
- `contract`
  расширенное покрытие через `Schemathesis`; полезно для поиска неожиданных проблем, но этот слой чаще всего шумнее
- `workflows`
  бизнес-цепочки, которые обычно зависят от конкретного API и тестовых данных

## Быстрый старт

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e .
cp .env.example .env
# затем впишите свой API_TOKEN в .env
pytest
```

## Переменные окружения

- `OPENAPI_SPEC_SOURCE`:
  локальный путь или URL спеки. По умолчанию `specs/reqres-openapi.json`
- `API_BASE_URL`:
  базовый URL API. По умолчанию `https://reqres.in`
- `API_TOKEN`:
  валидный API key или bearer token для позитивных auth-тестов. Рекомендуется задавать через локальный `.env`
- `INVALID_API_TOKEN`:
  невалидный токен для auth negative. По умолчанию `invalid-token`
- `AUTH_HEADER_NAME`:
  имя auth header. По умолчанию `x-api-key`
- `AUTH_SCHEME`:
  схема токена, например `Bearer`. По умолчанию пустая строка для `ReqRes x-api-key`
- `STRICT_AUTH_EXPECTED`:
  `true/false`. Если `true`, auth negative тесты ожидают `401`
- `SCHEMATHESIS_POSITIVE_EXAMPLES`:
  сколько positive simple examples генерировать на каждую подходящую operation. По умолчанию `5`
- `SCHEMATHESIS_NEGATIVE_EXAMPLES`:
  сколько negative simple examples генерировать на каждую operation. По умолчанию `12`

## Примеры запуска

```bash
pytest tests/smoke
pytest tests/generated
pytest tests/negative
pytest tests/contract
pytest tests/workflows
SCHEMATHESIS_NEGATIVE_EXAMPLES=20 pytest tests/contract/test_contract_schemathesis.py -m property
pytest --junitxml=reports/junit.xml
pytest --alluredir=reports/allure-results
pytest --html=reports/report.html
```

## HTML-отчет

Самый удобный способ посмотреть результаты в читаемом виде:

```bash
mkdir -p reports
pytest --html=reports/report.html
```

После этого откройте файл `reports/report.html`.

Полезные варианты:

```bash
pytest tests/generated --html=reports/generated.html
pytest tests/negative --html=reports/negative.html
pytest tests/contract --html=reports/contract.html
```

## Изменение спеки

Система генерирует кейсы на этапе collection pytest. По умолчанию используется локальный snapshot `ReqRes` из `specs/reqres-openapi.json`, поэтому collection не зависит от сети.

Для текущей конфигурации проект запускает только те auth-protected операции, которые совместимы с доступной схемой авторизации. По умолчанию это `ApiKeyAuth` через `x-api-key`. `Bearer`-only app-user endpoints можно включить позже, если будет добавлен session token и переключена схема авторизации.

Файл `.env` в репозиторий не коммитится. Для примера настроек используйте `.env.example`.

Если spec изменилась, новые endpoints и новые параметры автоматически попадут в `generated` и `contract` слои при следующем запуске.

В проекте нет повторного запуска одних и тех же generated кейсов через разные файлы: каждый автокейс запускается один раз, а ручные и workflow-тесты вынесены отдельно.

Для сравнения версий спеки можно использовать `oasdiff` отдельно:

```bash
oasdiff -base old-openapi.json -revision new-openapi.json
```
