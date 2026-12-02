# Live-проверка task workflow

**Дата:** 2026-11-30  
**Сервер:** `uvicorn app.main:app --host 127.0.0.1 --port 8000`  
**Режим:** live, модель `openai/gpt-6-luna`, `task_workflow=local`  
**Тикет:** `tkt_1b343b7776da4b6b` (live-заказ из предыдущей проверки)  
**Задача:** `task_14d1bfd158434ab0`

## Исходное состояние

- задача `open`, исполнитель `manager`;
- журнал: `created / system` (событие создано миграцией для задач, появившихся до включения журнала).

## Действия через HTTP

| Действие | HTTP | Результат |
|---|---:|---|
| `POST /tasks/{id}/assign` | 303 → `/tickets/{id}` | исполнитель `senior_manager`, событие `assigned` |
| `POST /tasks/{id}/close` | 303 → `/tickets/{id}` | статус `closed`, `closed_at` заполнен, `closed_by=local`, событие `closed` |
| `POST /tasks/{id}/reopen` | 303 → `/tickets/{id}` | статус `open`, `closed_at=NULL`, событие `reopened` |

CSRF-токен получен через `GET /csrf` и передан в form-поле. Без токена или с неверным токеном — 403. POST без `assigned_to` — 422; неизвестная задача — 404.

## KPI после действий

- После закрытия: `open_tasks=4`, `closed_tasks=1`.
- После переоткрытия: `open_tasks=5`, `closed_tasks=0`.

## Итоговый журнал задачи

1. `created` — `system` — «Задача создана до включения журнала».
2. `assigned` — `local` — «Live-проверка: назначено старшему менеджеру».
3. `closed` — `local` — «Live-проверка: закрыто».
4. `reopened` — `local` — «Live-проверка: снова в работу».

Задача оставлена в состоянии `open`, исполнитель `senior_manager`, с полным журналом. В карточке `GET /tickets/{id}` видны «Журнал задачи», форма назначения и кнопка «Закрыть задачу».

## Границы

- Действия локальные, без авторизации; сервер слушает `127.0.0.1`.
- CSRF-токен защищает от кросс-сайтовых POST, но не заменяет auth.
- Автоматический процесс MVP по-прежнему выполняет одно действие — запись в SQLite; task workflow — вспомогательный человеческий workflow, не вторая интеграция.
- Для production нужны auth, роли, TLS и rate limit.
