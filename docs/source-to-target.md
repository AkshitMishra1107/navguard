# Source-to-target mapping

Raw values are retained; classifications are derived separately. The rulebook is the control registry.

| Curated field | Source / transformation | Controls |
|---|---|---|
| `run_id` | Preserved parser or capture field; linked by run_id and line_number | R-STR-03, R-CMP-01, R-CON-02 |
| `line_number` | Preserved parser or capture field; linked by run_id and line_number | R-STR-03, R-CMP-01, R-CON-02 |
| `scheme_code` | Preserved parser or capture field; linked by run_id and line_number | R-STR-03, R-CMP-01, R-CON-02 |
| `scheme_name_raw` | Preserved parser or capture field; linked by run_id and line_number | R-STR-03, R-CMP-01, R-CON-02 |
| `scheme_name_clean` | scheme_name_raw; trim and collapse whitespace | R-STR-03, R-CMP-01, R-CON-02 |
| `base_fund_name` | scheme_name_raw; remove plan/option tokens using reviewed parser conventions | R-STR-03, R-CMP-01, R-CON-02 |
| `fund_house` | Stateful fund-house heading; reset on every category boundary | R-STR-03, R-CMP-01, R-CON-02 |
| `category_raw` | Preserved parser or capture field; linked by run_id and line_number | R-STR-03, R-CMP-01, R-CON-02 |
| `scheme_type` | Preserved parser or capture field; linked by run_id and line_number | R-STR-03, R-CMP-01, R-CON-02 |
| `category_group` | Preserved parser or capture field; linked by run_id and line_number | R-STR-03, R-CMP-01, R-CON-02 |
| `category` | category_raw; split scheme type, group and leaf | R-STR-03, R-CMP-01, R-CON-02 |
| `plan_type` | plan_raw when present, otherwise separate name inference | R-CON-01, R-VAL-06, R-VAL-07 |
| `option_type` | option_raw when present, otherwise separate name inference | R-CON-01, R-VAL-06, R-VAL-07 |
| `isin_payout_growth` | Preserved parser or capture field; linked by run_id and line_number | R-STR-03, R-CMP-01, R-CON-02 |
| `isin_reinvestment` | Preserved parser or capture field; linked by run_id and line_number | R-STR-03, R-CMP-01, R-CON-02 |
| `nav_raw` | Preserved parser or capture field; linked by run_id and line_number | R-STR-03, R-CMP-01, R-CON-02 |
| `nav_date_raw` | Preserved parser or capture field; linked by run_id and line_number | R-STR-03, R-CMP-01, R-CON-02 |
| `nav` | nav_raw; finite Decimal, precision and range checks | R-VAL-01, R-VAL-08, R-ACC-01 |
| `nav_date` | nav_date_raw; explicit English month parser | R-VAL-02, R-TIM-02 |
| `typed_valid` | Preserved parser or capture field; linked by run_id and line_number | R-STR-03, R-CMP-01, R-CON-02 |
| `fetched_at` | Preserved parser or capture field; linked by run_id and line_number | R-STR-03, R-CMP-01, R-CON-02 |
| `source_kind` | Preserved parser or capture field; linked by run_id and line_number | R-STR-03, R-CMP-01, R-CON-02 |
| `published` | Preserved parser or capture field; linked by run_id and line_number | R-STR-03, R-CMP-01, R-CON-02 |
