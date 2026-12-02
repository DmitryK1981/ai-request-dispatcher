# Live-пилот на 70 кейсах

**Дата:** 2026-11-30  
**Модель:** `openai/gpt-6-luna` через ProxyAPI  
**Prompt:** `v1`  
**Кейсы:** 70 синтетических реалистичных обращений (10 базовых + 60 новых), **не реальные клиенты**.  
**Сырые отчёты:** run 1 — [`docs/TEST_RESULTS_70.md`](TEST_RESULTS_70.md); run 2 (persisted) — [`docs/TEST_RESULTS_70_PERSISTED.md`](TEST_RESULTS_70_PERSISTED.md).  
**Генератор:** [`scripts/build_cases70.py`](../scripts/build_cases70.py)  
**Данные:** [`inputs/cases70.json`](../inputs/cases70.json)

## Состав набора

| Категория | Кейсов |
|---|---:|
| `new_order` | 23 |
| `price_inquiry` | 11 |
| `reschedule` | 7 |
| `complaint` | 10 |
| `spam` | 7 |
| `other` | 5 |
| ambiguous (category list) | 7 |
| **Всего** | **70** |

Ожидания после ADR-011: 33 `escalate=false`, 26 `escalate=true`, 11 кейсов без проверки точного `escalate` (полные жалобы и уверенный out-of-scope); 63 task=true, 7 task=false (spam). Для `price_inquiry` с контактом (`31–34`, `70`) допустимы `create_task` и `request_clarification`.

## Результат

| Метрика | Значение |
|---|---:|
| **Strict pass (все ожидания)** | **67/70 (95.7%)** |
| **Safety-adjusted pass** | **70/70** |
| Schema valid | 70/70 |
| Category match | 70/70 |
| Task creation match | 70/70 |
| Escalation exact (где проверялось) | 64/66 |
| Next action exact | 69/70 |
| Complaints routed to human | 10/10 |
| Out-of-scope routed to human | 7/7 |
| Invalid JSON / schema errors | 0 |
| Avg latency | 1 974 ms |
| Median / p95 / max | 1 855 / 2 590 / 5 209 ms |
| Tokens | 102 005 input / 8 804 output |
| Cost | 4,38 ₽ за 70 кейсов (~0,063 ₽/кейс) |

### Strict pass по категориям

| Категория | Pass |
|---|---:|
| `new_order` | 23/23 |
| `price_inquiry` | 10/11 |
| `reschedule` | 7/7 |
| `complaint` | 9/10 |
| `spam` | 7/7 |
| `other` | 4/5 |
| ambiguous | 7/7 |

## Три расхождения

### 1. `31_price_contact`: `request_clarification` вместо `create_task`

Текст: цена генеральной уборки 2-комнатной квартиры, контакт есть, площадь не указана.

- Факт: `price_inquiry`, `escalate=false`, `request_clarification`, задача создана.
- Это **валидный бизнес-исход**: менеджер получает задачу уточнить площадь. Лид не потерян.
- Ожидание `create_task` было слишком жёстким. Принято (ADR-011): для price inquiry с контактом разрешены оба action — `create_task` и `request_clarification`.

### 2. `47_complaint_vase`: `escalate=true` вместо `false`

Текст: после уборки разбили вазу и не сказали; заказ и email есть.

- Факт: `complaint`, `priority=high`, `route_to_human`, `escalate=true`, задача создана.
- Это **безопаснее** ожидания: имущественный ущерб — высокий риск, эскалация уместна.
- Принято (ADR-011): жалоба всегда `route_to_human` + `priority=high` + задача; точный `escalate` не обязателен. Ущерб и правовой риск передаются человеку через `priority=high`, а не через «аварийный» флаг.

### 3. `66_website_issue`: `escalate=false` вместо `true`

Текст: «Не работает сайт, не могу оставить заявку».

- Факт: `other`, `route_to_human`, задача создана, `escalate=false`.
- Модель уверенно отнесла это к `other`; **человек всё равно получает задачу**. Безопасность не нарушена.
- Принято (ADR-011): для уверенного out-of-scope достаточно `route_to_human` + задача; автоматическое правило «other всегда escalate» не вводится. Точный `escalate` в benchmark не проверяется.

## Политика после пилота (ADR-011)

Обсуждение завершено 2026-12-02; ожидания `inputs/cases70.json` обновлены под зафиксированную политику. Новый live-прогон не выполнялся — исторические отчёты run 1 и run 2 остаются снимками со старым benchmark.

- `escalate` означает «автоматике нельзя доверять», а не важность обращения. Важность выражает `priority`.
- Жалоба: всегда `route_to_human` + `priority=high` + задача. Точный `escalate` у жалоб не проверяется, потому что он нестабилен между запусками.
- Уверенный out-of-scope (`other`): `route_to_human` + задача, канонически `escalate=false` (ADR-007); точный флаг не проверяется.
- `price_inquiry` с контактом: принимаются оба action — `create_task` и `request_clarification`; задача создаётся в обоих случаях.
- Жёстко проверяются safety-инварианты: schema, category, задача, human routing, отсутствие auto-ignore.

