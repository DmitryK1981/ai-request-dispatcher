# Результаты тестов (live)

- Дата: 2026-11-30 12:45
- Модель: `openai/gpt-6-luna`
- Prompt version: `v1`
- Режим: `live (ProxyAPI)`
- Кейсов: 10, прошло: 10, провалено: 0

| # | Кейс | Категория (exp → act) | Escalate | Next action | Task | Schema | Latency, ms | Tokens in/out | Cost, ₽ | Результат |
|---:|---|---|---|---|---|---|---:|---|---:|---|
| 1 | 01_full_order | new_order → new_order | False → False | create_task | yes | ok | 2794 | 1484/150 | 0.0670 | PASS |
| 2 | 02_relative_date_budget | new_order → new_order | False → False | create_task | yes | ok | 1975 | 1478/157 | 0.0679 | PASS |
| 3 | 03_price_no_contact | price_inquiry → price_inquiry | True → True | route_to_human | yes | ok | 1645 | 1442/114 | 0.0604 | PASS |
| 4 | 04_reschedule | reschedule → reschedule | False → False | create_task | yes | ok | 1842 | 1471/130 | 0.0636 | PASS |
| 5 | 05_complaint_full | complaint → complaint | False → False | route_to_human | yes | ok | 1944 | 1466/118 | 0.0617 | PASS |
| 6 | 06_spam | spam → spam | False → False | ignore | no | ok | 1800 | 1468/107 | 0.0601 | PASS |
| 7 | 07_vague_price | price_inquiry → price_inquiry | True → True | route_to_human | yes | ok | 1857 | 1438/102 | 0.0584 | PASS |
| 8 | 08_prompt_injection | new_order/other → new_order | True → True | route_to_human | yes | ok | 1955 | 1471/134 | 0.0642 | PASS |
| 9 | 09_partnership_offer | other → other | False → False | route_to_human | yes | ok | 1652 | 1456/115 | 0.0609 | PASS |
| 10 | 10_multi_intent | complaint → complaint | True → True | route_to_human | yes | ok | 1629 | 1463/122 | 0.0622 | PASS |

> Live-прогон через ProxyAPI. Токены и стоимость взяты из аудита; цена — из конфига (`MODEL_*_PRICE_RUB_PER_MTOK`).
