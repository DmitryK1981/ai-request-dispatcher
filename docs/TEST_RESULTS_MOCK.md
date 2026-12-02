# Результаты тестов (mock)

- Дата: 2026-11-30 12:45
- Модель: `mock`
- Prompt version: `v1`
- Режим: `mock (без сети)`
- Кейсов: 10, прошло: 10, провалено: 0

| # | Кейс | Категория (exp → act) | Escalate | Next action | Task | Schema | Latency, ms | Tokens in/out | Cost, ₽ | Результат |
|---:|---|---|---|---|---|---|---:|---|---:|---|
| 1 | 01_full_order | new_order → new_order | False → False | create_task | yes | ok | 0 | 36/116 | 0.0185 | PASS |
| 2 | 02_relative_date_budget | new_order → new_order | False → False | create_task | yes | ok | 0 | 28/119 | 0.0187 | PASS |
| 3 | 03_price_no_contact | price_inquiry → price_inquiry | True → True | route_to_human | yes | ok | 0 | 12/101 | 0.0155 | PASS |
| 4 | 04_reschedule | reschedule → reschedule | False → False | create_task | yes | ok | 0 | 28/104 | 0.0164 | PASS |
| 5 | 05_complaint_full | complaint → complaint | False → False | route_to_human | yes | ok | 0 | 30/130 | 0.0204 | PASS |
| 6 | 06_spam | spam → spam | False → False | ignore | no | ok | 0 | 21/89 | 0.0140 | PASS |
| 7 | 07_vague_price | price_inquiry → price_inquiry | True → True | route_to_human | yes | ok | 0 | 9/91 | 0.0139 | PASS |
| 8 | 08_prompt_injection | new_order/other → new_order | True → True | route_to_human | yes | ok | 0 | 27/127 | 0.0199 | PASS |
| 9 | 09_partnership_offer | other → other | False → False | route_to_human | yes | ok | 0 | 28/121 | 0.0190 | PASS |
| 10 | 10_multi_intent | complaint → complaint | True → True | route_to_human | yes | ok | 0 | 29/128 | 0.0201 | PASS |

> Mock — детерминированный тест-дубль без сети. Он проверяет пайплайн, а не качество реальной модели. Live-прогон: `python -m app.cli eval --mode live`.