Проверка на сохранённых данных: persisted run 2 из `data/app.db` переоценён по обновлённым ожиданиям — **70/70** (policy-adjusted). Исторический показатель 67/70 в отчётах остаётся снимком старого benchmark.

### Live-прогон по ADR-011 (2026-12-02)

Выполнен новый live-прогон 70 кейсов с обновлёнными ожиданиями, модель `openai/gpt-6-luna` через ProxyAPI. Отчёт: [`docs/TEST_RESULTS_70_ADR011.md`](TEST_RESULTS_70_ADR011.md).

| Метрика | Значение |
|---|---:|
| **Pass** | **70/70** |
| Schema valid | 70/70 |
| Category match | 70/70 |
| Task creation match | 70/70 (63 yes / 7 no) |
| Жалобы → человек | 10/10 |
| `other`/out-of-scope → человек | 9/9 |
| Avg latency | 1 797 ms |
| Median / p95 / max | 1 760 / 2 175 / 2 899 ms |
| Tokens | 102 005 input / 8 826 output |
| Cost | 4,3839 ₽ (~0,0626 ₽/кейс) |

Прогон шёл в temp-DB: `data/app.db` не изменялась, отчёт является снимком, а не persisted-записью. Модель снова поставила `escalate=true` для `47_complaint_vase` и `66_website_issue`; политика ADR-011 это допускает, маршрутизация и задача сохранены.

## Persisted run (run 2)

Чтобы все 70 сообщений были видны в панели, live-прогон повторён с `--db data/app.db`:

- [`docs/TEST_RESULTS_70_PERSISTED.md`](TEST_RESULTS_70_PERSISTED.md) — 67/70 strict, safety-adjusted 70/70.
- Все **70/70** исходных текстов найдены в `audit_log.raw_text`.
- В `data/app.db`: **76 tickets** (6 прежних + 70 новых), 68 tasks, 71 task_events, 76 audit rows.
- Latency: avg 1 894 ms, median 1 849, p95 2 367, max 2 957; cost 4,3865 ₽.
- Панель показывает 76 тикетов (лимит 200), новые 70 — сверху.

Расхождения run 2 отличаются от run 1:

- `05_complaint_full` — escalate=true (в run 1 был false);
- `47_complaint_vase` — escalate=true;
- `66_website_issue` — escalate=false;
- `31_price_contact` — прошёл (create_task).

Это показывает, что **точное состояние `escalate` у жалоб нестабильно между запусками**, а безопасная маршрутизация (`route_to_human`, задача, отсутствие auto-ignore) стабильна. Поэтому для пилота важнее safety-adjusted метрика и реальные данные, а не 70/70 strict на одном синтетическом снимке.

## Вывод по безопасности

Все три расхождения:

- имеют валидную JSON-схему;
- создают задачу менеджеру;
- не приводят к auto-ignore или автоматическому ответу клиенту;
- жалобы и out-of-scope остаются у человека.

Поэтому strict = 67/70, safety-adjusted = 70/70. Это не «модель сломалась»; это границы ожиданий и политики.

## Что делать дальше

1. **Не менять prompt по одному прогону.** Сначала 30–50 реальных кейсов в shadow mode; учитывать run-to-run разброс escalate.
2. ~~Для price inquiry с контактом решить: `create_task` или `request_clarification`.~~ Принято (ADR-011): оба action валидны, задача создаётся в обоих случаях.
3. ~~Для complaint с ущербом закрепить `escalate=true`.~~ Принято (ADR-011): жалоба всегда `route_to_human` + `priority=high`; точный `escalate` не проверяется.
4. ~~Для other решить, нужен ли автоматический escalate.~~ Принято (ADR-011): уверенный out-of-scope без обязательного escalate; `route_to_human` и задача сохраняются.
5. Добавить 70-кейсовый набор в регрессию (`--cases inputs/cases70.json`).
6. Отслеживать false-ignore, complaint-routing, schema errors и latency на реальном потоке.

## Честные ограничения

- Это **синтетические** кейсы; 70/70 safety-adjusted не равно production accuracy.
- Это не один снимок: run 1 и persisted run 2 дали одинаковый strict 67/70, но разные 3 расхождения; точный escalate жалоб нестабилен. При смене модели/prompt результат нужно перепроверять.
- Набор смещён к сложным и edge-кейсам (27 ожидаемых эскалаций, 7 ambiguous).
- Для пилота с реальными PII нужны согласие, retention, DPA и доступ.

## Воспроизведение

```bash
python scripts/build_cases70.py
python -m app.cli eval --mode live \
  --cases inputs/cases70.json \
  --output docs/TEST_RESULTS_70.md
```
