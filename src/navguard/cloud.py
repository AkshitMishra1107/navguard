"""Portable private exports for the partition-projected Athena source tables."""

from datetime import date
from pathlib import Path

from navguard.warehouse import SCHEMA, Warehouse


def download_state(client, bucket: str, target: Path) -> bool:
    """Return False only for confirmed absence; service errors always propagate."""
    if target.exists():
        raise ValueError('Cloud state download requires a fresh local destination')
    key = 'state/navguard.duckdb'
    request = {'Bucket': bucket, 'Prefix': key}
    while True:
        response = client.list_objects_v2(**request)
        if any(item['Key'] == key for item in response.get('Contents', [])):
            break
        if not response.get('IsTruncated', False):
            return False
        request['ContinuationToken'] = response['NextContinuationToken']
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix('.download')
    try:
        client.download_file(bucket, key, str(temporary))
        temporary.replace(target)
    finally:
        temporary.unlink(missing_ok=True)
    return True


def export_athena(db: Warehouse, root: Path) -> dict:
    if db.backend != "duckdb":
        raise ValueError("Athena Parquet exports require DuckDB; SQLite fallback is not cloud parity")
    for table in SCHEMA:
        directory = root / table
        directory.mkdir(parents=True, exist_ok=True)
        if table == "observations":
            for record in db.rows("select distinct substr(fetched_at,1,10) as day from pipeline_runs"):
                day = date.fromisoformat(record["day"]).isoformat()
                target = directory / f"dt={day}" / "data.parquet"
                target.parent.mkdir(parents=True, exist_ok=True)
                path = str(target.resolve()).replace("'", "''")
                db.execute(
                    f"copy (select o.* from observations o join pipeline_runs p on o.run_id=p.run_id where substr(p.fetched_at,1,10)='{day}') to '{path}' (format parquet)"
                )
        else:
            path = str((directory / "data.parquet").resolve()).replace("'", "''")
            db.execute(f"copy {table} to '{path}' (format parquet)")
    return {"tables": len(SCHEMA), "partition_key": "observations.dt", "output": str(root.resolve())}
