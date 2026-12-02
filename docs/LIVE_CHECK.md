# Live end-to-end check (uvicorn + ProxyAPI)

**Дата:** 2026-11-30  
**Сервер:** `uvicorn app.main:app --host 127.0.0.1 --port 8000`  
**Режим:** live, модель `openai/gpt-6-luna`, prompt `v1`  
**Ключ:** только в `.env`; в отчёте не приводится.

## Health

```json
{"status": "ok", "version": "0.1.0", "llm_mode": "live",
 "model": "openai/gpt-6-luna", "prompt_version": "v1", "db": "ok"}
```

## Запрос 1 — успешная обработка

- `request_id`: `req_e342148e55554e52`
- `ticket_id`: `tkt_1b343b7776da4b6b`
- HTTP: 200
- Статус: `processed`
- Категория: `new_order`
- `next_action`: `create_task`
- `escalate`: `false`
- Задача менеджеру: создана
- Резюме: «Нужна генеральная уборка двухкомнатной квартиры площадью 65 м² в субботу. Адрес: ул. Ленина, 10. Клиент — Анна.»

Аудит:

| Поле | Значение |
|---|---|
| model | `openai/gpt-6-luna` |
| audit status | `success` |
| response_format | `json_schema` |
| temperature_sent | `0.2` |
| reasoning_effort | `none` |
| stop_reason | `stop` |
| tokens in/out | 1479 / 155 |
| latency | 2836 ms |
| cost | 0.0676 ₽ |

## Запрос 2 — безопасная эскалация

Текст: «Сколько стоит уборка после ремонта 80 квадратов?»

- `request_id`: `req_841ed4b217c74576`
- `ticket_id`: `tkt_7a625ecc3d954ae7`
- HTTP: 200
- Статус: `escalated`
- Категория: `price_inquiry`
- `next_action`: `route_to_human`
- `escalate`: `true`
- Задача менеджеру: создана
- Резюме: «Нужны уточнения: контакт. Обращение передано оператору.»
- Причины: `low_confidence, model_escalation, missing_required_fields`

Аудит:

| Поле | Значение |
|---|---|
| model | `openai/gpt-6-luna` |
| audit status | `escalated` |
| response_format | `json_schema` |
| temperature_sent | `0.2` |
| reasoning_effort | `none` |
| stop_reason | `stop` |
| tokens in/out | 1442 / 114 |
| latency | 1680 ms |
| cost | 0.0604 ₽ |

## Панель и API

- `GET /requests` — 200, 6 тикетов (4 mock из seed + 2 live).
- `GET /requests/{ticket_id}` — 200, карточка + аудит.
- `GET /tickets/{ticket_id}` — 200, HTML содержит «Аудит обработки», `openai/gpt-6-luna`, `json_schema`.
- `GET /` — 200, панель содержит резюме обоих live-обращений.
- `GET /stats` — 200: `total=6`, `processed=4`, `escalated=2`, `requires_human=3`, `open_tasks=5`, `llm_cost_rub=0.2` (с учётом mock-тикетов), `model=openai/gpt-6-luna`.
- `GET /requests?human=1` — 200, live-эскалация присутствует.

## Вывод

Live-путь «HTTP → ProxyAPI → Pydantic/QC → SQLite → аудит → панель» работает. Оба live-тикета сохранены в `data/app.db` и доступны в панели; это синтетические демо-данные, не реальные PII.
