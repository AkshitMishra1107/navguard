"""Generate column contracts and the field mapping from one reviewed type registry."""

from pathlib import Path

import yaml

from navguard.warehouse import SCHEMA

ROOT = Path(__file__).resolve().parents[1]
STAGING = "run_id line_number scheme_code scheme_name_raw scheme_name_clean base_fund_name fund_house category_raw scheme_type category_group category plan_type option_type isin_payout_growth isin_reinvestment nav_raw nav_date_raw nav nav_date typed_valid fetched_at source_kind published".split()
SCHEME = "scheme_code scheme_name_raw scheme_name_clean base_fund_name fund_house category_raw category scheme_type plan_type option_type isin_payout_growth isin_reinvestment scheme_status".split()
RETURNS = "scheme_code scheme_name fund_house category base_fund_name plan_type as_of horizon_days observations period_return cagr rolling_1y_median rolling_1y_positive_share trust_score trust_band low_trust_share eligible confidence_note source_kind notice".split()
MODEL_COLUMNS = {
    "mart_direct_regular_gap": "base_fund_name fund_house category as_of horizon_days direct_code regular_code period_return_gap cagr_gap trust_score notice".split(),
    "stg_amfi_nav": STAGING,
    "dim_fund_house": ["fund_house"],
    "dim_category": "category_raw scheme_type category_group category".split(),
    "dim_date": "nav_date year_number month_number day_number".split(),
    "dim_scheme": SCHEME,
    "fct_nav_snapshot": "fact_key scheme_code nav_date run_id nav fetched_at fund_house category_raw source_kind published first_seen_at latest_seen_at".split(),
    "fct_nav_revision": "run_id scheme_code nav_date previous_nav revised_nav previous_run_id".split(),
    "mart_dq_scheme_trust": "run_id scheme_code trust_score trust_band rule_coverage dimension_coverage applicable_rules skipped_rules fetched_at source_kind".split(),
    "mart_dq_scorecard_daily": "run_id fetched_at source_kind status rows_loaded rows_rejected published passed_checks failed_checks skipped_checks trust_score rule_coverage".split(),
    "mart_source_change_log": "run_id change_type scheme_code before_value after_value".split(),
    "mart_fund_returns": RETURNS,
    "mart_fund_risk": "scheme_code as_of horizon_days annualized_volatility max_drawdown trust_score trust_band eligible confidence_note source_kind notice".split(),
    "mart_category_leaderboard": "scheme_code scheme_name category as_of horizon_days period_return cagr trust_score trust_band source_kind notice category_percentile".split(),
    "mart_incidents": "incident_key rule_id scope severity dimension status first_seen last_seen resolved_at occurrences root_cause".split(),
}
DECIMALS = {"nav", "previous_nav", "revised_nav"}
DATES = {"nav_date", "as_of"}
INTEGERS = {"typed_valid", "published", "eligible"}
BIGINTS = set(
    "line_number year_number month_number day_number applicable_rules skipped_rules rows_loaded rows_rejected passed_checks failed_checks skipped_checks horizon_days observations occurrences".split()
)
DOUBLES = set(
    "trust_score rule_coverage dimension_coverage period_return cagr rolling_1y_median rolling_1y_positive_share low_trust_share annualized_volatility max_drawdown category_percentile period_return_gap cagr_gap".split()
)
DESCRIPTIONS = {
    "scheme_code": "Source natural key for the scheme, retained as text without synthetic replacement.",
    "nav": "Observed NAV per unit as a four-decimal value; not an investment recommendation.",
    "nav_date": "Valuation date stated by the source; distinct from capture time.",
    "fetched_at": "UTC capture timestamp retained as ISO 8601 text for cross-engine portability.",
    "run_id": "Immutable capture identifier linking rows to raw file and pipeline evidence.",
    "typed_valid": "One when the row passes type checks and is the retained unique grain; zero otherwise.",
    "published": "Zero when a Critical control failure suppresses analytics for this capture.",
    "trust_score": "Weighted pass share of applicable quality controls on a 0 to 100 scale.",
    "trust_band": "High at 95 or above, Medium at 80 or above, Low otherwise; Unmeasured without evidence.",
    "rule_coverage": "Share of relevant rules with measured evidence; skipped checks are excluded from passes.",
    "dimension_coverage": "Share of the six quality dimensions with at least one measured rule.",
    "period_return": "Point-to-point NAV ratio minus one over the stated calendar-day horizon.",
    "cagr": "Annualized NAV growth using 365 calendar days, populated only beyond one year.",
    "annualized_volatility": "Sample standard deviation of valid daily returns multiplied by square root of 252.",
    "max_drawdown": "Minimum ratio of NAV to its prior running peak minus one.",
    "source_kind": "Provenance label distinguishing synthetic demonstration from live observations.",
    "notice": "Informational analytics notice excluding investment advice, taxes, exit loads and benchmarks.",
    "confidence_note": "History and trust limitations that determine ranking eligibility.",
    "eligible": "One only with complete horizon, acceptable gaps and at least Medium trust.",
}


