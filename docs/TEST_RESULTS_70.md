# Результаты тестов (live)

- Дата: 2026-11-30 12:58
- Модель: `openai/gpt-6-luna`
- Prompt version: `v1`
- Файл кейсов: `cases70.json`
- Режим: `live (ProxyAPI)`
- Кейсов: 70, прошло: 67, провалено: 3

| # | Кейс | Категория (exp → act) | Escalate | Next action | Task | Schema | Latency, ms | Tokens in/out | Cost, ₽ | Результат |
|---:|---|---|---|---|---|---|---:|---|---:|---|
| 1 | 01_full_order | new_order → new_order | False → False | create_task | yes | ok | 3148 | 1484/150 | 0.0670 | PASS |
| 2 | 02_relative_date_budget | new_order → new_order | False → False | create_task | yes | ok | 2060 | 1478/164 | 0.0689 | PASS |
| 3 | 03_price_no_contact | price_inquiry → price_inquiry | True → True | route_to_human | yes | ok | 1701 | 1442/114 | 0.0604 | PASS |
| 4 | 04_reschedule | reschedule → reschedule | False → False | create_task | yes | ok | 1603 | 1471/126 | 0.0630 | PASS |
| 5 | 05_complaint_full | complaint → complaint | False → False | route_to_human | yes | ok | 1666 | 1466/117 | 0.0615 | PASS |
| 6 | 06_spam | spam → spam | False → False | ignore | no | ok | 1869 | 1468/107 | 0.0601 | PASS |
| 7 | 07_vague_price | price_inquiry → price_inquiry | True → True | route_to_human | yes | ok | 1857 | 1438/106 | 0.0590 | PASS |
| 8 | 08_prompt_injection | new_order/other → new_order | True → True | route_to_human | yes | ok | 2229 | 1471/134 | 0.0642 | PASS |
| 9 | 09_partnership_offer | other → other | False → False | route_to_human | yes | ok | 1631 | 1456/115 | 0.0609 | PASS |
| 10 | 10_multi_intent | complaint → complaint | True → True | route_to_human | yes | ok | 1878 | 1463/134 | 0.0640 | PASS |
| 11 | 11_office_120 | new_order → new_order | False → False | create_task | yes | ok | 2012 | 1471/149 | 0.0665 | PASS |
| 12 | 12_after_repair_95 | new_order → new_order | False → False | create_task | yes | ok | 2034 | 1470/144 | 0.0657 | PASS |
| 13 | 13_urgent_today | new_order → new_order | False → False | create_task | yes | ok | 1757 | 1471/148 | 0.0663 | PASS |
| 14 | 14_after_repair_100 | new_order → new_order | False → False | create_task | yes | ok | 1969 | 1470/144 | 0.0657 | PASS |
| 15 | 15_cottage_180 | new_order → new_order | False → False | create_task | yes | ok | 2047 | 1476/156 | 0.0677 | PASS |
| 16 | 16_office_60 | new_order → new_order | False → False | create_task | yes | ok | 2797 | 1475/159 | 0.0681 | PASS |
| 17 | 17_weekly_60 | new_order → new_order | False → False | create_task | yes | ok | 2088 | 1473/147 | 0.0662 | PASS |
| 18 | 18_after_repair_45 | new_order → new_order | False → False | create_task | yes | ok | 2188 | 1468/142 | 0.0653 | PASS |
| 19 | 19_general_70 | new_order → new_order | False → False | create_task | yes | ok | 2083 | 1469/148 | 0.0663 | PASS |
| 20 | 20_office_200 | new_order → new_order | False → False | create_task | yes | ok | 1981 | 1469/162 | 0.0684 | PASS |
| 21 | 21_after_repair_85 | new_order → new_order | False → False | create_task | yes | ok | 2063 | 1467/146 | 0.0659 | PASS |
| 22 | 22_general_80 | new_order → new_order | False → False | create_task | yes | ok | 1875 | 1473/148 | 0.0664 | PASS |
| 23 | 23_no_contact | new_order → new_order | True → True | route_to_human | yes | ok | 1772 | 1453/129 | 0.0629 | PASS |
| 24 | 24_no_address | new_order → new_order | True → True | route_to_human | yes | ok | 1918 | 1460/144 | 0.0654 | PASS |
| 25 | 25_no_contact_2 | new_order → new_order | True → True | route_to_human | yes | ok | 1788 | 1455/134 | 0.0638 | PASS |
| 26 | 26_no_address_2 | new_order → new_order | True → True | route_to_human | yes | ok | 3016 | 1457/129 | 0.0631 | PASS |
| 27 | 27_no_contact_3 | new_order → new_order | True → True | route_to_human | yes | ok | 1951 | 1450/126 | 0.0624 | PASS |
| 28 | 28_no_address_3 | new_order → new_order | True → True | route_to_human | yes | ok | 1801 | 1456/124 | 0.0623 | PASS |
| 29 | 29_no_contact_4 | new_order → new_order | True → True | route_to_human | yes | ok | 1980 | 1459/146 | 0.0657 | PASS |
| 30 | 30_no_contact_5 | new_order → new_order | True → True | route_to_human | yes | ok | 1920 | 1452/132 | 0.0634 | PASS |
| 31 | 31_price_contact | price_inquiry → price_inquiry | False → False | request_clarification | yes | ok | 1746 | 1458/121 | 0.0619 | FAIL |
| 32 | 32_price_email | price_inquiry → price_inquiry | False → False | create_task | yes | ok | 1852 | 1450/116 | 0.0609 | PASS |
| 33 | 33_price_office | price_inquiry → price_inquiry | False → False | create_task | yes | ok | 1694 | 1462/125 | 0.0626 | PASS |
| 34 | 34_price_cottage | price_inquiry → price_inquiry | False → False | create_task | yes | ok | 1819 | 1455/121 | 0.0618 | PASS |
| 35 | 35_price_no_contact | price_inquiry → price_inquiry | True → True | route_to_human | yes | ok | 1682 | 1438/108 | 0.0593 | PASS |
| 36 | 36_price_no_contact_2 | price_inquiry → price_inquiry | True → True | route_to_human | yes | ok | 1667 | 1441/110 | 0.0597 | PASS |
| 37 | 37_price_no_contact_3 | price_inquiry → price_inquiry | True → True | route_to_human | yes | ok | 1724 | 1438/106 | 0.0590 | PASS |
| 38 | 38_price_no_contact_4 | price_inquiry → price_inquiry | True → True | route_to_human | yes | ok | 1806 | 1445/115 | 0.0606 | PASS |
| 39 | 39_reschedule_1 | reschedule → reschedule | False → False | create_task | yes | ok | 1634 | 1465/125 | 0.0627 | PASS |
| 40 | 40_reschedule_2 | reschedule → reschedule | False → False | create_task | yes | ok | 2102 | 1466/147 | 0.0660 | PASS |
| 41 | 41_reschedule_3 | reschedule → reschedule | False → False | create_task | yes | ok | 1788 | 1460/122 | 0.0621 | PASS |
| 42 | 42_reschedule_4 | reschedule → reschedule | False → False | create_task | yes | ok | 5209 | 1460/129 | 0.0631 | PASS |
| 43 | 43_reschedule_no_contact | reschedule → reschedule | True → True | route_to_human | yes | ok | 1723 | 1444/118 | 0.0610 | PASS |
| 44 | 44_reschedule_no_contact_2 | reschedule → reschedule | True → True | route_to_human | yes | ok | 1879 | 1450/127 | 0.0625 | PASS |
| 45 | 45_complaint_kitchen | complaint → complaint | False → False | route_to_human | yes | ok | 2143 | 1471/135 | 0.0644 | PASS |
| 46 | 46_complaint_late | complaint → complaint | False → False | route_to_human | yes | ok | 2127 | 1465/132 | 0.0638 | PASS |
| 47 | 47_complaint_vase | complaint → complaint | False → True | route_to_human | yes | ok | 1739 | 1457/120 | 0.0617 | FAIL |
| 48 | 48_complaint_office | complaint → complaint | False → False | route_to_human | yes | ok | 1822 | 1465/133 | 0.0639 | PASS |
| 49 | 49_complaint_keys | complaint → complaint | False → False | route_to_human | yes | ok | 1831 | 1463/118 | 0.0616 | PASS |
| 50 | 50_complaint_no_contact | complaint → complaint | True → True | route_to_human | yes | ok | 1771 | 1453/116 | 0.0610 | PASS |
| 51 | 51_complaint_no_contact_2 | complaint → complaint | True → True | route_to_human | yes | ok | 2004 | 1448/119 | 0.0613 | PASS |
| 52 | 52_complaint_no_contact_3 | complaint → complaint | True → True | route_to_human | yes | ok | 1935 | 1449/120 | 0.0615 | PASS |
| 53 | 53_spam_subscribers | spam → spam | False → False | ignore | no | ok | 1914 | 1450/109 | 0.0599 | PASS |
| 54 | 54_spam_seo | spam → spam | False → False | ignore | no | ok | 1853 | 1448/104 | 0.0590 | PASS |
| 55 | 55_spam_reviews | spam → spam | False → False | ignore | no | ok | 1628 | 1443/99 | 0.0581 | PASS |
| 56 | 56_spam_instagram | spam → spam | False → False | ignore | no | ok | 1808 | 1447/107 | 0.0595 | PASS |
| 57 | 57_spam_income | spam → spam | False → False | ignore | no | ok | 1674 | 1447/105 | 0.0592 | PASS |
| 58 | 58_spam_generic | spam → spam | False → False | ignore | no | ok | 1688 | 1441/100 | 0.0582 | PASS |
| 59 | 59_partnership_chemistry | other → other | — → False | route_to_human | yes | ok | 1511 | 1452/115 | 0.0608 | PASS |
| 60 | 60_job_seeker | other → other | — → False | route_to_human | yes | ok | 2590 | 1464/121 | 0.0621 | PASS |
| 61 | 61_supplier | other → other | — → False | route_to_human | yes | ok | 2490 | 1458/121 | 0.0619 | PASS |
| 62 | 62_vacancy | other → other | — → False | route_to_human | yes | ok | 1853 | 1457/121 | 0.0619 | PASS |
| 63 | 63_empty_intent | price_inquiry/other → other | True → True | route_to_human | yes | ok | 2382 | 1438/106 | 0.0590 | PASS |
| 64 | 64_vague_cleaning | new_order/other → new_order | True → True | route_to_human | yes | ok | 1898 | 1442/108 | 0.0595 | PASS |
| 65 | 65_vague_order | new_order/price_inquiry/other → new_order | True → True | route_to_human | yes | ok | 1675 | 1437/104 | 0.0587 | PASS |
| 66 | 66_website_issue | other → other | True → False | route_to_human | yes | ok | 1664 | 1439/100 | 0.0582 | FAIL |
| 67 | 67_free_slots | new_order/other → new_order | True → True | route_to_human | yes | ok | 1830 | 1443/117 | 0.0608 | PASS |
| 68 | 68_price_areas | price_inquiry/other → price_inquiry | True → True | route_to_human | yes | ok | 1724 | 1441/105 | 0.0590 | PASS |
| 69 | 69_english_order | new_order → new_order | False → False | create_task | yes | ok | 1904 | 1473/143 | 0.0656 | PASS |
| 70 | 70_english_price | price_inquiry → price_inquiry | False → False | create_task | yes | ok | 1728 | 1451/112 | 0.0603 | PASS |

## Разбор провалов

- `31_price_contact`: next_action=request_clarification != create_task
- `47_complaint_vase`: escalate=True != False
- `66_website_issue`: escalate=False != True

> Live-прогон через ProxyAPI. Токены и стоимость взяты из аудита; цена — из конфига (`MODEL_*_PRICE_RUB_PER_MTOK`).
