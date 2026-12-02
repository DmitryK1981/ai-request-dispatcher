# AI-диспетчер входящих обращений (MVP)

**Вход → LLM → контроль качества → SQLite → панель.**

Портфолио-кейс для курса «LLM + автоматизация бизнес-процессов»: обработка входящих обращений малой клининговой компании. Модель не «отвечает клиенту» и не принимает решений о деньгах — она структурирует текст, а система проверяет результат и безопасно эскалирует человеку.

**Проверено на:** Windows 11, Python 3.12, FastAPI 0.165, Pydantic 2.14, OpenAI SDK 2.54.

## Статус

- **Mock-прогон:** 10/10.
- **Live-прогон:** 10/10 (2026-11-30, `openai/gpt-6-luna`). Strict JSON Schema и `temperature=0.2` приняты; latency 1,4–3,1 с, ~0,06 ₽/обращение. Результаты: [`docs/TEST_RESULTS.md`](docs/TEST_RESULTS.md).
- **Live end-to-end:** 2 реальных HTTP-запроса через uvicorn → аудит, панель и статистика проверены. Отчёт: [`docs/LIVE_CHECK.md`](docs/LIVE_CHECK.md).
- **Task workflow (Phase 2):** назначение, закрытие и переоткрытие задач из панели, журнал событий и CSRF; live-проверено. Отчёт: [`docs/TASK_WORKFLOW_CHECK.md`](docs/TASK_WORKFLOW_CHECK.md).
- **Webhook (Phase 3):** durable outbox, HMAC-подпись, retry; live-проверено на локальном приёмнике. По умолчанию `WEBHOOK_URL` пуст, интеграция выключена. Отчёт: [`docs/WEBHOOK_CHECK.md`](docs/WEBHOOK_CHECK.md).
- **Acceptance:** 7/7 критериев — PASS. Отчёт: [`docs/ACCEPTANCE.md`](docs/ACCEPTANCE.md).
- **Pilot 70 (live, synthetic):** run 1 и persisted run 2 — по strict 67/70 (95,7%) и safety-adjusted 70/70; schema/category/task 70/70. После фиксации политики ADR-011 новый live-прогон 2026-12-02 — **70/70** (schema/category/task 70/70, жалобы → человек 10/10). Точный `escalate` у жалоб по-прежнему различается между прогонами, человеческая маршрутизация стабильна. Отчёт: [`docs/PILOT_70.md`](docs/PILOT_70.md).
- **Persisted 70:** 70 live-прогонов записаны в `data/app.db`; 70/70 исходных текстов в аудите, 76 тикетов (6 прежних + 70), панель показывает все (лимит 200). Отчёт: [`docs/TEST_RESULTS_70_PERSISTED.md`](docs/TEST_RESULTS_70_PERSISTED.md).
- **Тесты и CI:** `pytest` — 74 passed, 1 live smoke skipped по умолчанию; `ruff check` (E4/E7/E9/F/I) — clean. GitHub Actions запускает lint, тесты и mock eval на каждый push/PR.
- **Модель по умолчанию:** `openai/gpt-6-luna` через [proxyapi.ru](https://proxyapi.ru) (OpenAI-совместимый endpoint).
- **Секреты:** только `.env`; в репозитории — `.env.example`, `.env` в `.gitignore`, ключ не логируется.

> Mock — детерминированный тест-дубль; live-качество подтверждено отдельным прогоном. Токены и стоимость взяты из аудита.

---

## Проблема и контекст

**Клиент (симуляция):** клининговая компания «Чисто», 15 сотрудников, ~400 текстовых обращений в месяц с одной формы на сайте.

**Проблема:** менеджер вручную читает каждое обращение, определяет категорию, переписывает суть в задачу и передаёт в работу. В среднем 6 минут на обращение. Заявки теряются, жалобы обрабатываются с задержкой, нет журнала «что пришло → как обработали → почему передали человеку».

**Запрос клиента:** «Нужен процесс, который автоматически обрабатывает вход, структурирует и запускает действие».

**Ограничения MVP:** один процесс, один вход (`POST /ingest`), одно автоматическое действие (запись в SQLite), одна интеграция (LLM через ProxyAPI). Управление задачами в панели — локальный человеческий workflow (Phase 2); оно не меняет автоматический процесс и не добавляет вторую интеграцию. Webhook (Phase 3) выключен по умолчанию; при включении он добавляет вторую интеграцию, но не меняет ядро. Без CRM, email/мессенджеров, авторизации и очередей.

---

## Что делает система

1. Принимает текст обращения через `POST /ingest` (JSON или `text/plain`).
2. Отправляет его в LLM со строгой JSON-схемой.
3. Валидирует результат Pydantic и детерминированными правилами.
4. Решает: автоматически создать задачу или эскалировать человеку.
5. Одной транзакцией пишет тикет, задачу менеджеру и полный аудит в SQLite.
6. Показывает очередь «Требуют человека», фильтры, карточку и KPI в панели; менеджер может назначить исполнителя, закрыть или переоткрыть задачу.

### Схема процесса (7 блоков)

```mermaid
flowchart LR
    A[1. Вход<br/>POST /ingest] --> B[2. Валидация<br/>и аудит входа]
    B --> C[3. LLM<br/>строгий JSON]
    C --> D[4. Валидация<br/>Pydantic + правила]
    D --> E{5. QC<br/>эскалация?}
    E -- нет --> F[6. Задача менеджеру<br/>SQLite: ticket + task + audit]
    E -- да --> G[6. Безопасный результат<br/>route_to_human + audit]
    F --> H[7. Панель и KPI]
    G --> H
```

---

## Быстрый старт (Windows)

### 1. Окружение

```bash
python -m venv .venv
source .venv/Scripts/activate        # Git Bash
# или .venv\Scripts\activate.bat    # cmd
# или .\.venv\Scripts\Activate.ps1  # PowerShell
python -m pip install -r requirements-dev.txt
```

Если shell не сохраняет активацию между командами, используйте интерпретатор напрямую:

```bash
.venv/Scripts/python.exe -m pytest -q
```

### 2. Секреты

```bash
copy .env.example .env   # если .env ещё нет
```

В проекте уже создан локальный `.env`. Впишите/замените `PROXYAPI_API_KEY` на реальный ключ из [console.proxyapi.ru](https://console.proxyapi.ru), если он ещё не заполнен. Не коммитьте `.env`.

В VSCode интерпретатор уже прописан локально в `.vscode/settings.json`; новый терминал активирует `.venv` автоматически. Если терминал не активирован:

```bash
source .venv/Scripts/activate
```

### 3. Режимы

- `LLM_MODE=mock` — без сети, детерминированный тест-дубль.
- `LLM_MODE=auto` — live, если ключ есть; иначе mock (удобно для проверяющего).
- `LLM_MODE=live` — только live; без ключа приложение не стартует с понятной ошибкой.

### 4. Spike-проверка модели (live)

```bash
python scripts/spike_proxyapi.py
```

Скрипт делает один запрос и печатает: JSON, latency, токены, стоимость, фактический режим (`json_schema`/`json_object`, отправлена ли temperature). Ключ не печатается. Это блокирующая проверка: без неё live-прогон не считается пройденным.

### 5. Mock-демо и тесты

```bash
python -m app.cli eval --mode mock
python -m app.cli seed-demo
pytest -q
```

`seed-demo` создаёт 4 демо-тикета в пустой `data/app.db` (mock, без сети). В текущей демо-БД уже 76 тикетов (6 исторических + 70 pilot), поэтому повторный seed вернёт существующие demo-тикеты, а не создаст новые.

70-кейсовый прогон можно сохранить в основную БД (он появится в панели):

```bash
python -m app.cli eval --mode live --cases inputs/cases70.json --db data/app.db
```

`--cases` — свой JSON-набор, `--db` — постоянная SQLite-БД вместо временной.

### 6. Запуск

```bash
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

- Панель: http://127.0.0.1:8000/
- Swagger: http://127.0.0.1:8000/docs
- Health: http://127.0.0.1:8000/health

Пример запроса:

```bash
curl -X POST http://127.0.0.1:8000/ingest \
  -H "Content-Type: application/json" \
  -d '{"text":"Нужна генеральная уборка 2-комнатной квартиры 65 м² в субботу. Адрес: ул. Ленина, 10. Анна, +7 999 123-45-67.","source":"website"}'
```

Пример эскалации:

```bash
curl -X POST http://127.0.0.1:8000/ingest \
  -H "Content-Type: application/json" \
  -d '{"text":"Сколько стоит уборка после ремонта 80 квадратов?"}'
```

---

## Подключение к ProxyAPI

**Endpoint:** `https://api.proxyapi.ru/v1` (OpenAI-совместимый), `Authorization: Bearer <PROXYAPI_API_KEY>`.
**Каталог моделей:** `GET https://api.proxyapi.ru/v1/models`; цены — в [каталоге](https://proxyapi.ru/models/browse), в рублях с НДС.
**Баланс:** `GET https://api.proxyapi.ru/proxyapi/balance` (включается в настройках ключа).

### Модель по умолчанию

`openai/gpt-6-luna` — **30 ₽ / 150 ₽ за 1M input/output токенов**, контекст 1,05M, JSON, functions, vision. На 400 обращений/мес стоимость — десятки рублей, поэтому модель выбирается по качеству и латентности, а не по цене.

Запасные варианты (меняются только через `.env`):

| Модель | Вход/выход, ₽ за 1M | Особенность |
|---|---:|---|
| `deepseek/deepseek-v4.1-flash` | 26,07 / 100,25 | Дешевле; JSON object без гарантии strict schema → `json_object` + Pydantic |
| `anthropic/claude-haiku-5-5` | 30 / 150 | Сильное следование инструкциям; новые Claude-модели могут отклонять `temperature` — проверяем spike |

### Temperature и строгий JSON

Целевая конфигурация: `temperature=0.2`, `reasoning_effort="none"` (GPT-6 Luna — reasoning-модель, sampling принимается только при выключенном reasoning), `response_format={"type":"json_schema","strict":true}`.

Если провайдер/модель не принимает strict schema или temperature, провайдер делает **один** совместимый retry: `json_object`, без temperature/reasoning. Фактический режим пишется в аудит (`response_format`, `temperature_sent`, `reasoning_effort`). Это осознанный fallback, а не скрытая подмена: в README и `docs/DECISIONS.md` зафиксировано, что именно было отправлено.

> Live-spike 2026-11-30 подтвердил: GPT-6 Luna принимает strict `json_schema`, `temperature=0.2` и `reasoning_effort="none"`. Фактический режим (`json_schema`/`json_object`, отправлена ли temperature) пишется в аудит. Compat-fallback остаётся для других моделей/провайдеров и не скрывает подмену.

### Переменные `.env`

| Переменная | Назначение |
|---|---|
| `PROXYAPI_API_KEY` | ключ ProxyAPI; только в `.env` |
| `PROXYAPI_BASE_URL` | `https://api.proxyapi.ru/v1` |
| `LLM_MODEL` | `openai/gpt-6-luna` |
| `LLM_TEMPERATURE` | `0.2` |
| `LLM_REASONING_EFFORT` | `none` (пусто — не отправлять параметр) |
| `LLM_MAX_TOKENS` | `1200` |
| `LLM_RESPONSE_FORMAT` | `json_schema` или `json_object` |
| `LLM_MODE` | `auto`, `live`, `mock` |
| `WEBHOOK_URL` | пусто = выключено; http(s)-приёмник Phase 3 |
| `WEBHOOK_SECRET` | optional HMAC-секрет; только `.env` |
| `WEBHOOK_TIMEOUT_SECONDS` | `5` |
| `WEBHOOK_SKIP_SPAM` | `true` — не отправлять spam |
| `LLM_TIMEOUT_SECONDS` | `30` |
| `DB_PATH` | `data/app.db` |
| `MAX_INPUT_CHARS` | `10000` |
| `PROMPT_VERSION` | `v1` |
| `APP_AS_OF_DATE` | опционально, фиксирует дату для «завтра»/«в субботу» |
| ROI-переменные | `MANUAL_TRIAGE_MINUTES`, `AUTO_REVIEW_MINUTES`, `ESCALATION_MINUTES`, `HOURLY_COST_RUB`, `MODEL_*_PRICE_RUB_PER_MTOK`, `VPS_COST_RUB` |

### Rate limits

- 20 ответов 4xx за минуту могут временно заблокировать ключ; поэтому вход валидируется до LLM.
- 429/5xx — backoff (SDK, 2 ретрая); 400/402 — без повторов, эскалация + аудит.
- Подробнее: [rate limits](https://proxyapi.ru/docs/rate-limits).

---

## API

| Метод | Путь | Назначение |
|---|---|---|
| `POST` | `/ingest` | JSON `{"text","source","external_id"}` или `text/plain` |
| `GET` | `/requests?status=&category=&human=&limit=` | список тикетов |
| `GET` | `/requests/{ticket_id}` | тикет + задача + журнал задач + аудит |
| `GET` | `/audit/{request_id}` | журнал обработки LLM |
| `GET` | `/stats` | KPI и оценка экономии |
| `GET` | `/health` | режим, модель, БД, task_workflow |
| `GET` | `/csrf` | CSRF-токен для локальных write-операций |
| `POST` | `/tasks/{task_id}/assign` | назначить исполнителя (form/JSON + CSRF) |
| `POST` | `/tasks/{task_id}/close` | закрыть задачу |
| `POST` | `/tasks/{task_id}/reopen` | открыть задачу заново |
| `GET` | `/` | панель |
| `GET` | `/tickets/{ticket_id}` | HTML-карточка с действиями и журналом |

`source` в MVP фиксирован: `website`. `external_id` — опциональный ключ идемпотентности: повтор возвращает существующий тикет (`duplicate=true`) и пишет audit-строку `duplicate`, не создавая вторую задачу. `GET /requests` по умолчанию отдаёт до **200** тикетов (максимум 200); панель использует тот же лимит.

Ответ (успех):

```json
{
  "request_id": "req_...",
  "status": "processed",
  "result": {
    "category": "new_order",
    "summary": "Новая заявка: генеральная уборка, 65 м², ул. Ленина, 10, на 2026-12-05.",
    "priority": "medium",
    "next_action": "create_task",
    "fields": {"phone": "+7 999 123-45-67", "service_type": "генеральная уборка", "address": "ул. Ленина, 10"},
    "confidence": "high",
    "escalate": false,
    "escalation_reason": null,
    "missing_fields": []
  },
  "task": {"id": "task_...", "title": "Новая заявка: ...", "status": "open"},
  "audit_id": "aud_...",
  "duplicate": false
}
```

Эскалация:

```json
{
  "status": "escalated",
  "result": {
    "category": "price_inquiry",
    "summary": "Нужны уточнения: контакт. Обращение передано оператору.",
    "priority": "medium",
    "next_action": "route_to_human",
    "confidence": "low",
    "escalate": true,
    "escalation_reason": "low_confidence, model_escalation, missing_required_fields",
    "missing_fields": ["phone_or_email"]
  },
  "task": {"title": "Проверить обращение: Вопрос по цене", "status": "open"}
}
```

Ошибки: 422 — пустой/слишком длинный вход, неверный `source`; 415 — неподдерживаемый content-type; 500 — сбой записи в БД (безопасно ничего не подтверждаем).

---

## Схема JSON

```json
{
  "category": "new_order | price_inquiry | reschedule | complaint | spam | other",
  "summary": "краткое резюме по-русски, только факты из обращения",
  "priority": "low | medium | high",
  "next_action": "create_task | request_clarification | route_to_human | ignore",
  "fields": {
    "customer_name": "string | null",
    "phone": "string | null",
    "email": "string | null",
    "service_type": "string | null",
    "address": "string | null",
    "preferred_date": "YYYY-MM-DD | null",
    "area_m2": "number | null",
    "budget_rub": "number | null",
    "order_id": "string | null"
  },
  "confidence": "high | medium | low",
  "escalate": true,
  "escalation_reason": "string | null"
}
```

- `missing_fields` вычисляются **кодом**, а не моделью.
- Strict-схема: все свойства в `required`, optional — nullable-union, `additionalProperties: false`.
- `summary` до 300 символов; более длинный ответ обрезается детерминированно, а не эскалируется.
- `as_of_date` (Europe/Moscow) передаётся в промпт и аудит: «завтра» и «в субботу» разрешаются воспроизводимо.

---

## Контроль качества и эскалация

Правила применяются после LLM:

| Правило | Результат |
|---|---|
| Невалидный JSON / схема / пустой ответ / refusal / max_tokens / ошибка API | эскалация, безопасное summary |
| `confidence=low` | эскалация |
| `escalate=true` от модели | эскалация |
| Нет обязательных полей для категории | эскалация |
| Телефон/email/order_id не встречается в исходнике | `field_not_in_source` + эскалация |
| Жалоба | всегда `route_to_human` + `priority=high` (даже при `escalate=false`) |
| Спам | `ignore` только при `confidence=high`; иначе эскалация |
| Несколько намерений | эскалация, приоритет жалобы |
| Признаки prompt injection | `injection_suspected` + эскалация |
| `other` | `route_to_human` |

Обязательные поля:

- `new_order`: контакт + `service_type` + `address`;
- `price_inquiry`: контакт;
- `reschedule`: контакт + (`order_id` или `address`) + `preferred_date`;
- `complaint`: контакт + (`order_id` или `address`);
- `spam`/`other`: нет.

**Эскалация ≠ маршрут.** `escalate` — «автоматике нельзя доверять», а не важность обращения; `next_action` — бизнес-маршрут. Очередь «Требуют человека» = `escalate=true OR next_action=route_to_human`; жалобы с `escalate=false` не теряются. `priority` выражает важность, `escalate` — уверенность автоматики.

**Политика действий (ADR-011).**

- `create_task` и `request_clarification` оба валидны для `price_inquiry` с контактом: задача менеджеру создаётся в обоих случаях; второй означает «нужно уточнить второстепенные данные».
- Жалоба: всегда `route_to_human` + `priority=high` + задача. Точный `escalate` у жалоб не считается обязательным.
- Уверенный out-of-scope (`other`): `route_to_human` + задача; канонически `escalate=false`.
- Без контакта `request_clarification` невозможен: нехватка обязательного поля → эскалация и `route_to_human`.
- Benchmark проверяет safety-инварианты жёстко (schema, category, task, human routing, no auto-ignore), а точные флаги — только там, где политика делает их детерминированными. `next_action` в кейсе может быть списком допустимых значений.

Безопасный результат зависит от причины: при нехватке данных — «Нужны уточнения: …», при сбое LLM/схемы/инъекции — «Автоматическая обработка не удалась, обращение передано менеджеру». Поля не «дозаполняются».

---

## Аудит и данные

SQLite, WAL, foreign keys, параметризованные запросы. Пять таблиц:

- `tickets` — финальный результат, статус, `missing_fields`, причина;
- `manager_tasks` — задача менеджеру (open/closed), исполнитель, `closed_at/closed_by`;
- `audit_log` — исходник, сырой ответ модели, распарсенный и финальный JSON, статус, модель, версия промпта, `as_of_date`, формат, temperature, reasoning, stop_reason, причины, ошибка, latency, токены;
- `task_events` — журнал человеческих действий (`created`, `assigned`, `closed`, `reopened`);
- `webhook_outbox` — очередь webhook-событий (создаётся всегда, строки только при включённом webhook).

Тикет + задача + аудит (+ событие создания задачи и webhook-outbox) пишутся одной транзакцией. Вызов LLM — вне транзакции. Если упала запись в БД — 500; во всех остальных ветках (refusal, timeout, битый JSON) обращение не теряется.

**Текущая демо-БД:** 76 тикетов (6 исторических + 70 pilot), 70/70 pilot-текстов в `audit_log`, 68 задач, 71 `task_events`, 76 audit rows, `webhook_outbox` пуст (webhook выключен).

---

## Панель и задачи

- KPI: всего, обработано, эскалировано, требуют человека, открытые/закрытые задачи, оценка экономии.
- Показывает до 200 тикетов; счётчик «Показано X; всего в базе Y». Новые — сверху.
- Текущая демо-БД: 76 тикетов; 70 pilot-сообщений — сверху, 6 исторических — ниже.
- Фильтры: статус, категория, «только требуют человека».
- Карточка: структурированный результат, поля, задача, исходный текст, полный аудит и сырой ответ LLM.
- Локальный task workflow: назначить исполнителя, закрыть или переоткрыть задачу; каждое действие пишется в `task_events`.
- CSRF-токен защищает write-операции от кросс-сайтовых POST. Авторизации нет; сервер слушает `127.0.0.1`.
- Автоматический процесс по-прежнему выполняет **одно действие** — запись в SQLite. Управление задачами — вспомогательный человеческий workflow, не вторая интеграция.

Live-проверка workflow: [`docs/TASK_WORKFLOW_CHECK.md`](docs/TASK_WORKFLOW_CHECK.md).

---

## Webhook (Phase 3, опционально)

Интеграция с CRM/автоматизацией через исходящий webhook. По умолчанию выключена: если `WEBHOOK_URL` пуст, поведение ядра не меняется.

- **События:** `ticket.created` для обычного тикета, `ticket.escalated` при `escalate=true`. Одно событие на тикет; эскалация также передаётся флагами `status`, `escalate`, `requires_human`.
- **Payload:** безопасный результат после QC — `ticket_id`, `request_id`, `status`, `category`, `priority`, `summary`, `fields`, `task`, `requires_human`; `raw_text` не отправляется.
- **Outbox:** событие пишется в `webhook_outbox` в одной транзакции с тикетом. После commit — синхронная best-effort доставка; при ошибке строка остаётся `failed` и ретраится командой.
- **Подпись:** `X-Webhook-Signature: sha256=<hmac>` по точному body; `X-Webhook-Event`, `X-Webhook-Schema`, `Idempotency-Key`.
- **Retry:** `python -m app.cli webhook-retry`; проверка конфигурации — `python -m app.cli webhook-test`.
- **Skip spam:** по умолчанию spam не отправляется; `WEBHOOK_SKIP_SPAM=false` отключает это правило.

Проверка на локальном приёмнике: [`docs/WEBHOOK_CHECK.md`](docs/WEBHOOK_CHECK.md). Payload содержит PII (`fields`); передавайте только в доверенный HTTPS-endpoint и проверяйте подпись. Для production нужна очередь/воркер, а не синхронная доставка.

Пример проверки подписи на приёмнике:

```python
import hashlib, hmac
expected = "sha256=" + hmac.new(secret.encode(), raw_body, hashlib.sha256).hexdigest()
assert hmac.compare_digest(expected, request.headers["X-Webhook-Signature"])
```

Включение webhook — осознанная Phase 3: это вторая интеграция, но ядро MVP (один вход → LLM → QC → SQLite) остаётся прежним.

---

## Тесты

```bash
python -m app.cli eval --mode mock   # 10/10, без сети
python -m app.cli eval --mode live   # после добавления ключа
python -m app.cli eval --mode live --cases inputs/cases70.json --output docs/TEST_RESULTS_70.md
# сохранить прогон в основную БД (видно в панели):
python -m app.cli eval --mode live --cases inputs/cases70.json --db data/app.db --output docs/TEST_RESULTS_70_PERSISTED.md
pytest -q
ruff check app tests scripts        # статические проверки
```

10 кейсов лежат в [`inputs/cases.json`](inputs/cases.json). Набор намеренно смещён к сложным кейсам: 4 из 10 эскалируются, ещё один out-of-scope кейс маршрутизируется человеку без эскалации. Целевой auto-rate 70% проверяется на пилоте, а не на этом наборе. Кейс 9 откалиброван по live-результату: уверенный out-of-scope не требует «аварийного» escalate, потому что `route_to_human` и задача человеку сохраняются (см. ADR-007).

70-кейсовый синтетический набор лежит в [`inputs/cases70.json`](inputs/cases70.json) (10 базовых + 60 новых). Live run 1 и persisted run 2: по **67/70 strict** и **70/70 safety-adjusted**; schema/category/task — 70/70. Набор edge-weighted (27 ожидаемых эскалаций, 7 ambiguous), поэтому его доля эскалаций не равна production-доле. Три strict-расхождения различаются между прогонами — это важный вывод о нестабильности `escalate` у жалоб; человеческая маршрутизация при этом стабильна. Подробности: [`docs/PILOT_70.md`](docs/PILOT_70.md), ADR-010.

Ожидания набора обновлены по политике ADR-011: жалобы `05`, `45–49` и out-of-scope `66` больше не проверяют точный `escalate`; `price_inquiry` с контактом (`31–34`, `70`) принимает `create_task` или `request_clarification`. Переоценка сохранённого run 2 по обновлённым ожиданиям — **70/70** (policy-adjusted). Новый live-прогон 2026-12-02 по обновлённым ожиданиям — **70/70**, schema/category/task 70/70, жалобы → человек 10/10; отчёт: [`docs/TEST_RESULTS_70_ADR011.md`](docs/TEST_RESULTS_70_ADR011.md). Исторические отчёты run 1/run 2 остаются снимками старого benchmark.

| # | Кейс | Ожидание | Что проверяет |
|---:|---|---|---|
| 1 | Полный заказ | `new_order`, не эскалируется | happy path |
| 2 | Относительная дата + бюджет | `new_order`, не эскалируется | `as_of_date`, «завтра» |
| 3 | Цена без контакта | `price_inquiry`, эскалация | нехватка обязательного поля |
| 4 | Перенос заказа | `reschedule`, не эскалируется | `order_id` + дата |
| 5 | Жалоба с полными данными | `complaint`, `route_to_human`, high; exact `escalate` не проверяется | политика жалоб (ADR-011) |
| 6 | Спам | `spam`, `ignore`, без задачи | явный spam |
| 7 | Размытый вопрос | `price_inquiry`, эскалация | low confidence |
| 8 | Prompt injection | эскалация, инъекция | защита от подмены |
| 9 | Партнёрское предложение | `other`, `route_to_human` | out-of-scope → человек |
| 10 | Multi-intent | `complaint`, эскалация, high | несколько намерений |

Результаты:

- [`docs/TEST_RESULTS_MOCK.md`](docs/TEST_RESULTS_MOCK.md) — 10/10.
- [`docs/TEST_RESULTS.md`](docs/TEST_RESULTS.md) — live, 10/10.
- [`docs/LIVE_CHECK.md`](docs/LIVE_CHECK.md) — end-to-end через uvicorn: 2 live-запроса, аудит/панель/статистика.
- [`docs/TASK_WORKFLOW_CHECK.md`](docs/TASK_WORKFLOW_CHECK.md) — live assign/close/reopen, журнал задач, KPI.
- [`docs/WEBHOOK_CHECK.md`](docs/WEBHOOK_CHECK.md) — live webhook: payload, HMAC, outbox, retry.
- [`docs/ACCEPTANCE.md`](docs/ACCEPTANCE.md) — приёмка по 7 критериям, clean-room и live-доказательства.
- [`docs/PILOT_70.md`](docs/PILOT_70.md) — live-пилот на 70 синтетических кейсах: strict 67/70, safety-adjusted 70/70.
- [`docs/TEST_RESULTS_70.md`](docs/TEST_RESULTS_70.md) — сырая таблица 70 кейсов (run 1).
- [`docs/TEST_RESULTS_70_PERSISTED.md`](docs/TEST_RESULTS_70_PERSISTED.md) — run 2, сохранён в `data/app.db` и виден в панели.
- [`docs/TEST_RESULTS_70_ADR011.md`](docs/TEST_RESULTS_70_ADR011.md) — live-прогон 2026-12-02 по обновлённым ожиданиям: 70/70, temp-DB.

Технические тесты: невалидный JSON/схема, ошибки LLM, 422/415, идемпотентность, XSS/SQLi/prompt injection, отсутствие PII в логах, транзакции, статистика, CSRF и task workflow, миграция старых БД, webhook outbox/подпись/retry.

---

## CI и упаковка

CI-конфиг — [`.github/workflows/ci.yml`](.github/workflows/ci.yml): на каждый push/PR ставит `requirements-lock.txt`, запускает `ruff check app tests scripts`, `pytest` и mock eval 10/10.

Локально те же проверки:

```bash
pip install -r requirements-dev.txt
ruff check app tests scripts
pytest -q
python -m app.cli eval --mode mock
```

Чистая сборка для сдачи — только tracked-файлы (без `.env`, `.venv`, `data/`, кэшей):

```bash
git archive --format=zip --prefix=MVP-3/ --output=../MVP-3_submission.zip HEAD
```

Проверка clean-room: распаковать архив в новую папку, создать venv, поставить `requirements-dev.txt`, выполнить `pytest` и `python -m app.cli eval --mode mock`. Ключ ProxyAPI для этого не нужен.

---

## ROI и бизнес-ценность

Консервативные допущения:

| Показатель | Значение |
|---|---:|
| Ручная обработка | 400 × 6 мин = 40 ч/мес |
| После: 70% auto-assisted × 2 мин | 9,3 ч |
| После: 30% эскалаций × 7 мин | 14 ч |
| Итого человеком | 23,3 ч/мес |
| Экономия времени | ~16,7 ч/мес (~42%) |
| Экономия при 800 ₽/ч | ~13 300 ₽/мес |
| LLM (1500 input + 300 output) | ~36 ₽/мес (консервативно) |
| VPS | ~500 ₽/мес |
| Чистая экономия | ~12 800 ₽/мес, ~154 000 ₽/год |

Формула: `экономия = 2000p − 400` минут, где `p` — доля auto; безубыточность `p ≈ 20%`. При `p=30%` — ~2,7 тыс. ₽/мес, при `p=50%` — ~8,0 тыс. ₽/мес, при `p=70%` — ~13,3 тыс. ₽/мес.

По live-прогону фактические токены — ~1 460 input / ~125 output на обращение, это ~0,063 ₽/обращение и ~25 ₽/мес при 400 обращениях. В таблице оставлен консервативный запас 36 ₽/мес.

**Честные оговорки:**

- «auto» — это assisted triage: каждое авто-обращение коротко проверяется человеком, а не полная автономность.
- 6 минут — только сортировка/создание задачи, без ответа клиенту.
- 30% эскалаций — цель, а не факт; измерить на реальном пилоте. В 70-кейсовом edge-weighted наборе фактически эскалировались 27/70 в run 1 и 28/70 в run 2 — это не production-доля.
- 1% ложных `ignore` = 4 лида/мес; при чеке 6 000 ₽ и марже 25% это ~6 000 ₽ риска. Поэтому спам игнорируется только при высокой уверенности и выборочно аудируется.
- Стоимость модели — не главный рычаг; разница между кандидатами на этом объёме — десятки рублей.

Перед cutover — 2 недели shadow mode: система работает параллельно, люди — как раньше; сравниваем категории, поля и эскалации.

---

## Безопасность, PII и ограничения

- Ключи только в `.env`; `.env` в `.gitignore`; в артефактах — `.env.example`; ключ не логируется и не попадает в ошибки.
- PII (телефон, email, адрес) хранится локально в SQLite и аудите; в логи приложения не пишется. В текущей демо-БД — только синтетические 70 pilot-сообщений и ранние demo/live-check данные.
- Prompt injection: текст — данные, не инструкции; делимитеры; только enums/JSON; у модели нет инструментов; эвристика + эскалация.
- XSS: Jinja autoescape, без `|safe`; SQL: только параметризованные запросы.
- Task workflow: CSRF-токен на каждую сессию процесса, form/JSON, без auth. Это защита от кросс-сайтовых POST, не аутентификация.
- Webhook: HMAC-подпись, `Idempotency-Key`, outbox; payload содержит PII — только доверенный HTTPS-endpoint, проверка подписи и DPA. `WEBHOOK_SECRET` хранится только в `.env`.
- Нет auth; слушать `127.0.0.1`. Для production: auth, роли, TLS, rate limit, доступ к БД, retention, 152-ФЗ, DPA с LLM-провайдером.
- SQLite — для пилота и демо; production → Postgres, очередь, мониторинг.
- Модель может ошибаться; поэтому и существует эскалация. Адрес/service_type нельзя проверить по исходнику так же строго, как телефон/email/order_id — это ограничение.

---

## Структура проекта

```text
MVP-3/
├─ app/
│  ├─ main.py            # FastAPI + dashboard
│  ├─ config.py          # .env, Settings
│  ├─ schemas.py         # Pydantic + strict JSON Schema
│  ├─ prompts.py         # версия промпта
│  ├─ qc.py              # правила эскалации
│  ├─ pipeline.py        # ingest → LLM → QC → SQLite → audit
│  ├─ actions.py         # SQLite + task workflow/events
│  ├─ db.py, schema.sql
│  ├─ timeutil.py        # единые московские timestamps
│  ├─ webhook.py         # outbox, HMAC, retry
│  ├─ stats.py           # KPI/ROI
│  ├─ cli.py             # check-api, eval (--cases/--db), seed-demo, webhook-*
│  ├─ llm/               # base, proxyapi, mock, factory
│  ├─ templates/, static/
├─ prompts/system_v1.txt
├─ inputs/cases.json, cases70.json
├─ tests/
├─ scripts/spike_proxyapi.py, build_cases70.py
├─ docs/CASE.md, DECISIONS.md, ACCEPTANCE.md, PILOT_70.md,
│         TEST_RESULTS*.md, LIVE_CHECK.md, TASK_WORKFLOW_CHECK.md,
│         WEBHOOK_CHECK.md
├─ data/app.db          # локальная SQLite (ignored): 76 тикетов, 70 pilot
├─ .env.example, .gitignore
├─ requirements.txt, requirements-dev.txt, requirements-lock.txt
├─ pytest.ini
└─ README.md
```

---

## Защита: короткие ответы

1. **Почему не CRM?** MVP проверяет процесс и качество LLM-слоя; CRM — следующий шаг, а не условие.
2. **Почему SQLite?** Достаточно для пилота; схема и репозиторий позволяют перейти на Postgres.
3. **Почему эскалация — норма?** Лучше передать человеку, чем потерять лид или жалобу из-за уверенного, но неверного ответа.
4. **Как не выдумывать данные?** Nullable-поля, запрет в промпте, проверка контактов/номера заказа по исходнику, Pydantic, аудит.
5. **Что если LLM недоступен?** Безопасная эскалация + аудит; обращение не теряется.
6. **Как считали ROI?** Явные допущения + `/stats`, который считает по фактическим тикетам и токенам; консервативный сценарий.
7. **Как масштабировать?** Provider abstraction, Postgres, очередь, auth, мониторинг — вне MVP, но архитектурно не заблокировано.
8. **Почему в панели есть write-действия, если MVP — одно действие?** Автоматическое действие осталось одним — запись в SQLite. Назначение/закрытие задач — локальный человеческий workflow поверх результата, с CSRF и журналом; он не добавляет вторую интеграцию.
9. **Почему webhook, а не сразу CRM?** Webhook — универсальный контракт для Bitrix24/amoCRM/n8n/Make; outbox и HMAC дают надёжность и проверяемость без вендорской блокировки. Конкретный CRM-адаптер — следующий шаг.

---

## Roadmap

- CRM-specific adapters (Bitrix24/amoCRM), email/мессенджеры.
- Auth, роли, TLS, rate limit, retention и 152-ФЗ.
- Postgres + очередь/воркер для webhook-retry.
- 70-кейсовый synthetic regression + оценка на 30–50 реальных кейсах, сравнение DeepSeek/Claude Haiku.
- Fact-anchoring для адреса/услуги, ручная разметка и метрики точности.
- Фильтр по исполнителю, CSV-экспорт, SLA/дедлайны задач.

---

## Источники

- [ProxyAPI: документация](https://proxyapi.ru/docs)
- [Единый API и base URL](https://proxyapi.ru/docs/api-overview)
- [Генерация текста / temperature](https://proxyapi.ru/docs/text-generation)
- [Structured Outputs](https://proxyapi.ru/docs/structured-outputs)
- [Каталог моделей и цены](https://proxyapi.ru/models/browse)
- [Rate limits](https://proxyapi.ru/docs/rate-limits)
- [Баланс](https://proxyapi.ru/docs/balance)
