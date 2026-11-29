"""DuckDB warehouse; SQLite offers a dependency-light verification fallback."""

from __future__ import annotations

import importlib.util
import json
import sqlite3
from pathlib import Path

SCHEMA = {
    "pipeline_runs": "run_id text primary key, fetched_at text, finished_at text, status text, source_kind text, trigger_kind text, sha256 text, bytes bigint, raw_path text, header_fingerprint text, category_fingerprint text, nonblank_lines bigint, heading_lines bigint, header_lines bigint, rows_loaded bigint, rows_rejected bigint, unchanged integer, published integer, error text",
    "observations": "run_id text, line_number bigint, raw_line text, scheme_code text, isin_payout_growth text, isin_reinvestment text, scheme_name_raw text, plan_raw text, option_raw text, nav_raw text, nav_date_raw text, fund_house text, category_raw text, scheme_type text, category_group text, category text, nav text, nav_date text, plan_type text, option_type text, scheme_name_clean text, base_fund_name text, typed_valid integer",
    "rejected_rows": "run_id text, line_number bigint, raw_line text, reason text",
    "dq_results": "run_id text, rule_id text, scope text, status text, dimension text, severity text, value text, threshold text, detail text",
    "scheme_trust": "run_id text, scheme_code text, trust_score double, trust_band text, rule_coverage double, dimension_coverage double, applicable_rules bigint, skipped_rules bigint",
    "reconciliation_results": "run_id text, control text, scope text, status text, expected_count bigint, actual_count bigint, mismatch_count bigint, detail text",
    "dq_incidents": "incident_key text primary key, rule_id text, scope text, severity text, dimension text, status text, first_seen text, last_seen text, resolved_at text, pass_streak bigint, occurrences bigint, accepted integer, root_cause text, issue_number bigint, issue_url text, evidence text",
    "incident_events": "event_id text primary key, incident_key text, run_id text, event_type text, at text, detail text",
    "nav_revisions": "run_id text, scheme_code text, nav_date text, previous_nav text, revised_nav text, previous_run_id text",
    "scheme_history": "scheme_code text, valid_from text, valid_to text, is_current integer, attributes text, run_id text",
    "historical_reference": "scheme_code text, nav_date text, nav text, source text, evidence_path text",
    "spot_checks": "scheme_code text, nav_date text, nav text, source text, checked_at text, reviewer text, evidence_path text",
    "analytics_metrics": "scheme_code text, scheme_name text, fund_house text, category text, base_fund_name text, plan_type text, as_of text, window_start text, window_end text, history_fingerprint text, horizon_days bigint, observations bigint, period_return double, cagr double, annualized_volatility double, max_drawdown double, rolling_1y_median double, rolling_1y_positive_share double, trust_score double, trust_band text, low_trust_share double, eligible integer, confidence_note text, source_kind text, notice text",
    "assistant_audit": "at text, question text, sql_text text, row_count bigint, outcome text, provider text",
    "source_changes": "run_id text, change_type text, scheme_code text, before_value text, after_value text",
}


def identifier(name: str) -> str:
    """Quote a registered SQL identifier consistently across warehouse engines."""
    return '"' + name.replace('"', '""') + '"'


class Warehouse:
    def __init__(self, path: str | Path, backend: str = "auto", read_only: bool = False):
        self.path = Path(path).resolve()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("rb") if self.path.exists() else __import__("io").BytesIO() as handle:
            existing_sqlite = handle.read(16) == b"SQLite format 3\x00"
        available = importlib.util.find_spec("duckdb") is not None
        self.backend = "sqlite" if existing_sqlite or backend == "sqlite" or not available else "duckdb"
        if backend == "duckdb" and not available:
            raise RuntimeError(
                "Install the project dependencies for DuckDB; use --backend sqlite for offline tests"
            )
        if self.backend == "duckdb":
            import duckdb

            self.connection = duckdb.connect(str(self.path), read_only=read_only)
        else:
            self.connection = (
                sqlite3.connect(f"file:{self.path.as_posix()}?mode=ro", uri=True)
                if read_only
                else sqlite3.connect(self.path)
            )
        if not read_only:
            for table, columns in SCHEMA.items():
                definitions = []
                for definition in columns.split(","):
                    name, datatype = definition.strip().split(maxsplit=1)
                    definitions.append(f"{identifier(name)} {datatype}")
                self.connection.execute(
                    f"create table if not exists {identifier(table)} ({','.join(definitions)})"
                )
                existing_columns = {
                    row[1] for row in self.connection.execute(f"pragma table_info('{table}')").fetchall()
                }
                for definition in columns.split(","):
                    name, datatype = definition.strip().split()[:2]
                    if name not in existing_columns:
                        self.connection.execute(
                            f"alter table {identifier(table)} add column {identifier(name)} {datatype}"
                        )
            self.connection.commit()

    def execute(self, sql: str, parameters=None):
        return self.connection.execute(sql, parameters or [])

    def rows(self, sql: str, parameters=None) -> list[dict]:
        cursor = self.execute(sql, parameters)
        names = [column[0] for column in cursor.description]
        return [dict(zip(names, row, strict=True)) for row in cursor.fetchall()]

    def insert(self, table: str, records: list[dict]):
        if not records:
            return
        if table not in SCHEMA:
            raise ValueError("Unregistered warehouse table")
        columns = list(records[0])
        kinds = {field.strip().split()[0]: field.strip().split()[1] for field in SCHEMA[table].split(',')}
        registered = set(kinds)
        if not set(columns) <= registered:
            raise ValueError(f"Unknown columns in {table}")
        values = [
            [json.dumps(r.get(c)) if isinstance(r.get(c), (dict, list)) else r.get(c) for c in columns]
            for r in records
        ]
        statement = f"insert into {identifier(table)} ({','.join(map(identifier, columns))}) "
        if self.backend == 'duckdb':
            # One bound JSON payload avoids per-cell Python/NumPy type discovery.
            # Strict casts keep the schema authoritative; one SQL statement also
            # makes each batch atomic without committing a caller's transaction.
            expressions = ','.join(
                f"cast(json_extract_string(value, '$[{index}]') as {kinds[column]})"
                for index, column in enumerate(columns)
            )
            self.connection.execute(
                statement + f'select {expressions} from json_each(?)',
                [json.dumps(values, ensure_ascii=True, allow_nan=False)],
            )
        else:
            self.connection.executemany(statement + f"values ({','.join('?' for _ in columns)})", values)

    def commit(self):
        self.connection.commit()

    def close(self):
        self.connection.close()

    def export_parquet(self, target: Path):
        if self.backend != "duckdb":
            raise RuntimeError("Parquet export requires DuckDB; no substitute format is written")
        target.mkdir(parents=True, exist_ok=True)
        for table in SCHEMA:
            # Identifiers come exclusively from the fixed schema; path is escaped as a literal.
            destination = str((target / f"{table}.parquet").resolve()).replace("'", "''")
            self.execute(f"copy {table} to '{destination}' (format parquet)")
