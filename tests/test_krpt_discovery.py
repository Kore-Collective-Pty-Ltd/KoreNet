import importlib.util
import json
import sys
from pathlib import Path

import jsonschema

MODULE_PATH = Path(__file__).resolve().parents[1] / "Scripts" / "krpt_discovery.py"
SPEC = importlib.util.spec_from_file_location("krpt_discovery", MODULE_PATH)
discovery = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = discovery
SPEC.loader.exec_module(discovery)


def trigger_spec():
    return discovery.TriggerSpec(
        "KRPT.UETR.MISSING", "UETR", 18, "ALERT", "HIGH", "SERVICE",
        "VALIDATE", "FINANCIAL", "RESTRICTED", "INTERNAL_TRUTH", None, False,
    )


def test_documentation_and_test_references_do_not_prove_implementation(tmp_path):
    (tmp_path / "README.md").write_text("publish handler KRPT.UETR.MISSING\n", encoding="utf-8")
    (tmp_path / "test_handler.py").write_text('trigger = "KRPT.UETR.MISSING"\n', encoding="utf-8")
    index, _ = discovery.scan(tmp_path)
    occurrences = index[trigger_spec().id]
    assert discovery.classify(trigger_spec(), occurrences)[0] == discovery.CLASS_MISSING
    assert discovery.quality(occurrences)["productionOccurrences"] == 0


def test_producer_consumer_and_tests_never_establish_production_readiness(tmp_path):
    (tmp_path / "Handler.cs").write_text('publish_handler("KRPT.UETR.MISSING");\n', encoding="utf-8")
    (tmp_path / "test_handler.py").write_text('trigger = "KRPT.UETR.MISSING"\n', encoding="utf-8")
    index, _ = discovery.scan(tmp_path)
    occurrences = index[trigger_spec().id]
    assert discovery.classify(trigger_spec(), occurrences)[0] == discovery.CLASS_EXISTING_PARTIAL
    quality = discovery.quality(occurrences)
    assert quality["hasProducer"]
    assert quality["hasTest"]
    assert not quality["implementationVerified"]
    assert not quality["runtimeWiringVerified"]
    assert not quality["productionVerified"]


def test_test_path_detection_does_not_misclassify_latest_directory(tmp_path):
    directory = tmp_path / "latest"
    directory.mkdir()
    (directory / "Handler.cs").write_text('var id = "KRPT.UETR.MISSING";\n', encoding="utf-8")
    index, _ = discovery.scan(tmp_path)
    assert not index[trigger_spec().id][0].is_test


def test_doc_todo_does_not_label_source_broken(tmp_path):
    (tmp_path / "README.md").write_text("# TODO KRPT.UETR.MISSING\n", encoding="utf-8")
    (tmp_path / "Handler.cs").write_text('var id = "KRPT.UETR.MISSING";\n', encoding="utf-8")
    index, _ = discovery.scan(tmp_path)
    assert discovery.classify(trigger_spec(), index[trigger_spec().id])[0] == discovery.CLASS_EXISTING_PARTIAL
    assert discovery.quality(index[trigger_spec().id])["brokenSignals"] == []


def test_real_source_stub_is_reported(tmp_path):
    (tmp_path / "Handler.cs").write_text(
        'var id = "KRPT.UETR.MISSING"; throw new NotImplementedException();\n', encoding="utf-8"
    )
    index, _ = discovery.scan(tmp_path)
    assert discovery.classify(trigger_spec(), index[trigger_spec().id])[0] == discovery.CLASS_EXISTING_BROKEN


def test_canonical_catalog_schema_and_unique_identifiers():
    root = MODULE_PATH.parents[1]
    catalog = json.loads((root / "config/krpt/canonical-trigger-catalog.json").read_text(encoding="utf-8"))
    schema = json.loads((root / "config/krpt/canonical-trigger-catalog.schema.json").read_text(encoding="utf-8"))
    jsonschema.Draft202012Validator.check_schema(schema)
    jsonschema.validate(catalog, schema)
    identifiers = [trigger["id"] for domain in catalog["domains"] for trigger in domain["triggers"]]
    assert len(identifiers) == len(set(identifiers))


def test_new_uetr_controls_declare_every_required_implementation_field():
    catalog = json.loads(discovery.CATALOG_PATH.read_text(encoding="utf-8"))
    selected = [trigger for domain in catalog["domains"] for trigger in domain["triggers"]
                if trigger["id"] in {"KRPT.UETR.MISSING", "KRPT.UETR.INVALID"}]
    assert len(selected) == 2
    for trigger in selected:
        assert set(discovery.IMPLEMENTATION_FIELDS) <= trigger.keys()
        assert trigger["productionStatus"] == "SOURCE_IMPLEMENTED_NOT_DEPLOYED"