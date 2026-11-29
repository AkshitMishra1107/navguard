"""Checksummed, reversible exports for local rebuild and cloud continuity."""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path

from navguard.evidence import ledger
from navguard.warehouse import SCHEMA, Warehouse, identifier


def file_hash(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def csv_value(value):
    if value is None:
        return "\\N"
    return "\\" + value if isinstance(value, str) and value.startswith("\\") else value


def export_tables(db: Warehouse, output: Path, format: str = "csv") -> dict:
    if format not in {"csv", "jsonl", "parquet"}:
        raise ValueError("Unsupported transfer format")
    output.mkdir(parents=True, exist_ok=True)
    if format == "parquet":
        db.export_parquet(output)
    tables = []
    for table in SCHEMA:
        cursor = db.execute(f"select * from {table}")
        names = [column[0] for column in cursor.description]
        path = output / f"{table}.{format}"
        count = 0
        if format != "parquet":
            with path.open("w", encoding="utf-8", newline="") as handle:
                writer = csv.writer(handle) if format == "csv" else None
                if writer:
                    writer.writerow(names)
                while rows := cursor.fetchmany(1000):
                    for row in rows:
                        if writer:
                            writer.writerow([csv_value(value) for value in row])
                        else:
                            handle.write(
                                json.dumps(dict(zip(names, row, strict=True)), default=str, allow_nan=False)
                                + "\n"
                            )
                    count += len(rows)
        else:
            count = db.rows(f"select count(*) as n from {table}")[0]["n"]
        tables.append(
            {"table": table, "file": path.name, "columns": names, "rows": count, "sha256": file_hash(path)}
        )
    manifest = {
        "version": 1,
        "format": format,
        "tables": tables,
        "csv_null": "\\N",
        "csv_escape": "Leading backslashes on text are doubled",
        "source_backend": db.backend,
        "evidence": ledger(db),
        "notice": "Private export. Review DATA_NOTICE.md before publishing any content.",
    }
    (output / "export-manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return {
        "exported_tables": len(tables),
        "format": format,
        "output": str(output.resolve()),
        "notice": manifest["notice"],
    }


def restore_tables(db: Warehouse, root: Path) -> dict:
    manifest = json.loads((root / "export-manifest.json").read_text(encoding="utf-8"))
    if manifest.get("version") != 1 or manifest.get("format") not in {"csv", "jsonl", "parquet"}:
        raise ValueError("Unrecognized export manifest")
    if {t["table"] for t in manifest["tables"]} != set(SCHEMA):
        raise ValueError("Export table set does not match this schema version")
    if any(db.rows(f"select count(*) as n from {table}")[0]["n"] for table in SCHEMA):
        raise ValueError("Restore requires an empty destination; use a fresh --data-dir")
    for entry in manifest["tables"]:
        path = (root / entry["file"]).resolve()
        if path.parent != root.resolve() or file_hash(path) != entry["sha256"]:
            raise ValueError("Export file path or checksum verification failed")
        fields = {field.strip().split()[0] for field in SCHEMA[entry["table"]].split(",")}
        if len(entry["columns"]) != len(fields) or set(entry["columns"]) != fields:
            raise ValueError("Export columns differ from the registered schema")
    db.execute("begin transaction")
    try:
        for entry in manifest["tables"]:
            table, names = entry["table"], entry["columns"]
            kinds = {field.strip().split()[0]: field.strip().split()[1] for field in SCHEMA[table].split(",")}
            path = root / entry["file"]
            if manifest["format"] == "parquet":
                if db.backend != "duckdb":
                    raise ValueError("Parquet restore requires DuckDB")
                escaped = str(path.resolve()).replace("'", "''")
                quoted = ','.join(map(identifier, names))
                db.execute(
                    f"insert into {identifier(table)} ({quoted}) select {quoted} from read_parquet('{escaped}')"
                )
            else:
                with path.open(encoding="utf-8", newline="") as handle:
                    records = (
                        csv.DictReader(handle)
                        if manifest["format"] == "csv"
                        else (json.loads(line) for line in handle if line.strip())
                    )
                    batch = []
                    for record in records:
                        if set(record) != set(names):
                            raise ValueError("Record columns differ from transfer manifest")
                        for name, value in record.items():
                            if manifest["format"] == "csv":
                                value = (
                                    None
                                    if value == "\\N"
                                    else value[1:]
                                    if value.startswith("\\\\")
                                    else value
                                )
                            if value is not None and kinds[name] in {"bigint", "integer"}:
                                value = int(value)
                            elif value is not None and kinds[name] == "double":
                                value = float(value)
                            record[name] = value
                        batch.append(record)
                        if len(batch) == 1000:
                            db.insert(table, batch)
                            batch = []
                    db.insert(table, batch)
            count = db.rows(f"select count(*) as n from {table}")[0]["n"]
            if count != entry["rows"]:
                raise ValueError(f"Restored row count mismatch in {table}")
        db.commit()
    except Exception:
        db.connection.rollback()
        raise
    return {
        "restored_tables": len(SCHEMA),
        "format": manifest["format"],
        "backend": db.backend,
        "note": "Historical pipeline records preserved; the restore operation is not a new unattended run.",
    }
