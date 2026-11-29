"""Keep Glue columns and partition projection aligned with the warehouse schema."""

import re
from pathlib import Path

import yaml

from navguard.warehouse import SCHEMA

ROOT = Path(__file__).resolve().parents[1]


def generate():
    resources = {}
    for table, schema in SCHEMA.items():
        columns = []
        for field in schema.split(","):
            name, kind = field.strip().split()[:2]
            columns.append(
                {"Name": name, "Type": "string" if kind == "text" else "int" if kind == "integer" else kind}
            )
        descriptor = {
            "Columns": columns,
            "Location": {"Fn::Sub": f"s3://${{CuratedBucket}}/input/{table}/"},
            "InputFormat": "org.apache.hadoop.hive.ql.io.parquet.MapredParquetInputFormat",
            "OutputFormat": "org.apache.hadoop.hive.ql.io.parquet.MapredParquetOutputFormat",
            "SerdeInfo": {
                "SerializationLibrary": "org.apache.hadoop.hive.ql.io.parquet.serde.ParquetHiveSerDe"
            },
        }
        definition = {
            "Name": table,
            "TableType": "EXTERNAL_TABLE",
            "Parameters": {"classification": "parquet"},
            "StorageDescriptor": descriptor,
        }
        if table == "observations":
            definition["PartitionKeys"] = [{"Name": "dt", "Type": "string"}]
            definition["Parameters"].update(
                {
                    "projection.enabled": "true",
                    "projection.dt.type": "date",
                    "projection.dt.range": "2020-01-01,NOW",
                    "projection.dt.format": "yyyy-MM-dd",
                    "projection.dt.interval": "1",
                    "projection.dt.interval.unit": "DAYS",
                    "storage.location.template": {
                        "Fn::Sub": "s3://${CuratedBucket}/input/observations/dt=${!dt}/"
                    },
                }
            )
        resources["Glue" + "".join(p.title() for p in table.split("_"))] = {
            "Type": "AWS::Glue::Table",
            "Properties": {
                "CatalogId": {"Ref": "AWS::AccountId"},
                "DatabaseName": {"Ref": "RawDatabase"},
                "TableInput": definition,
            },
        }
    serialized = yaml.safe_dump(resources, sort_keys=False, width=120)
    indented = "\n".join("  " + line if line else "" for line in serialized.splitlines())
    path = ROOT / "infra/template.yaml"
    text = path.read_text(encoding="utf-8")
    text = re.sub(
        r"# BEGIN GENERATED GLUE TABLES.*?# END GENERATED GLUE TABLES",
        "# BEGIN GENERATED GLUE TABLES\n" + indented + "\n# END GENERATED GLUE TABLES",
        text,
        flags=re.S,
    )
    path.write_text(text, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    generate()
