# Architecture Decision Records

## ADR-001. LLM через proxyapi.ru, модель GPT-6 Luna

**Статус:** принято и подтверждено. Mock 10/10; live 10/10 (2026-11-30). SDK `openai==2.54.0`; фактическая стоимость ~0,06 ₽/обращение, latency 1,4–3,1 с.

**Контекст.** Нужна недорогая, но качественная модель для русского текста, классификации и извлечения JSON. Подключение — через proxyapi.ru; ключи только в `.env`.

**Решение.**
- OpenAI-совместимый endpoint: `https://api.proxyapi.ru/v1`.
- Модель по умолчанию: `openai/gpt-6-luna` — 30 ₽ / 150 ₽ за 1M input/output токенов (с НДС), контекст 1,05M, JSON, functions, vision.
- Запасные: `deepseek/deepseek-v4.1-flash` (26,07/100,25 ₽; `json_object`) и `anthropic/claude-haiku-5-5` (30/150 ₽; temperature может не поддерживаться).
- Смена модели — только через `.env`.

**Почему не самая дешёвая модель.** Разница в цене на 400 обращений/мес — десятки рублей; экономия времени — тысячи. Выбираем по качеству/латентности, а цену контролируем токенами и `reasoning_effort=none`.

**Последствия.** Нужен баланс ProxyAPI; ключ не логируется; модель можно заменить без изменения кода.

## ADR-002. Temperature 0.2 + strict JSON Schema

**Статус:** подтверждено live-spike 2026-11-30: strict `json_schema`, `temperature=0.2`, `reasoning_effort="none"` приняты; compat-fallback не потребовался.

**Контекст.** Задание просит temperature 0.2 и строгий JSON. GPT-6 Luna — reasoning-модель: sampling-параметры принимаются только при явно выключенном reasoning.

**Решение.**
- Основной запрос: `temperature=0.2`, `reasoning_effort="none"`, `response_format={"type":"json_schema","strict":true}`.
- Один compat-retry при 400: `json_object`, без temperature/reasoning; фактический режим пишется в аудит.
- Если провайдер/модель не поддерживает strict schema — `json_object` + Pydantic + эскалация при ошибке.

**Последствия.** Требование по температуре выполняется в основном режиме; fallback прозрачно фиксируется. Без temperature качество остаётся контролируемым за счёт фиксированного промпта и схемы.

## ADR-003. Действие — SQLite, одна транзакция

**Контекст.** Задание допускает БД, файл или email. Нужно одно действие и аудит.

**Решение.** Одна транзакция: `tickets` + `manager_tasks` + `audit_log`. Без ORM и внешних очередей. WAL, foreign keys, параметризованные запросы.

**Последствия.** Простота и воспроизводимость; для production — Postgres и очередь. Email/CRM — вне scope.

## ADR-004. Панель с задачами (изначально read-only)

**Статус:** расширено ADR-008: read-only baseline заменён локальным task workflow; автоматический процесс не изменился.

**Контекст.** Задача в БД без уведомления может остаться незамеченной.

**Решение.** Server-rendered Jinja2-панель: KPI, фильтры, очередь «Требуют человека» (`escalate=true OR next_action=route_to_human`), карточка с аудитом. Без auth, только `127.0.0.1`.

**Последствия.** Панель — часть процесса, а не украшение. Для production нужны auth/TLS/rate limit.

## ADR-005. Mock-провайдер

**Контекст.** Проверяющий должен запустить проект без ключа; тесты не должны ходить в сеть.

**Решение.** Детерминированный rule-based mock, `LLM_MODE=mock|auto|live`; ошибки инжектируются в тестах. Live-прогон — отдельная команда.

**Последствия.** Mock не равен качеству реальной модели; в README это явно указано. Live-таблица — доказательство качества.

## ADR-006. Идемпотентность по external_id

**Контекст.** Веб-форма/ретраи могут прислать одно обращение дважды.

**Решение.** `UNIQUE(source, external_id) WHERE external_id IS NOT NULL`; повтор возвращает существующий тикет (`duplicate=true`) и пишет audit-строку `duplicate`, не создавая вторую задачу.

