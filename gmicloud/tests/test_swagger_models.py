import json
import unittest
from pathlib import Path

from gmicloud._internal import _models


class TestSwaggerModelSync(unittest.TestCase):
    def test_template_data_supports_model_description(self):
        td = _models.TemplateData(name="t", model_description="desc")
        self.assertEqual(td.model_description, "desc")

    def test_all_swagger_properties_exist_on_matching_sdk_models(self):
        swaggers_dir = Path(__file__).resolve().parents[2] / "swaggers"
        for fname in ("artifact.json", "task.json"):
            spec = json.loads((swaggers_dir / fname).read_text(encoding="utf-8"))
            defs = spec.get("definitions", {})
            for sname, schema in defs.items():
                short = sname.split(".")[-1]
                cls = getattr(_models, short, None)
                if cls is None or not hasattr(cls, "model_fields"):
                    continue
                sw_fields = set(schema.get("properties", {}).keys())
                sdk_fields = set(cls.model_fields.keys())
                missing = sorted(sw_fields - sdk_fields)
                self.assertEqual(
                    missing,
                    [],
                    f"{fname}:{short} is missing swagger fields in _models.py: {missing}",
                )
