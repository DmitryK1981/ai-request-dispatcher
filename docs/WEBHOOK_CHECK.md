# Live-проверка webhook (Phase 3)

**Дата:** 2026-11-30  
**Модель:** `openai/gpt-6-luna`, live через ProxyAPI  
**Приёмник:** локальный HTTP-сервер (`127.0.0.1`, случайный порт)  
**Секрет:** локальный тестовый, в `.env` не записан  
**По умолчанию:** `WEBHOOK_URL` в `.env` пуст → интеграция выключена; проверка запускалась с override в temp-БД.

## Сценарий

1. Реальный `process_ingest` (live LLM) на тексте заказа.
2. Тикет + задача + `webhook_outbox` пишутся в одной транзакции.
3. После commit событие доставляется на локальный URL.
4. Приёмник проверяет тело и HMAC-подпись.

## Результат

- Ingest: `processed`, `new_order`, задача создана.
- Request/ticket: `req_283d31f010d9436c` / `tkt_25e8a6d469734497`.
- Webhook `event_type`: `ticket.created`.
- Payload: `status=processed`, `category=new_order`, `requires_human=false`.
- HMAC SHA-256: **подпись совпала** (`sha256=...`).
- `Idempotency-Key` совпал с `event_id` (`wh_134ab1abd7f743bb8484`).
- `X-Webhook-Schema: 1`.
- Outbox: `status=sent`, `attempts=1`, `sent_at` заполнен, `last_error=NULL`.

## Что проверено тестами

- подпись и заголовки;
- эскалационный event `ticket.escalated`;
- skip spam по умолчанию и отправка при `WEBHOOK_SKIP_SPAM=false`;
- выключенный webhook (пустой URL) — outbox не создаётся;
- HTTP 500 → outbox `failed`, ingest остаётся успешным;
- повтор через `deliver_pending_webhooks` / `python -m app.cli webhook-retry` → `sent`, `attempts=2`;
- валидация URL и timeout.

## Важно

- Webhook отправляется синхронно после commit с коротким timeout; при сбое событие остаётся в outbox для retry. Для production — очередь/воркер.
- Payload содержит `fields` (телефон/email/адрес). Передавайте его только в доверенный HTTPS-endpoint; для реальных PII нужны согласие, DPA и retention.
- `WEBHOOK_SECRET` включает HMAC; проверяйте подпись на приёмнике.
- Включение webhook добавляет вторую интеграцию (Phase 3). По умолчанию она выключена, поэтому исходный MVP остаётся «одно действие».
