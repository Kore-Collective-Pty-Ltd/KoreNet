"""Focused evidence, coverage and publication-layout regression tests."""

import copy
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import export_publication as publication

from export_publication import (
    ROOT, VOLUMES, EvidenceError, latest_records, parse_markdown, validate_source,
    volume_countries, exact_label, chart_rows, load_inputs, verify_chart_records,
)


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.payload = {
            "publisher": "Test fixture publisher", "series_id": "fixture",
            "vintage": "2026-09-07", "licence": "CC BY 4.0",
            "attribution": "Synthetic unit-test fixture, never used in publications",
            "data": [
                {"iso3": "AAA", "year": 2025, "value": None},
                {"iso3": "BBB", "year": 2025, "value": 0},
                {"iso3": "CCC", "year": 2024, "value": 7},
                {"iso3": "CCC", "year": 2025, "value": None},
                {"iso3": "AGG", "year": 2025, "value": 999},
            ],
        }

    def test_read_then_hash_race_withholds_publication_and_hashes_rendered_bytes(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "manuscript.md"
            source.write_bytes(b"Original rendered manuscript")
            destination = root / "exports/publication"
            destination.mkdir(parents=True)
            previous_pdf = destination / "previous.pdf"
            previous_pdf.write_bytes(b"Previous valid publication")
            manifest_path = destination / "publication_manifest.json"
            manifest_path.write_bytes(b"Previous valid manifest")
            original_read = Path.read_bytes

            def read_and_change(path):
                content = original_read(path)
                if path == source:
                    source.write_bytes(b"Edited during source capture")
                return content

            def render_snapshot(source_root, snapshot, output, svg):
                self.assertEqual(snapshot["manuscript.md"], b"Original rendered manuscript")
                return {"source_hashes": {relative: hashlib.sha256(content).hexdigest()
                                          for relative, content in snapshot.items()}}

            with patch.object(publication, "publication_inputs", return_value=[source]), \
                    patch.object(Path, "read_bytes", read_and_change), \
                    patch.object(publication, "build_snapshot", side_effect=render_snapshot):
                with self.assertRaisesRegex(EvidenceError, "Source changed.*withheld"):
                    publication.build(root)
            self.assertEqual(previous_pdf.read_bytes(), b"Previous valid publication")
            self.assertEqual(manifest_path.read_bytes(), b"Previous valid manifest")

    def test_source_inventory_changes_withhold_manifest(self):
        for change in ("add", "remove"):
            with self.subTest(change=change), TemporaryDirectory() as temporary:
                root = Path(temporary)
                licensed = root / "34_Data/licensed"
                licensed.mkdir(parents=True)
                (licensed / "fixture.json").write_bytes(b"{}")
                for path in publication.publication_inputs(root):
                    if not path.exists():
                        path.parent.mkdir(parents=True, exist_ok=True)
                        path.write_bytes(b"Temporary fixture input")

                def render_and_mutate(source_root, snapshot, output, svg):
                    if change == "add":
                        (licensed / "new.json").write_bytes(b"{}")
                    else:
                        (licensed / "fixture.json").unlink()
                    return {"source_hashes": {relative: hashlib.sha256(content).hexdigest()
                                              for relative, content in snapshot.items()}}

                with patch.object(publication, "build_snapshot", side_effect=render_and_mutate):
                    with self.assertRaisesRegex(EvidenceError, "Source changed.*withheld"):
                        publication.build(root)
                self.assertFalse((root / "exports").exists())

    def test_pdf_validation_failure_never_publishes_staged_files(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "manuscript.md"
            source.write_bytes(b"Fixture source")

            def rejected_render(source_root, snapshot, output, svg):
                output.mkdir()
                (output / "invalid.pdf").write_bytes(b"Rejected fixture PDF")
                raise EvidenceError("PDF content or page-bound validation failed; publication withheld")

            with patch.object(publication, "publication_inputs", return_value=[source]), \
                    patch.object(publication, "build_snapshot", side_effect=rejected_render):
                with self.assertRaisesRegex(EvidenceError, "PDF content.*withheld"):
                    publication.build(root)
            self.assertFalse((root / "exports").exists())

    def test_copy_corruption_withholds_verified_manifest(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "manuscript.md"
            source.write_bytes(b"Fixture source")

            def render_fixture(source_root, snapshot, output, svg):
                output.mkdir()
                (output / "fixture.pdf").write_bytes(b"Verified staged PDF fixture")
                return {"source_hashes": {"manuscript.md": hashlib.sha256(snapshot["manuscript.md"]).hexdigest()},
                        "output_hashes": {"publication/fixture.pdf": hashlib.sha256(b"Verified staged PDF fixture").hexdigest()}}

            def corrupt_copy(source, destination):
                Path(destination).write_bytes(b"Corrupted copy fixture")

            with patch.object(publication, "publication_inputs", return_value=[source]), \
                    patch.object(publication, "build_snapshot", side_effect=render_fixture), \
                    patch.object(publication.shutil, "copy2", side_effect=corrupt_copy) as copier:
                with self.assertRaisesRegex(EvidenceError, "Published output hash mismatch"):
                    publication.build(root)
            copier.assert_called_once()
            self.assertFalse((root / "exports/publication/publication_manifest.json").exists())

    def test_seven_illustrated_volumes_and_combined_outputs_from_temporary_sources(self):
        import pymupdf
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            countries = ["AAA", "BBB", "CCC", "DDD", "EEE", "FFF"]
            for volume in VOLUMES:
                path = root / "18_Atlas" / f"{volume}_ATLAS.md"
                path.parent.mkdir(parents=True, exist_ok=True)
                text = f"# {volume} fixture manuscript\n\nComplete opening for {volume}.\n\n"
                if volume != "GLOBAL":
                    iso = countries[VOLUMES.index(volume) - 1]
                    text += f"## 3. COUNTRY TABLE\n\n| Country | ISO |\n|---|---|\n| Fixture {iso} | `{iso}` |\n\n"
                text += f"## APPENDIX A\n\nUnique retained appendix for {volume}.\n"
                path.write_text(text, encoding="utf-8")
            bible = root / "04_Bible/AFRA_BIBLE.md"
            bible.parent.mkdir()
            bible.write_text("# Bible fixture\n\n## BOOK I \u2014 Evidence\n\n"
                             "### 1. Origin\n\nFirst chapter retained.\n\n"
                             "### 2. Restraint\n\nSecond chapter retained.\n\n"
                             "### 3. Continuity\n\nThird chapter retained.\n\n"
                             "## APPENDIX B\n\nComplete Bible appendix.\n", encoding="utf-8")
            licensed = root / "34_Data/licensed"
            licensed.mkdir(parents=True)
            reference = copy.deepcopy(self.payload)
            reference["series_id"] = "_countries"
            reference["data"] = [{"iso3": iso, "name": f"Fixture {iso}"} for iso in countries]
            (licensed / "_countries.json").write_text(json.dumps(reference), encoding="utf-8")
            source = copy.deepcopy(self.payload)
            indicator_title = "Fixture indicator with a long descriptive title and source-method qualification for editorial review"
            source.update({"series_name": indicator_title, "source_url": "https://example.invalid/data",
                           "licence_url": "https://example.invalid/terms", "retrieved_utc": "2026-09-07T00:00:00Z"})
            (licensed / "fixture.json").write_text(json.dumps(source), encoding="utf-8")
            for path in publication.publication_inputs(root):
                if not path.exists():
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_text("Temporary fixture dependency\n", encoding="utf-8")
            expected_sources = {path.relative_to(root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
                                for path in publication.publication_inputs(root)}
            manifest = publication.build(root)
            output = root / "exports/publication"
            self.assertEqual(manifest["source_hashes"], expected_sources)
            self.assertEqual(manifest["source_snapshot_sha256"], hashlib.sha256(json.dumps(
                expected_sources, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest())
            expected_files = {"AFRA_BIBLE_PUBLICATION.pdf", "AFRA_ATLAS_PUBLICATION.pdf"} | {
                f"AFRA_ATLAS_{volume}_PUBLICATION.pdf" for volume in VOLUMES}
            self.assertEqual({record["file"] for record in manifest["pdfs"]}, expected_files)
            self.assertEqual(manifest, json.loads((output / "publication_manifest.json").read_text(encoding="utf-8")))
            for relative, digest in manifest["output_hashes"].items():
                self.assertEqual(hashlib.sha256((root / "exports" / relative).read_bytes()).hexdigest(), digest)
            actual_outputs = {path.relative_to(root / "exports").as_posix()
                              for path in (root / "exports").rglob("*")
                              if path.is_file() and path.name != "publication_manifest.json"}
            self.assertEqual(set(manifest["output_hashes"]), actual_outputs)
            graphics = json.loads((output / "chart_data.json").read_text(encoding="utf-8"))
            self.assertEqual({graphic["region"] for graphic in graphics["empirical"]}, set(VOLUMES))
            for record in manifest["pdfs"]:
                self.assertFalse(record["missing_content"])
                self.assertFalse(record["blank_pages"])
                self.assertFalse(record["text_outside_page"])
                self.assertEqual(record["sha256"], manifest["output_hashes"]["publication/" + record["file"]])
                with pymupdf.open(output / record["file"]) as document:
                    text = "\n".join(page.get_text() for page in document)
                    self.assertTrue(any(page.get_images() for page in document))
                    self.assertTrue(document.get_toc())
                    for relative in record["source_files"]:
                        for block in parse_markdown((root / relative).read_text(encoding="utf-8")):
                            values = [cell for row in block.rows for cell in row] if block.kind == "table" else [block.text]
                            for value in values:
                                self.assertIn(publication.normalized(value), publication.normalized(text))
                    if record["volume"]:
                        volume = record["volume"]
                        self.assertEqual(record["source_files"], [f"18_Atlas/{volume}_ATLAS.md"])
                        self.assertIn(publication.normalized(volume.replace("_", " ").title() + " / " + indicator_title),
                                      publication.normalized(text))
                        self.assertIn("Fixture publisher".lower(), text.lower())
                        self.assertIn("https://example.invalid/data", text)
                        for other in set(VOLUMES) - {volume}:
                            self.assertNotIn(f"Unique retained appendix for {other}.", text)

    def test_gate_rejects_incomplete_or_unset_sources(self):
        for field in ("publisher", "series_id", "vintage", "licence", "attribution"):
            for value in (None, "", "UNSET", "unknown", "pending"):
                with self.subTest(field=field, value=value):
                    payload = copy.deepcopy(self.payload)
                    payload[field] = value
                    with self.assertRaises(EvidenceError):
                        validate_source(payload)

    def test_null_absent_zero_and_nonzero_remain_distinct(self):
        rows = latest_records(self.payload, {"AAA", "BBB", "CCC", "DDD"})
        self.assertNotIn("AAA", rows)
        self.assertNotIn("DDD", rows)
        self.assertNotIn("AGG", rows)
        self.assertEqual(rows["BBB"]["value"], 0)
        self.assertEqual(rows["CCC"]["value"], 7)
        self.assertEqual(rows["CCC"]["year"], 2024)

    def test_conflicting_duplicate_and_invalid_number_fail_closed(self):
        for value in (8, float("nan"), float("inf"), "7", True):
            with self.subTest(value=value):
                payload = copy.deepcopy(self.payload)
                payload["data"].append({"iso3": "CCC", "year": 2024, "value": value})
                with self.assertRaises(EvidenceError):
                    latest_records(payload, {"CCC"})

    def test_manuscript_blocks_include_tail_and_every_table_cell(self):
        text = "# Title\n\nA wrapped\nparagraph.\n\n| A | B |\n|---|---|\n| 0 | UNSET |\n\n## APPENDIX B\nLast words."
        blocks = parse_markdown(text)
        self.assertEqual(blocks[1].text, "A wrapped paragraph.")
        self.assertEqual(blocks[2].rows, (("A", "B"), ("0", "UNSET")))
        self.assertEqual(blocks[-1].text, "Last words.")

    def test_all_seven_sources_and_full_bible_are_present(self):
        for volume in VOLUMES:
            blocks = parse_markdown((ROOT / "18_Atlas" / f"{volume}_ATLAS.md").read_text(encoding="utf-8"))
            self.assertTrue(any("APPENDIX A" in block.text for block in blocks))
        bible = parse_markdown((ROOT / "04_Bible/AFRA_BIBLE.md").read_text(encoding="utf-8"))
        self.assertEqual(sum(block.text.startswith("BOOK ") for block in bible), 12)
        self.assertTrue(any("APPENDIX B" in block.text for block in bible))
        self.assertIn("chapter 36", bible[-1].text)

    def test_country_roster_keeps_missing_country(self):
        text = (ROOT / "18_Atlas/ASIA_ATLAS.md").read_text(encoding="utf-8")
        self.assertIn("TWN", volume_countries(text))

    def test_nonzero_labels_are_never_rounded_to_zero(self):
        from decimal import Decimal
        self.assertEqual(exact_label(None), "NO OBSERVATION")
        self.assertEqual(exact_label(0), "0")
        self.assertEqual(exact_label(Decimal("0.00000000012")), "0.00000000012")
        self.assertEqual(exact_label(Decimal("-0.003")), "-0.003")

    def test_chart_rows_preserve_missing_entries_and_exact_values(self):
        rows = chart_rows(self.payload, ["AAA", "BBB", "CCC", "DDD"], {})
        self.assertEqual(len(rows), 4)
        self.assertEqual([row["status"] for row in rows], ["missing", "observed", "observed", "missing"])
        self.assertEqual([row["value"] for row in rows], [None, 0, 7, None])
        graphic = {"series_id": "fixture", "rows": rows}
        verify_chart_records([graphic], {"fixture": self.payload})
        rows[0]["value"] = 0
        with self.assertRaises(EvidenceError):
            verify_chart_records([graphic], {"fixture": self.payload})

    def test_current_store_is_total_disjoint_and_source_gated(self):
        manuscripts, regions, names, sources = load_inputs(ROOT)
        self.assertEqual(set(manuscripts), set(VOLUMES))
        roster = [iso for region in regions.values() for iso in region]
        self.assertEqual(len(roster), len(set(roster)))
        self.assertFalse(set(names) - set(roster))
        for source in sources.values():
            graphic = {"series_id": source["series_id"], "rows": chart_rows(source, roster, names)}
            verify_chart_records([graphic], sources)

    def test_saved_conceptual_background_is_not_overridden(self):
        import tempfile
        from pathlib import Path
        import brand
        import matplotlib
        from PIL import Image
        from export_publication import conceptual_plate
        matplotlib.use("Agg")
        brand.apply_mpl_theme()
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary)
            (output / "assets").mkdir()
            (output / "svg").mkdir()
            image, info = conceptual_plate(1, "BOOK I", ["Origin", "Restraint", "Evidence"], output, output / "svg")
            with Image.open(image) as picture:
                self.assertEqual(picture.convert("RGB").getpixel((0, 0)), (12, 44, 37))
            self.assertEqual(info["kind"], "conceptual")
            self.assertTrue((output / "svg/bible_book_01.svg").exists())

    def test_principle_diagrams_are_source_bound_and_have_vector_companions(self):
        import tempfile
        from pathlib import Path
        import brand
        import matplotlib
        from export_publication import principle_plate
        matplotlib.use("Agg")
        brand.apply_mpl_theme()
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary)
            (output / "assets").mkdir()
            (output / "svg").mkdir()
            for book in (3, 4, 10, 12):
                image, info = principle_plate(book, output, output / "svg")
                self.assertTrue(image.exists())
                self.assertEqual(info["kind"], "conceptual")
                self.assertEqual(info["source"], "04_Bible/AFRA_BIBLE.md")
                self.assertTrue((output / "svg" / (info["id"] + ".svg")).exists())

    def test_finished_pdfs_cover_current_sources_and_all_figures_exist(self):
        import json
        import pymupdf
        from export_publication import normalized
        output = ROOT / "exports/publication"
        manifest_path = output / "publication_manifest.json"
        if not manifest_path.exists():
            self.skipTest("Build export_publication.py first to check the actual PDF artefacts")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        graphics = json.loads((output / "chart_data.json").read_text(encoding="utf-8"))
        self.assertIn("RIGHTS NOT CLEARED", manifest["status"])
        self.assertTrue(manifest["source_files_unchanged"])
        for graphic in graphics["empirical"] + graphics["conceptual"]:
            self.assertTrue((ROOT / "exports/svg" / (graphic["id"] + ".svg")).exists())
            self.assertTrue((output / "assets" / (graphic["id"] + ".png")).exists())
        for record in manifest["pdfs"]:
            with pymupdf.open(output / record["file"]) as document:
                extracted = []
                self.assertEqual(len(document), record["pages"])
                self.assertTrue(document.get_toc())
                for page in document:
                    self.assertAlmostEqual(page.rect.width * 25.4 / 72, 260, places=3)
                    self.assertAlmostEqual(page.rect.height * 25.4 / 72, 260, places=3)
                    body = page.get_text(clip=pymupdf.Rect(45, 62, page.rect.width - 45, page.rect.height - 55))
                    self.assertTrue(normalized(body) or page.get_images(), f"Blank page {page.number + 1}")
                    extracted.append(body)
                all_text = normalized("\n".join(extracted))
            sources = [ROOT / relative for relative in record["source_files"]] if "source_files" in record else (
                [ROOT / "04_Bible/AFRA_BIBLE.md"] if "BIBLE" in record["file"] else [
                    ROOT / "18_Atlas" / f"{volume}_ATLAS.md" for volume in VOLUMES
                ])
            for source in sources:
                for block in parse_markdown(source.read_text(encoding="utf-8")):
                    values = [cell for row in block.rows for cell in row] if block.kind == "table" else [block.text]
                    for value in values:
                        self.assertIn(normalized(value), all_text, f"Missing source content: {source.name}: {value}")


if __name__ == "__main__":
    unittest.main()