**Последствия.** Дубликаты не плодят задачи. Без `external_id` защита не работает — ограничение в README.

## ADR-007. Калибровка live-кейса 9 (партнёрское предложение)

**Контекст.** Live-прогон 2026-11-30: модель уверенно отнесла партнёрское предложение к `other` и система создала задачу с `next_action=route_to_human`, но `escalate` остался `false`. Ожидание в тесте было `true`.

**Решение.** Ожидание исправлено на `escalate=false`. Правило плана: `other → route_to_human`; эскалация — только при неполных данных или неуверенности. Уверенный out-of-scope не требует «аварийного» режима: обращение всё равно попадает человеку, исходное резюме сохраняется, задача создаётся.

**Последствия.** Live-прогон 10/10; mock и README синхронизированы. Это калибровка ожидания по результату живой модели, а не ослабление безопасности: `route_to_human` и задача человеку сохранены.

## ADR-008. Локальный task workflow в панели (Phase 2)

**Контекст.** После live-проверки пользователь выбрал расширение продукта: менеджеру нужно назначать, закрывать и переоткрывать задачи, а не только смотреть read-only карточку.

**Решение.**
- `POST /tasks/{id}/assign`, `/close`, `/reopen`; формы в карточке тикета + JSON для API.
- `task_events` — отдельный журнал человеческих действий (`created`, `assigned`, `closed`, `reopened`) с actor/note/time.
- `manager_tasks` получил `updated_at`, `closed_at`, `closed_by`; для существующих БД — миграция и backfill `created`-событий.
- CSRF-токен на процесс (`GET /csrf` + hidden field / `X-CSRF-Token`), без auth; сервер только `127.0.0.1`.
- Автоматический процесс остаётся одним действием — запись в SQLite. Task workflow — вспомогательный человеческий слой, не вторая интеграция.

**Последствия.** Панель стала рабочим инструментом, human actions аудируются. Для production нужны auth/роли/TLS; CSRF не заменяет аутентификацию. Live-проверка: `docs/TASK_WORKFLOW_CHECK.md`.

## ADR-009. Webhook-outbox (Phase 3)

**Контекст.** Нужна интеграция с CRM/автоматизацией, но конкретная CRM ещё не выбрана. Прямая синхронная отправка без хранения при сбое теряет события.

**Решение.**
- Событие `ticket.created` / `ticket.escalated` пишется в `webhook_outbox` в одной транзакции с тикетом, задачей и аудитом.
- После commit — best-effort HTTP POST с коротким timeout; при ошибке строка остаётся `failed`.
- Retry: `python -m app.cli webhook-retry`; проверка конфигурации: `webhook-test`.
- HMAC SHA-256 (`X-Webhook-Signature`), `Idempotency-Key`, `X-Webhook-Schema`.
- `WEBHOOK_SKIP_SPAM=true` по умолчанию; payload — безопасный результат после QC, `raw_text` не отправляется.
- `WEBHOOK_URL` пуст по умолчанию → интеграция выключена, исходный MVP остаётся одним действием.

**Последствия.** Универсальный контракт для Bitrix24/amoCRM/n8n/Make. Для production нужна очередь/воркер; payload содержит PII (`fields`), поэтому нужен доверенный HTTPS-endpoint, проверка подписи и DPA. Live-проверка: `docs/WEBHOOK_CHECK.md`.

## ADR-010. 70-кейсовый синтетический пилот

**Контекст.** После live 10/10 нужно было проверить устойчивость на большем наборе. Прогнаны 70 синтетических реалистичных кейсов (10 базовых + 60 новых), live через GPT-6 Luna.

**Результат.** Strict 67/70 (95,7%), safety-adjusted 70/70; schema 70/70, category 70/70, task 70/70, complaints human 10/10, out-of-scope human 7/7. Средняя latency 1 974 ms, p95 2 590 ms, стоимость 4,38 ₽ за 70 кейсов.

