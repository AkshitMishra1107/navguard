"""Prepare CloudFormation templates from the canonical deployment source."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import yaml


class CloudFormationLoader(yaml.SafeLoader):
    pass


def intrinsic(loader, tag, node):
    supported = {"Ref", "GetAtt", "Sub", "If", "And", "Or", "Not", "Equals", "Join", "Select", "Split", "Condition"}
    if tag not in supported:
        raise ValueError(f"Unsupported CloudFormation intrinsic: {tag}")
    if isinstance(node, yaml.ScalarNode):
        value = loader.construct_scalar(node)
        if tag == "GetAtt":
            value = value.split(".", 1)
    elif isinstance(node, yaml.SequenceNode):
        value = loader.construct_sequence(node)
    else:
        value = loader.construct_mapping(node)
    return {tag if tag in {"Ref", "Condition"} else "Fn::" + tag: value}


CloudFormationLoader.add_multi_constructor("!", intrinsic)


def prepare_inline_template(root: Path, output: Path) -> dict:
    template = yaml.load((root / "infra/template.yaml").read_text(encoding="utf-8"), Loader=CloudFormationLoader)
    function = template["Resources"]["CaptureFunction"]["Properties"]
    if function.get("CodeUri") != "../ingestion/" or function.get("Handler") != "lambda_handler.handler":
        raise ValueError("The inline deployment path only supports the reviewed capture-only Lambda")
    source = (root / "ingestion/lambda_handler.py").read_text(encoding="utf-8")
    function.pop("CodeUri")
    function.update(InlineCode=source, Handler="index.handler")
    encoded = json.dumps(template, separators=(",", ":")).encode("utf-8")
    if len(encoded) > 51200:
        raise ValueError("Inline template exceeds the CloudFormation direct-body limit; use artifact packaging")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(encoded)
    return {
        "template_bytes": len(encoded),
        "template_sha256": hashlib.sha256(encoded).hexdigest(),
        "lambda_source_sha256": hashlib.sha256(source.encode("utf-8")).hexdigest(),
        "packaging": "SAM InlineCode; canonical Python source; no dependency installation",
    }


def prepare_athena_validation(root: Path, output: Path) -> None:
    """Reuse the source tables in a private, disposable stack with no capture jobs."""
    production = yaml.load((root / "infra/template.yaml").read_text(encoding="utf-8"), Loader=CloudFormationLoader)
    retained = {"CuratedBucket", "CuratedTLSOnly", "AthenaWorkgroup", "RawDatabase", "AnalyticsDatabase"}
    resources = {
        name: resource for name, resource in production["Resources"].items()
        if name in retained or resource["Type"] == "AWS::Glue::Table"
    }
    bucket = resources["CuratedBucket"]
    bucket.pop("DeletionPolicy")
    bucket.pop("UpdateReplacePolicy")
    bucket["Properties"].pop("VersioningConfiguration")
    bucket["Properties"]["LifecycleConfiguration"] = {"Rules": [
        {"Id": "DeleteValidationObjects", "Status": "Enabled", "ExpirationInDays": 7},
        {"Id": "AbortValidationUploads", "Status": "Enabled", "AbortIncompleteMultipartUpload": {"DaysAfterInitiation": 1}},
    ]}
    workgroup = resources["AthenaWorkgroup"]["Properties"]
    workgroup["Name"] = {"Ref": "Namespace"}
    workgroup["RecursiveDeleteOption"] = True
    workgroup["WorkGroupConfiguration"]["BytesScannedCutoffPerQuery"] = 100_000_000
    resources["SnapshotDatabase"] = {
        "Type": "AWS::Glue::Database",
        "Properties": {"CatalogId": {"Ref": "AWS::AccountId"}, "DatabaseInput": {}},
    }
    for logical_id, suffix in (("RawDatabase", "raw"), ("AnalyticsDatabase", "analytics"),
                               ("SnapshotDatabase", "snapshots")):
        resources[logical_id]["Properties"]["DatabaseInput"]["Name"] = {"Fn::Sub": f"${{Namespace}}_{suffix}"}

    template = {
        "AWSTemplateFormatVersion": "2010-09-09",
        "Description": "Isolated NAVGuard Athena validation with fictional fixtures",
        "Parameters": {"Namespace": {"Type": "String", "AllowedPattern": "^navguard_validation_[a-z0-9]{6,16}$"}},
        "Resources": resources,
        "Outputs": {name: {"Value": {"Ref": name}} for name in
                    ("CuratedBucket", "AthenaWorkgroup", "RawDatabase", "AnalyticsDatabase", "SnapshotDatabase")},
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(template, indent=2) + "\n", encoding="utf-8")
