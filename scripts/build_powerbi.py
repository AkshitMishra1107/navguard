"""Generate a portable five-page PBIP with embedded, fictional demo tables.

The PBIR/TMSL source is reviewable in Git. Native Power BI opening, refresh,
screenshots and PDF export remain separate acceptance checks.
"""

import json
from pathlib import Path

from navguard.catalog import build_bundle
from navguard.config import NOTICE, ROOT, rules
from navguard.warehouse import Warehouse

BASE = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/"


def write(path, body):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(body, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")


def mvalue(value):
    if value is None:
        return "null"
    if isinstance(value, (int, float)):
        return str(value)
    return '"' + str(value).replace('"', '""').replace("\n", "#(lf)").replace("\r", "#(cr)") + '"'


def model_table(name, rows, fields, measures=None):
    names = [column.casefold() for column, _ in fields]
    names.extend(measure.casefold() for measure, _, _ in measures or [])
    if len(names) != len(set(names)):
        raise ValueError(f"Case-insensitive column or measure name collision in {name}")
    columns = [
        {"name": column, "dataType": kind, "sourceColumn": column, "summarizeBy": "none"}
        for column, kind in fields
    ]
    types = {"string": "text", "double": "number", "int64": "Int64.Type"}
    header = ", ".join(f"{column} = {types[kind]}" for column, kind in fields)
    values = ",\n".join(
        "{" + ", ".join(mvalue(row.get(column)) for column, _ in fields) + "}" for row in rows
    )
    expression = f"#table(type table [{header}], {{\n{values}\n}})"
    result = {
        "name": name,
        "columns": columns,
        "partitions": [
            {"name": name, "mode": "import", "source": {"type": "m", "expression": expression.splitlines()}}
        ],
    }
    if measures:
        result["measures"] = [
            {"name": measure, "expression": formula, "formatString": format_string}
            for measure, formula, format_string in measures
        ]
    return result


def field(table, column, measure=False):
    return {
        "Measure" if measure else "Column": {
            "Expression": {"SourceRef": {"Entity": table}},
            "Property": column,
        }
    }


def visual(page, name, visual_type, roles, x, y, width, height, title):
    state = {
        role: {
            "projections": [
                {
                    "field": field(table, column, measure),
                    "queryRef": f"{table}.{column}",
                    "nativeQueryRef": column,
                }
                for table, column, measure in columns
            ]
        }
        for role, columns in roles.items()
    }
    title_properties = {
        "show": {"expr": {"Literal": {"Value": "true"}}},
        "text": {"expr": {"Literal": {"Value": "'" + title.replace("'", "''") + "'"}}},
    }
    definition = {
        "$schema": BASE + "visualContainer/1.0.0/schema.json",
        "name": name,
        "position": {"x": x, "y": y, "width": width, "height": height, "z": y, "tabOrder": y},
        "visual": {
            "visualType": visual_type,
            "query": {"queryState": state},
            "visualContainerObjects": {"title": [{"properties": title_properties}]},
        },
    }
    write(page / "visuals" / name / "visual.json", definition)


def textbox(page, name, text, y, size=12):
    definition = {
        "$schema": BASE + "visualContainer/1.0.0/schema.json",
        "name": name,
        "position": {"x": 30, "y": y, "width": 1220, "height": 60 if size > 20 else 35},
        "visual": {
            "visualType": "textbox",
            "objects": {
                "general": [
                    {
                        "properties": {
                            "paragraphs": [
                                {
                                    "textRuns": [
                                        {
                                            "value": text,
                                            "textStyle": {"fontSize": f"{size}pt", "fontFamily": "Segoe UI"},
                                        }
                                    ]
                                }
                            ]
                        }
                    }
                ]
            },
        },
    }
    write(page / "visuals" / name / "visual.json", definition)


def build(db, output):
    bundle = build_bundle(db)
    if bundle["mode"] != "synthetic":
        raise ValueError("The portable Power BI sample embeds fictional data only")
    scorecard = db.rows("""select p.run_id,p.fetched_at,p.status,p.rows_loaded,p.rows_rejected,
        avg(s.trust_score) as trust_score,avg(s.rule_coverage) as rule_coverage
        from pipeline_runs p left join scheme_trust s on p.run_id=s.run_id
        group by p.run_id,p.fetched_at,p.status,p.rows_loaded,p.rows_rejected order by p.fetched_at""")
    schemes = {row["scheme_code"]: row for row in bundle["metrics"]}
    tables = [
        model_table(
            "scorecard",
            scorecard,
            [
                ("run_id", "string"),
                ("fetched_at", "string"),
                ("status", "string"),
                ("rows_loaded", "int64"),
                ("rows_rejected", "int64"),
                ("trust_score", "double"),
                ("rule_coverage", "double"),
            ],
            [
                ("Mean Trust", "AVERAGE(scorecard[trust_score])", "0.0"),
                ("Runs", "COUNTROWS(scorecard)", "0"),
                ("Loaded Rows", "MAX(scorecard[rows_loaded])", "0"),
                ("Coverage", "AVERAGE(scorecard[rule_coverage])", "0.0%"),
            ],
        ),
        model_table(
            "schemes",
            list(schemes.values()),
            [
                ("scheme_code", "string"),
                ("scheme_name", "string"),
                ("fund_house", "string"),
                ("category", "string"),
            ],
        ),
        model_table(
            "metrics",
            bundle["metrics"],
            [
                ("scheme_code", "string"),
                ("as_of", "string"),
                ("horizon_days", "int64"),
                ("period_return", "double"),
                ("annualized_volatility", "double"),
                ("max_drawdown", "double"),
                ("trust_score", "double"),
                ("trust_band", "string"),
                ("eligible", "int64"),
                ("confidence_note", "string"),
            ],
        ),
        model_table(
            "nav_history",
            bundle["history"],
            [("scheme_code", "string"), ("nav_date", "string"), ("nav", "double"), ("trust_score", "double")],
            [("Selected NAV", "MAX(nav_history[nav])", "0.0000")],
        ),
        model_table(
            "source_counts",
            bundle["source_counts"],
            [("category", "string"), ("fund_house", "string"), ("rows", "int64")],
        ),
        model_table(
            "incidents",
            bundle["incidents"],
            [
                ("rule_id", "string"),
                ("scope", "string"),
                ("severity", "string"),
                ("dimension", "string"),
                ("status", "string"),
                ("first_seen", "string"),
                ("occurrences", "int64"),
            ],
            [("Incident Count", "COUNTROWS(incidents)", "0")],
        ),
        model_table(
            "leaderboard",
            bundle["leaderboard"],
            [
                ("scheme_code", "string"),
                ("scheme_name", "string"),
                ("category", "string"),
                ("period_return", "double"),
                ("trust_score", "double"),
                ("trust_band", "string"),
            ],
        ),
        model_table(
            "rulebook",
            rules(),
            [
                ("id", "string"),
                ("dimension", "string"),
                ("severity", "string"),
                ("description", "string"),
                ("remediation", "string"),
            ],
        ),
    ]
    # Numeric NAV values are stored as numbers rather than M string literals.
    for table in tables:
        if table["name"] == "nav_history":
            numeric = [dict(r, nav=float(r["nav"])) for r in bundle["history"]]
            table.update(
                model_table(
                    "nav_history",
                    numeric,
                    [
                        ("scheme_code", "string"),
                        ("nav_date", "string"),
                        ("nav", "double"),
                        ("trust_score", "double"),
                    ],
                    [("Selected NAV", "MAX(nav_history[nav])", "0.0000")],
                )
            )
    report, model = output / "NAVGuard.Report", output / "NAVGuard.SemanticModel"
    write(
        output / "NAVGuard.pbip",
        {
            "version": "1.0",
            "artifacts": [{"report": {"path": "NAVGuard.Report"}}],
            "settings": {"enableAutoRecovery": True},
        },
    )
    write(model / "definition.pbism", {"version": "1.0", "settings": {"qnaEnabled": False}})
    relationships = [
        {
            "name": f"schemes_{name}",
            "fromTable": name,
            "fromColumn": "scheme_code",
            "toTable": "schemes",
            "toColumn": "scheme_code",
            "crossFilteringBehavior": "oneDirection",
        }
        for name in ("metrics", "nav_history", "leaderboard")
    ]
    write(
        model / "model.bim",
        {
            "name": "NAVGuard",
            "compatibilityLevel": 1600,
            "model": {
                "culture": "en-US",
                "defaultPowerBIDataSourceVersion": "powerBI_V3",
                "tables": tables,
                "relationships": relationships,
                "annotations": [
                    {"name": "DataProvenance", "value": "Synthetic fictional demonstration only"}
                ],
            },
        },
    )
    write(
        report / "definition.pbir",
        {
            "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definitionProperties/2.0.0/schema.json",
            "version": "4.0",
            "datasetReference": {"byPath": {"path": "../NAVGuard.SemanticModel"}},
        },
    )
    definition = report / "definition"
    write(
        definition / "version.json",
        {"$schema": BASE + "versionMetadata/1.0.0/schema.json", "version": "1.0.0"},
    )
    write(
        definition / "report.json",
        {"$schema": BASE + "report/1.0.0/schema.json", "layoutOptimization": "None", "themeCollection": {}},
    )
    names = ["01_scorecard", "02_source", "03_explorer", "04_leaderboard", "05_incidents"]
    labels = [
        "Data trust scorecard",
        "Source health",
        "Fund explorer",
        "Category leaderboard",
        "Incidents and controls",
    ]
    write(
        definition / "pages/pages.json",
        {"$schema": BASE + "pagesMetadata/1.0.0/schema.json", "pageOrder": names, "activePageName": names[0]},
    )
    pages = []
    for name, label in zip(names, labels, strict=True):
        page = definition / "pages" / name
        write(
            page / "page.json",
            {
                "$schema": BASE + "page/1.0.0/schema.json",
                "name": name,
                "displayName": label,
                "displayOption": "FitToPage",
                "height": 720,
                "width": 1280,
            },
        )
        textbox(page, "heading", f"NAVGuard | {label}", 20, 26)
        textbox(page, "disclaimer", "SYNTHETIC DEMO · " + NOTICE, 675, 10)
        pages.append(page)
    for index, measure in enumerate(("Mean Trust", "Runs", "Coverage")):
        visual(
            pages[0],
            f"kpi{index}",
            "card",
            {"Values": [("scorecard", measure, True)]},
            30 + index * 410,
            110,
            390,
            130,
            measure,
        )
    visual(
        pages[0],
        "trend",
        "lineChart",
        {"Category": [("scorecard", "fetched_at", False)], "Y": [("scorecard", "Mean Trust", True)]},
        30,
        280,
        1220,
        350,
        "Trust score across captured runs",
    )
    visual(
        pages[1],
        "rows",
        "lineChart",
        {"Category": [("scorecard", "fetched_at", False)], "Y": [("scorecard", "Loaded Rows", True)]},
        30,
        100,
        1220,
        250,
        "Source row counts",
    )
    visual(
        pages[1],
        "source_table",
        "tableEx",
        {"Values": [("source_counts", c, False) for c in ("category", "fund_house", "rows")]},
        30,
        390,
        1220,
        250,
        "Latest source by fund house and category",
    )
    visual(
        pages[2],
        "scheme_slicer",
        "slicer",
        {"Values": [("schemes", "scheme_name", False)]},
        30,
        95,
        1220,
        70,
        "Choose a fictional scheme",
    )
    visual(
        pages[2],
        "nav_chart",
        "lineChart",
        {"Category": [("nav_history", "nav_date", False)], "Y": [("nav_history", "Selected NAV", True)]},
        30,
        190,
        1220,
        240,
        "NAV history; select a scheme above",
    )
    visual(
        pages[2],
        "metrics_table",
        "tableEx",
        {
            "Values": [
                ("metrics", c, False)
                for c in (
                    "horizon_days",
                    "period_return",
                    "annualized_volatility",
                    "max_drawdown",
                    "trust_band",
                    "confidence_note",
                )
            ]
        },
        30,
        460,
        1220,
        190,
        "History and trust overlay",
    )
    visual(
        pages[3],
        "leaders",
        "tableEx",
        {
            "Values": [
                ("leaderboard", c, False)
                for c in ("scheme_name", "category", "period_return", "trust_score", "trust_band")
            ]
        },
        30,
        110,
        1220,
        520,
        "Eligible 30-day comparisons; no investment recommendation",
    )
    visual(
        pages[4],
        "incident_table",
        "tableEx",
        {
            "Values": [
                ("incidents", c, False) for c in ("rule_id", "scope", "severity", "status", "occurrences")
            ]
        },
        30,
        100,
        1220,
        240,
        "Detected and verified incidents",
    )
    visual(
        pages[4],
        "rule_table",
        "tableEx",
        {"Values": [("rulebook", c, False) for c in ("id", "dimension", "description", "remediation")]},
        30,
        380,
        1220,
        260,
        "Control library",
    )
    write(
        output / "build-status.json",
        {
            "format": "PBIP/PBIR with TMSL",
            "pages": 5,
            "synthetic_only": True,
            "power_bi_desktop_open_verified": False,
            "pdf_export_verified": False,
            "note": "Generated against Microsoft's documented PBIR structure; native application validation remains pending.",
        },
    )
    print(output / "NAVGuard.pbip")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--db", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=ROOT / "dashboard")
    args = parser.parse_args()
    warehouse = Warehouse(args.db, read_only=True)
    try:
        build(warehouse, args.output)
    finally:
        warehouse.close()
