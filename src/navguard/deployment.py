"""Prepare the capture-only SAM template for the preinstalled AWS CLI."""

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
