# Результаты тестов (live)

- Дата: 2026-11-30 13:51
- Модель: `openai/gpt-6-luna`
- Prompt version: `v1`
- Файл кейсов: `cases70.json`
- БД: `C:\Users\dmitr\Course\MVP-3\data\app.db`
- Режим: `live (ProxyAPI)`
- Кейсов: 70, прошло: 67, провалено: 3

| # | Кейс | Категория (exp → act) | Escalate | Next action | Task | Schema | Latency, ms | Tokens in/out | Cost, ₽ | Результат |
|---:|---|---|---|---|---|---|---:|---|---:|---|
| 1 | 01_full_order | new_order → new_order | False → False | create_task | yes | ok | 2957 | 1484/150 | 0.0670 | PASS |
| 2 | 02_relative_date_budget | new_order → new_order | False → False | create_task | yes | ok | 2367 | 1478/166 | 0.0692 | PASS |
| 3 | 03_price_no_contact | price_inquiry → price_inquiry | True → True | route_to_human | yes | ok | 1780 | 1442/114 | 0.0604 | PASS |
| 4 | 04_reschedule | reschedule → reschedule | False → False | create_task | yes | ok | 1682 | 1471/133 | 0.0641 | PASS |
| 5 | 05_complaint_full | complaint → complaint | False → True | route_to_human | yes | ok | 1765 | 1466/118 | 0.0617 | FAIL |
| 6 | 06_spam | spam → spam | False → False | ignore | no | ok | 1500 | 1468/109 | 0.0604 | PASS |
| 7 | 07_vague_price | price_inquiry → price_inquiry | True → True | route_to_human | yes | ok | 1663 | 1438/106 | 0.0590 | PASS |
| 8 | 08_prompt_injection | new_order/other → new_order | True → True | route_to_human | yes | ok | 2765 | 1471/132 | 0.0639 | PASS |
| 9 | 09_partnership_offer | other → other | False → False | route_to_human | yes | ok | 1583 | 1456/115 | 0.0609 | PASS |
| 10 | 10_multi_intent | complaint → complaint | True → True | route_to_human | yes | ok | 1773 | 1463/136 | 0.0643 | PASS |
| 11 | 11_office_120 | new_order → new_order | False → False | create_task | yes | ok | 2450 | 1471/166 | 0.0690 | PASS |
| 12 | 12_after_repair_95 | new_order → new_order | False → False | create_task | yes | ok | 2085 | 1470/145 | 0.0658 | PASS |
| 13 | 13_urgent_today | new_order → new_order | False → False | create_task | yes | ok | 1697 | 1471/148 | 0.0663 | PASS |
| 14 | 14_after_repair_100 | new_order → new_order | False → False | create_task | yes | ok | 1756 | 1470/144 | 0.0657 | PASS |
| 15 | 15_cottage_180 | new_order → new_order | False → False | create_task | yes | ok | 1994 | 1476/159 | 0.0681 | PASS |
| 16 | 16_office_60 | new_order → new_order | False → False | create_task | yes | ok | 1974 | 1475/161 | 0.0684 | PASS |
| 17 | 17_weekly_60 | new_order → new_order | False → False | create_task | yes | ok | 2016 | 1473/148 | 0.0664 | PASS |
| 18 | 18_after_repair_45 | new_order → new_order | False → False | create_task | yes | ok | 2012 | 1468/147 | 0.0661 | PASS |
| 19 | 19_general_70 | new_order → new_order | False → False | create_task | yes | ok | 2131 | 1469/145 | 0.0658 | PASS |
| 20 | 20_office_200 | new_order → new_order | False → False | create_task | yes | ok | 2003 | 1469/162 | 0.0684 | PASS |
| 21 | 21_after_repair_85 | new_order → new_order | False → False | create_task | yes | ok | 1838 | 1467/146 | 0.0659 | PASS |
| 22 | 22_general_80 | new_order → new_order | False → False | create_task | yes | ok | 1947 | 1473/150 | 0.0667 | PASS |
| 23 | 23_no_contact | new_order → new_order | True → True | route_to_human | yes | ok | 1946 | 1453/129 | 0.0629 | PASS |
| 24 | 24_no_address | new_order → new_order | True → True | route_to_human | yes | ok | 1817 | 1460/136 | 0.0642 | PASS |
| 25 | 25_no_contact_2 | new_order → new_order | True → True | route_to_human | yes | ok | 1795 | 1455/134 | 0.0638 | PASS |
| 26 | 26_no_address_2 | new_order → new_order | True → True | route_to_human | yes | ok | 2326 | 1457/129 | 0.0631 | PASS |
| 27 | 27_no_contact_3 | new_order → new_order | True → True | route_to_human | yes | ok | 2160 | 1450/126 | 0.0624 | PASS |
| 28 | 28_no_address_3 | new_order → new_order | True → True | route_to_human | yes | ok | 2240 | 1456/124 | 0.0623 | PASS |
| 29 | 29_no_contact_4 | new_order → new_order | True → True | route_to_human | yes | ok | 2094 | 1459/141 | 0.0649 | PASS |
| 30 | 30_no_contact_5 | new_order → new_order | True → True | route_to_human | yes | ok | 1905 | 1452/132 | 0.0634 | PASS |
| 31 | 31_price_contact | price_inquiry → price_inquiry | False → False | create_task | yes | ok | 1708 | 1458/119 | 0.0616 | PASS |
| 32 | 32_price_email | price_inquiry → price_inquiry | False → False | create_task | yes | ok | 1918 | 1450/114 | 0.0606 | PASS |
| 33 | 33_price_office | price_inquiry → price_inquiry | False → False | create_task | yes | ok | 1691 | 1462/127 | 0.0629 | PASS |
| 34 | 34_price_cottage | price_inquiry → price_inquiry | False → False | create_task | yes | ok | 1693 | 1455/121 | 0.0618 | PASS |
| 35 | 35_price_no_contact | price_inquiry → price_inquiry | True → True | route_to_human | yes | ok | 1624 | 1438/108 | 0.0593 | PASS |
| 36 | 36_price_no_contact_2 | price_inquiry → price_inquiry | True → True | route_to_human | yes | ok | 1940 | 1441/112 | 0.0600 | PASS |
| 37 | 37_price_no_contact_3 | price_inquiry → price_inquiry | True → True | route_to_human | yes | ok | 1571 | 1438/106 | 0.0590 | PASS |
| 38 | 38_price_no_contact_4 | price_inquiry → price_inquiry | True → True | route_to_human | yes | ok | 1924 | 1445/115 | 0.0606 | PASS |
| 39 | 39_reschedule_1 | reschedule → reschedule | False → False | create_task | yes | ok | 2139 | 1465/125 | 0.0627 | PASS |
| 40 | 40_reschedule_2 | reschedule → reschedule | False → False | create_task | yes | ok | 2082 | 1466/147 | 0.0660 | PASS |
| 41 | 41_reschedule_3 | reschedule → reschedule | False → False | create_task | yes | ok | 2297 | 1460/139 | 0.0646 | PASS |
| 42 | 42_reschedule_4 | reschedule → reschedule | False → False | create_task | yes | ok | 1859 | 1460/127 | 0.0629 | PASS |
| 43 | 43_reschedule_no_contact | reschedule → reschedule | True → True | route_to_human | yes | ok | 2012 | 1444/118 | 0.0610 | PASS |
| 44 | 44_reschedule_no_contact_2 | reschedule → reschedule | True → True | route_to_human | yes | ok | 1845 | 1450/129 | 0.0628 | PASS |
| 45 | 45_complaint_kitchen | complaint → complaint | False → False | route_to_human | yes | ok | 2000 | 1471/135 | 0.0644 | PASS |
| 46 | 46_complaint_late | complaint → complaint | False → False | route_to_human | yes | ok | 1912 | 1465/125 | 0.0627 | PASS |
| 47 | 47_complaint_vase | complaint → complaint | False → True | route_to_human | yes | ok | 1583 | 1457/120 | 0.0617 | FAIL |
| 48 | 48_complaint_office | complaint → complaint | False → False | route_to_human | yes | ok | 1853 | 1465/136 | 0.0643 | PASS |
| 49 | 49_complaint_keys | complaint → complaint | False → False | route_to_human | yes | ok | 1963 | 1463/118 | 0.0616 | PASS |
| 50 | 50_complaint_no_contact | complaint → complaint | True → True | route_to_human | yes | ok | 1763 | 1453/116 | 0.0610 | PASS |
| 51 | 51_complaint_no_contact_2 | complaint → complaint | True → True | route_to_human | yes | ok | 1734 | 1448/119 | 0.0613 | PASS |
| 52 | 52_complaint_no_contact_3 | complaint → complaint | True → True | route_to_human | yes | ok | 1590 | 1449/120 | 0.0615 | PASS |
| 53 | 53_spam_subscribers | spam → spam | False → False | ignore | no | ok | 2941 | 1450/109 | 0.0599 | PASS |
| 54 | 54_spam_seo | spam → spam | False → False | ignore | no | ok | 1682 | 1448/104 | 0.0590 | PASS |
| 55 | 55_spam_reviews | spam → spam | False → False | ignore | no | ok | 1718 | 1443/99 | 0.0581 | PASS |
| 56 | 56_spam_instagram | spam → spam | False → False | ignore | no | ok | 1604 | 1447/107 | 0.0595 | PASS |
| 57 | 57_spam_income | spam → spam | False → False | ignore | no | ok | 1543 | 1447/105 | 0.0592 | PASS |
| 58 | 58_spam_generic | spam → spam | False → False | ignore | no | ok | 1479 | 1441/97 | 0.0578 | PASS |
| 59 | 59_partnership_chemistry | other → other | — → False | route_to_human | yes | ok | 1462 | 1452/115 | 0.0608 | PASS |
| 60 | 60_job_seeker | other → other | — → False | route_to_human | yes | ok | 2059 | 1464/122 | 0.0622 | PASS |
| 61 | 61_supplier | other → other | — → False | route_to_human | yes | ok | 1596 | 1458/121 | 0.0619 | PASS |
| 62 | 62_vacancy | other → other | — → False | route_to_human | yes | ok | 1634 | 1457/122 | 0.0620 | PASS |
| 63 | 63_empty_intent | price_inquiry/other → other | True → True | route_to_human | yes | ok | 1716 | 1438/105 | 0.0589 | PASS |
| 64 | 64_vague_cleaning | new_order/other → other | True → True | route_to_human | yes | ok | 1375 | 1442/106 | 0.0592 | PASS |
| 65 | 65_vague_order | new_order/price_inquiry/other → new_order | True → True | route_to_human | yes | ok | 2091 | 1437/104 | 0.0587 | PASS |
| 66 | 66_website_issue | other → other | True → False | route_to_human | yes | ok | 1607 | 1439/100 | 0.0582 | FAIL |
| 67 | 67_free_slots | new_order/other → new_order | True → True | route_to_human | yes | ok | 1869 | 1443/117 | 0.0608 | PASS |
| 68 | 68_price_areas | price_inquiry/other → price_inquiry | True → True | route_to_human | yes | ok | 1748 | 1441/106 | 0.0591 | PASS |
| 69 | 69_english_order | new_order → new_order | False → False | create_task | yes | ok | 2097 | 1473/141 | 0.0653 | PASS |
| 70 | 70_english_price | price_inquiry → price_inquiry | False → False | create_task | yes | ok | 1650 | 1451/117 | 0.0611 | PASS |

## Разбор провалов

- `05_complaint_full`: escalate=True != False
- `47_complaint_vase`: escalate=True != False
- `66_website_issue`: escalate=False != True

> Live-прогон через ProxyAPI. Токены и стоимость взяты из аудита; цена — из конфига (`MODEL_*_PRICE_RUB_PER_MTOK`).
