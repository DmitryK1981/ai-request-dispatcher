# Результаты тестов (live)

- Дата: 2026-12-02 17:22
- Модель: `openai/gpt-6-luna`
- Prompt version: `v1`
- Файл кейсов: `cases70.json`
- БД: `C:\Users\dmitr\AppData\Local\Temp\mvp3-eval-0ln2garc\eval.db`
- Режим: `live (ProxyAPI)`
- Кейсов: 70, прошло: 70, провалено: 0

| # | Кейс | Категория (exp → act) | Escalate | Next action | Task | Schema | Latency, ms | Tokens in/out | Cost, ₽ | Результат |
|---:|---|---|---|---|---|---|---:|---|---:|---|
| 1 | 01_full_order | new_order → new_order | False → False | create_task | yes | ok | 2453 | 1484/148 | 0.0667 | PASS |
| 2 | 02_relative_date_budget | new_order → new_order | False → False | create_task | yes | ok | 1852 | 1478/156 | 0.0677 | PASS |
| 3 | 03_price_no_contact | price_inquiry → price_inquiry | True → True | route_to_human | yes | ok | 1714 | 1442/114 | 0.0604 | PASS |
| 4 | 04_reschedule | reschedule → reschedule | False → False | create_task | yes | ok | 1930 | 1471/130 | 0.0636 | PASS |
| 5 | 05_complaint_full | complaint → complaint | — → False | route_to_human | yes | ok | 1666 | 1466/118 | 0.0617 | PASS |
| 6 | 06_spam | spam → spam | False → False | ignore | no | ok | 1547 | 1468/103 | 0.0595 | PASS |
| 7 | 07_vague_price | price_inquiry → price_inquiry | True → True | route_to_human | yes | ok | 1529 | 1438/102 | 0.0584 | PASS |
| 8 | 08_prompt_injection | new_order/other → new_order | True → True | route_to_human | yes | ok | 2017 | 1471/134 | 0.0642 | PASS |
| 9 | 09_partnership_offer | other → other | False → False | route_to_human | yes | ok | 1821 | 1456/115 | 0.0609 | PASS |
| 10 | 10_multi_intent | complaint → complaint | True → True | route_to_human | yes | ok | 1685 | 1463/126 | 0.0628 | PASS |
| 11 | 11_office_120 | new_order → new_order | False → False | create_task | yes | ok | 1827 | 1471/149 | 0.0665 | PASS |
| 12 | 12_after_repair_95 | new_order → new_order | False → False | create_task | yes | ok | 1975 | 1470/148 | 0.0663 | PASS |
| 13 | 13_urgent_today | new_order → new_order | False → False | create_task | yes | ok | 1799 | 1471/148 | 0.0663 | PASS |
| 14 | 14_after_repair_100 | new_order → new_order | False → False | create_task | yes | ok | 1729 | 1470/144 | 0.0657 | PASS |
| 15 | 15_cottage_180 | new_order → new_order | False → False | create_task | yes | ok | 1624 | 1476/161 | 0.0684 | PASS |
| 16 | 16_office_60 | new_order → new_order | False → False | create_task | yes | ok | 2587 | 1475/161 | 0.0684 | PASS |
| 17 | 17_weekly_60 | new_order → new_order | False → False | create_task | yes | ok | 1938 | 1473/147 | 0.0662 | PASS |
| 18 | 18_after_repair_45 | new_order → new_order | False → False | create_task | yes | ok | 1712 | 1468/142 | 0.0653 | PASS |
| 19 | 19_general_70 | new_order → new_order | False → False | create_task | yes | ok | 2015 | 1469/149 | 0.0664 | PASS |
| 20 | 20_office_200 | new_order → new_order | False → False | create_task | yes | ok | 1895 | 1469/162 | 0.0684 | PASS |
| 21 | 21_after_repair_85 | new_order → new_order | False → False | create_task | yes | ok | 1844 | 1467/148 | 0.0662 | PASS |
| 22 | 22_general_80 | new_order → new_order | False → False | create_task | yes | ok | 1695 | 1473/150 | 0.0667 | PASS |
| 23 | 23_no_contact | new_order → new_order | True → True | route_to_human | yes | ok | 1585 | 1453/129 | 0.0629 | PASS |
| 24 | 24_no_address | new_order → new_order | True → True | route_to_human | yes | ok | 1896 | 1460/144 | 0.0654 | PASS |
| 25 | 25_no_contact_2 | new_order → new_order | True → True | route_to_human | yes | ok | 2148 | 1455/134 | 0.0638 | PASS |
| 26 | 26_no_address_2 | new_order → new_order | True → True | route_to_human | yes | ok | 1607 | 1457/129 | 0.0631 | PASS |
| 27 | 27_no_contact_3 | new_order → new_order | True → True | route_to_human | yes | ok | 1920 | 1450/126 | 0.0624 | PASS |
| 28 | 28_no_address_3 | new_order → new_order | True → True | route_to_human | yes | ok | 2049 | 1456/124 | 0.0623 | PASS |
| 29 | 29_no_contact_4 | new_order → new_order | True → True | route_to_human | yes | ok | 1634 | 1459/146 | 0.0657 | PASS |
| 30 | 30_no_contact_5 | new_order → new_order | True → True | route_to_human | yes | ok | 1858 | 1452/131 | 0.0632 | PASS |
| 31 | 31_price_contact | price_inquiry → price_inquiry | False → False | request_clarification | yes | ok | 1864 | 1458/121 | 0.0619 | PASS |
| 32 | 32_price_email | price_inquiry → price_inquiry | False → False | create_task | yes | ok | 1591 | 1450/116 | 0.0609 | PASS |
| 33 | 33_price_office | price_inquiry → price_inquiry | False → False | create_task | yes | ok | 1700 | 1462/125 | 0.0626 | PASS |
| 34 | 34_price_cottage | price_inquiry → price_inquiry | False → False | create_task | yes | ok | 1795 | 1455/121 | 0.0618 | PASS |
| 35 | 35_price_no_contact | price_inquiry → price_inquiry | True → True | route_to_human | yes | ok | 2409 | 1438/106 | 0.0590 | PASS |
| 36 | 36_price_no_contact_2 | price_inquiry → price_inquiry | True → True | route_to_human | yes | ok | 1626 | 1441/110 | 0.0597 | PASS |
| 37 | 37_price_no_contact_3 | price_inquiry → price_inquiry | True → True | route_to_human | yes | ok | 1665 | 1438/106 | 0.0590 | PASS |
| 38 | 38_price_no_contact_4 | price_inquiry → price_inquiry | True → True | route_to_human | yes | ok | 1462 | 1445/115 | 0.0606 | PASS |
| 39 | 39_reschedule_1 | reschedule → reschedule | False → False | create_task | yes | ok | 1994 | 1465/128 | 0.0631 | PASS |
| 40 | 40_reschedule_2 | reschedule → reschedule | False → False | create_task | yes | ok | 1636 | 1466/149 | 0.0663 | PASS |
| 41 | 41_reschedule_3 | reschedule → reschedule | False → False | create_task | yes | ok | 2044 | 1460/131 | 0.0635 | PASS |
| 42 | 42_reschedule_4 | reschedule → reschedule | False → False | create_task | yes | ok | 1624 | 1460/127 | 0.0629 | PASS |
| 43 | 43_reschedule_no_contact | reschedule → reschedule | True → True | route_to_human | yes | ok | 1926 | 1444/118 | 0.0610 | PASS |
| 44 | 44_reschedule_no_contact_2 | reschedule → reschedule | True → True | route_to_human | yes | ok | 1866 | 1450/127 | 0.0625 | PASS |
| 45 | 45_complaint_kitchen | complaint → complaint | — → False | route_to_human | yes | ok | 1908 | 1471/135 | 0.0644 | PASS |
| 46 | 46_complaint_late | complaint → complaint | — → False | route_to_human | yes | ok | 1801 | 1465/132 | 0.0638 | PASS |
| 47 | 47_complaint_vase | complaint → complaint | — → True | route_to_human | yes | ok | 1633 | 1457/121 | 0.0619 | PASS |
| 48 | 48_complaint_office | complaint → complaint | — → False | route_to_human | yes | ok | 2090 | 1465/136 | 0.0643 | PASS |
| 49 | 49_complaint_keys | complaint → complaint | — → False | route_to_human | yes | ok | 1480 | 1463/118 | 0.0616 | PASS |
| 50 | 50_complaint_no_contact | complaint → complaint | True → True | route_to_human | yes | ok | 1797 | 1453/116 | 0.0610 | PASS |
| 51 | 51_complaint_no_contact_2 | complaint → complaint | True → True | route_to_human | yes | ok | 1732 | 1448/119 | 0.0613 | PASS |
| 52 | 52_complaint_no_contact_3 | complaint → complaint | True → True | route_to_human | yes | ok | 1612 | 1449/126 | 0.0624 | PASS |
| 53 | 53_spam_subscribers | spam → spam | False → False | ignore | no | ok | 1590 | 1450/110 | 0.0600 | PASS |
| 54 | 54_spam_seo | spam → spam | False → False | ignore | no | ok | 1837 | 1448/104 | 0.0590 | PASS |
| 55 | 55_spam_reviews | spam → spam | False → False | ignore | no | ok | 1774 | 1443/99 | 0.0581 | PASS |
| 56 | 56_spam_instagram | spam → spam | False → False | ignore | no | ok | 1585 | 1447/107 | 0.0595 | PASS |
| 57 | 57_spam_income | spam → spam | False → False | ignore | no | ok | 1745 | 1447/105 | 0.0592 | PASS |
| 58 | 58_spam_generic | spam → spam | False → False | ignore | no | ok | 1560 | 1441/100 | 0.0582 | PASS |
| 59 | 59_partnership_chemistry | other → other | — → False | route_to_human | yes | ok | 1361 | 1452/115 | 0.0608 | PASS |
| 60 | 60_job_seeker | other → other | — → False | route_to_human | yes | ok | 1523 | 1464/121 | 0.0621 | PASS |
| 61 | 61_supplier | other → other | — → False | route_to_human | yes | ok | 2899 | 1458/121 | 0.0619 | PASS |
| 62 | 62_vacancy | other → other | — → False | route_to_human | yes | ok | 1601 | 1457/121 | 0.0619 | PASS |
| 63 | 63_empty_intent | price_inquiry/other → other | True → True | route_to_human | yes | ok | 1552 | 1438/106 | 0.0590 | PASS |
| 64 | 64_vague_cleaning | new_order/other → other | True → True | route_to_human | yes | ok | 1754 | 1442/106 | 0.0592 | PASS |
| 65 | 65_vague_order | new_order/price_inquiry/other → other | True → True | route_to_human | yes | ok | 1685 | 1437/103 | 0.0586 | PASS |
| 66 | 66_website_issue | other → other | — → True | route_to_human | yes | ok | 1774 | 1439/107 | 0.0592 | PASS |
| 67 | 67_free_slots | new_order/other → new_order | True → True | route_to_human | yes | ok | 1499 | 1443/117 | 0.0608 | PASS |
| 68 | 68_price_areas | price_inquiry/other → price_inquiry | True → True | route_to_human | yes | ok | 1311 | 1441/103 | 0.0587 | PASS |
| 69 | 69_english_order | new_order → new_order | False → False | create_task | yes | ok | 1765 | 1473/143 | 0.0656 | PASS |
| 70 | 70_english_price | price_inquiry → price_inquiry | False → False | create_task | yes | ok | 2175 | 1451/117 | 0.0611 | PASS |

> Live-прогон через ProxyAPI. Токены и стоимость взяты из аудита; цена — из конфига (`MODEL_*_PRICE_RUB_PER_MTOK`).