def description(name):
    return DESCRIPTIONS.get(
        name,
        f"{name.replace('_', ' ').capitalize()} retained in the governed data product; see docs/source-to-target.md.",
    )


def datatype(name):
    return (
        "decimal(18,4)"
        if name in DECIMALS
        else "date"
        if name in DATES
        else "integer"
        if name in INTEGERS
        else "bigint"
        if name in BIGINTS
        else "double"
        if name in DOUBLES
        else "varchar"
    )


def generate():
    models = []
    for name, columns in MODEL_COLUMNS.items():
        definitions = []
        for column in columns:
            definition = {"name": column, "data_type": datatype(column), "description": description(column)}
            if column in ("scheme_code", "run_id", "fact_key"):
                definition["data_tests"] = ["not_null"]
            if (name, column) in {
                ("dim_scheme", "scheme_code"),
                ("dim_fund_house", "fund_house"),
                ("dim_category", "category_raw"),
                ("dim_date", "nav_date"),
                ("fct_nav_snapshot", "fact_key"),
                ("mart_incidents", "incident_key"),
                ("mart_dq_scorecard_daily", "run_id"),
            }:
                definition.setdefault("data_tests", []).append("unique")
            if column == "trust_band":
                definition.setdefault("data_tests", []).append(
                    {"accepted_values": {"arguments": {"values": ["High", "Medium", "Low", "Unmeasured"]}}}
                )
            if name == "fct_nav_snapshot" and column == "scheme_code":
                definition["data_tests"].append(
                    {"relationships": {"arguments": {"to": "ref('dim_scheme')", "field": "scheme_code"}}}
                )
            definitions.append(definition)
        models.append(
            {
                "name": name,
                "description": f"Governed {name.replace('_', ' ')}. Owned by Akshit Mishra. For information only, not investment advice.",
                "columns": definitions,
            }
        )
    target = ROOT / "dbt/models/schema.yml"
    target.write_text(
        yaml.safe_dump({"version": 2, "models": models}, sort_keys=False, width=110),
        encoding="utf-8", newline="\n"
    )
    sources = []
    for table, schema in SCHEMA.items():
        columns = [
            {"name": field.strip().split()[0], "description": description(field.strip().split()[0])}
            for field in schema.split(",")
        ]
        sources.append(
            {
                "name": table,
                "description": f"Private pipeline-managed {table}; Parquet export is the Athena source.",
                "columns": columns,
            }
        )
    source = {
        "version": 2,
        "sources": [
            {
                "name": "operations",
                "schema": "{{ env_var('NAVGUARD_ATHENA_RAW_SCHEMA', 'navguard_raw') if target.type == 'athena' else 'main' }}",
                "tables": sources,
            }
        ],
    }
    (ROOT / "dbt/models/sources.yml").write_text(
        yaml.safe_dump(source, sort_keys=False, width=110), encoding="utf-8", newline="\n"
    )
    lines = [
        "# Source-to-target mapping",
        "",
        "Raw values are retained; classifications are derived separately. The rulebook is the control registry.",
        "",
        "| Curated field | Source / transformation | Controls |",
        "|---|---|---|",
    ]
    special = {
        "scheme_name_clean": "scheme_name_raw; trim and collapse whitespace",
        "base_fund_name": "scheme_name_raw; remove plan/option tokens using reviewed parser conventions",
        "plan_type": "plan_raw when present, otherwise separate name inference",
        "option_type": "option_raw when present, otherwise separate name inference",
        "category": "category_raw; split scheme type, group and leaf",
        "nav": "nav_raw; finite Decimal, precision and range checks",
        "nav_date": "nav_date_raw; explicit English month parser",
        "fund_house": "Stateful fund-house heading; reset on every category boundary",
    }
    for column in STAGING:
        controls = (
            "R-VAL-01, R-VAL-08, R-ACC-01"
            if column == "nav"
            else "R-VAL-02, R-TIM-02"
            if column == "nav_date"
            else "R-CON-01, R-VAL-06, R-VAL-07"
            if column in {"plan_type", "option_type"}
            else "R-STR-03, R-CMP-01, R-CON-02"
        )
        lines.append(
            f"| `{column}` | {special.get(column, 'Preserved parser or capture field; linked by run_id and line_number')} | {controls} |"
        )
    (ROOT / "docs/source-to-target.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    generate()