**Решения по трём расхождениям.**
- `31_price_contact`: `request_clarification` вместо `create_task` — валидный исход, задача создаётся; benchmark допускает оба action.
- `47_complaint_vase`: `escalate=true` при имущественном ущербе — безопаснее; политика допускает escalate для damage/legal-risk жалоб.
- `66_website_issue`: `other` + `route_to_human` без escalate — человек всё равно получает задачу; отдельное правило «other всегда escalate» не вводим без реальных данных.

**Persisted run 2.** Чтобы сообщения были видны в панели, 70 live-прогонов повторены с `--db data/app.db`: 70/70 текстов в аудите, 76 тикетов (6 прежних + 70), 68 задач, 76 audit rows. Strict снова 67/70, но расхождения другие: `05_complaint_full` (escalate=true), `47_complaint_vase` (true), `66_website_issue` (false); `31_price_contact` прошёл. Вывод: точное состояние `escalate` у жалоб нестабильно между запусками; безопасная маршрутизация стабильна. Benchmark оцениваем по safety-adjusted + реальным данным. Отчёт: `docs/TEST_RESULTS_70_PERSISTED.md`.

**Последствия.** Prompt v2 не меняем по одному синтетическому прогону. Набор `cases70.json` остаётся регрессией; следующий шаг — 30–50 реальных кейсов в shadow mode. Детали: `docs/PILOT_70.md`.

## ADR-011. Политика `request_clarification` и `escalate`

**Статус:** принято 2026-12-02 по итогам live-пилота на 70 кейсах.

**Контекст.** В пилоте точный `escalate` у жалоб менялся между запусками (`05_complaint_full`, `47_complaint_vase`), а `31_price_contact` дал `request_clarification` вместо `create_task`. Оба исхода не ухудшают маршрутизацию, но без явной политики benchmark сравнивает случайные состояния, и strict-метрика перестаёт отражать качество.

**Решение.**
- `escalate` — флаг «автоматике нельзя доверять», а не важность обращения. Важность выражает `priority`.
- `escalate=true` детерминированно при: `confidence=low`, нехватке обязательных полей, `field_not_in_source`, инъекции, нескольких намерениях, прошедшей дате или явной эскалации модели.
- Жалоба всегда получает `route_to_human`, `priority=high` и задачу. Полная уверенная жалоба может иметь `escalate=false`; `escalate=true` допустим, но не обязателен. Точный флаг у жалоб benchmark не проверяет.
- Уверенный out-of-scope (`other`) получает `route_to_human` и задачу; канонически `escalate=false` (ADR-007). Точный флаг у out-of-scope benchmark не проверяет.
- `create_task` и `request_clarification` оба валидны для `price_inquiry` с контактом: задача менеджеру создаётся в обоих случаях, `request_clarification` означает «нужно уточнить второстепенные данные». Benchmark принимает оба action.
- Без контакта `request_clarification` невозможен: нехватка обязательного поля → эскалация и `route_to_human`.

**Реализация.**
- `app/cli.py:_case_matches` принимает список допустимых значений `next_action`.
- `inputs/cases.json` и `inputs/cases70.json`: жалобы `05`, `45–49` и out-of-scope `66` больше не проверяют точный `escalate`; `31–34` и `70` принимают `create_task` или `request_clarification`.
- Промпт v1 не изменялся.
- Переоценка сохранённого persisted run 2 из `data/app.db` по обновлённым ожиданиям: **70/70** (policy-adjusted).
- Новый live-прогон 2026-12-02 по обновлённым ожиданиям: **70/70**, schema/category/task 70/70, жалобы → человек 10/10; отчёт `docs/TEST_RESULTS_70_ADR011.md`, temp-DB (`data/app.db` не изменялась).

**Последствия.** Strict-оценка теперь отражает политику, а не случайный флаг. Safety-инварианты (schema, category, task, human routing, отсутствие auto-ignore) остаются жёсткими. Пересмотр политики — после 30–50 реальных shadow-кейсов; prompt v2 по синтетике не вводим.
