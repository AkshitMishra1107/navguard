import json

from navguard.config import ROOT
from navguard.deployment import prepare_inline_template

metadata = prepare_inline_template(ROOT, ROOT / ".work/deployment/template.json")
(ROOT / ".work/deployment/package.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
print(json.dumps(metadata, indent=2))
