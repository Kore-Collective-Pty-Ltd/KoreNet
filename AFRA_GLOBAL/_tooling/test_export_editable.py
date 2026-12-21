"""Isolated exporter tests. Every filesystem fixture lives in a temporary root."""

from __future__ import annotations

import tempfile
import unittest
import zipfile
import json
import re
from dataclasses import replace
from pathlib import Path

import export_editable as exporter


MANUSCRIPT = """# A programme design

| Field | Value |
|---|---|
| Version | 1.2.3 |
| Status | DRAFT |

## REFERENCES

| Key | Existing source | Version / vintage |
|---|---|---|
| C | [Charter](../00_Governance/Charter.md) | 1.0.0; 2026-09-08 |

## Slide 01 - Source before claim

**On-slide copy:**

Programme design, not delivery.

Keep the evidence and its limits visible.

**Speaker notes:**

These notes must survive the export in full.

**Visual specification:**

Three equal labels: "Source", "Review", "Decision". Editorial specification.

**Evidence and slide footer:** INTERNAL - C 3.1. No approval implied.

### Appendix B - Limits

Not slide content.
"""


class CoreTests(unittest.TestCase):
    def assert_visual_relationships(self, deck, number, slide):
        from pptx.enum.dml import MSO_FILL
        from pptx.enum.shapes import MSO_SHAPE

        expected_counts = {
            ("ATLAS_DECK", "01"): 5, ("ATLAS_DECK", "03"): 2,
            ("ATLAS_DECK", "05"): 3, ("ATLAS_DECK", "09"): 9,
            ("BRAND_DECK", "06"): 2, ("BRAND_DECK", "08"): 2,
            ("EDUCATION_DECK", "01"): 1, ("EDUCATION_DECK", "02"): 2,
            ("EDUCATION_DECK", "04"): 2, ("EDUCATION_DECK", "06"): 3,
            ("ENDOWMENT_DECK", "06"): 3, ("ENDOWMENT_DECK", "07"): 2,
            ("ENDOWMENT_DECK", "08"): 1,
            ("GLOBAL_LAUNCH_DECK", "02"): 3, ("GLOBAL_LAUNCH_DECK", "03"): 2,
            ("GLOBAL_LAUNCH_DECK", "07"): 1, ("GLOBAL_LAUNCH_DECK", "09"): 7,
            ("GOVERNMENT_DECK", "04"): 2, ("GOVERNMENT_DECK", "05"): 2,
            ("GOVERNMENT_DECK", "06"): 1,
            ("HEALTHCARE_DECK", "01"): 1, ("HEALTHCARE_DECK", "02"): 4,
            ("HEALTHCARE_DECK", "03"): 5, ("HEALTHCARE_DECK", "06"): 2,
            ("HEALTHCARE_DECK", "09"): 4,
            ("INVESTOR_DECK", "02"): 4, ("INVESTOR_DECK", "04"): 2,
            ("INVESTOR_DECK", "06"): 2,
        }
        key = (deck, number)
        shapes = {shape.name: shape for shape in slide.shapes}
        ids = {str(shape.shape_id): shape.name for shape in slide.shapes}
        connectors = [shape for shape in slide.shapes if shape._element.tag.endswith("}cxnSp")]
        self.assertEqual(len(connectors), expected_counts.get(key, 0), key)
        pairs = set()
        undirected = key in {("ATLAS_DECK", "01"), ("ATLAS_DECK", "05"),
                             ("INVESTOR_DECK", "02"), ("EDUCATION_DECK", "01"),
                             ("HEALTHCARE_DECK", "01"), ("BRAND_DECK", "08")}
        for connector in connectors:
            start = connector._element.xpath(".//a:stCxn")[0].get("id")
            end = connector._element.xpath(".//a:endCxn")[0].get("id")
            self.assertIn(start, ids)
            self.assertIn(end, ids)
            pairs.add((ids[start], ids[end]))
            arrows = connector._element.xpath(".//a:tailEnd")
            self.assertEqual(bool(arrows), not undirected)
            if arrows:
                self.assertEqual(arrows[0].get("type"), "triangle")
        self.assertLessEqual(len({connector.line.width for connector in connectors}), 1)
        if key in {("GLOBAL_LAUNCH_DECK", "03"), ("GOVERNMENT_DECK", "06")}:
            self.assertTrue(all("visual-isolated" not in pair for pair in pairs))
            self.assertIn(("visual-node-1", "visual-node-2"), pairs)
        if key in {("GLOBAL_LAUNCH_DECK", "07"), ("ENDOWMENT_DECK", "08")}:
            self.assertEqual(pairs, {("visual-observer", "visual-evidence")})
            self.assertEqual(len([name for name in shapes if name.startswith("visual-actor-lane-")]), 4)
        if key == ("EDUCATION_DECK", "06"):
            self.assertEqual(pairs, {("visual-node-0", f"visual-node-{index}") for index in (1, 2, 3)})
            branches = [shapes[f"visual-node-{index}"] for index in (1, 2, 3)]
            self.assertEqual(len({(shape.left, shape.width, shape.height) for shape in branches}), 1)
            self.assertTrue(all(first.top + first.height < second.top
                                for first, second in zip(branches, branches[1:])))
        if key == ("HEALTHCARE_DECK", "02"):
            self.assertEqual(pairs, {(f"visual-node-{index}", "visual-node-4") for index in range(4)})
            sources = [shapes[f"visual-node-{index}"] for index in range(4)]
            self.assertEqual(len({(shape.top, shape.width, shape.height) for shape in sources}), 1)
            self.assertEqual(shapes["visual-node-4"].auto_shape_type, MSO_SHAPE.FLOWCHART_PREDEFINED_PROCESS)
        if key == ("HEALTHCARE_DECK", "03"):
            self.assertIn(("visual-node-3", "visual-stop-3"), pairs)
            self.assertNotIn(("visual-node-4", "visual-stop-3"), pairs)
            self.assertEqual(shapes["visual-stop-3-text"].text.replace("\n", " "), "Unresolved: retain for review")
        if key in {("ATLAS_DECK", "09"), ("GLOBAL_LAUNCH_DECK", "09")}:
            count = 5 if deck == "ATLAS_DECK" else 4
            for index in range(count):
                self.assertIn((f"visual-node-{index}", f"visual-stop-{index}"), pairs)
            for index in range(count - 1):
                self.assertIn((f"visual-node-{index}", f"visual-node-{index + 1}"), pairs)
        if key == ("GOVERNMENT_DECK", "04"):
            for index in (0, 1):
                self.assertEqual(shapes[f"visual-node-{index}"].auto_shape_type, MSO_SHAPE.FLOWCHART_PREDEFINED_PROCESS)
        if key == ("GLOBAL_LAUNCH_DECK", "02"):
            self.assertEqual(shapes["visual-unconnected-note-hatch"].fill.type, MSO_FILL.PATTERNED)
            self.assertTrue(all("visual-unconnected-note-hatch" not in pair for pair in pairs))
        if key == ("ATLAS_DECK", "04"):
            swatches = [shapes[f"visual-swatch-{index}"] for index in range(3)]
            self.assertEqual(len({(shape.width, shape.height, shape.top) for shape in swatches}), 1)
            self.assertEqual([shape.fill.type for shape in swatches], [MSO_FILL.SOLID, MSO_FILL.PATTERNED, MSO_FILL.PATTERNED])
            self.assertEqual(shapes["visual-swatch-label-0"].text.replace("\n", " "), "Observed zero: valid measurement")
            self.assertEqual(shapes["visual-swatch-label-1"].text.replace("\n", " "), "Missing value: unavailable")
            self.assertEqual(shapes["visual-swatch-label-2"].text.replace("\n", " "), "Entity absent: no record")
        if key == ("HEALTHCARE_DECK", "06"):
            self.assertEqual(shapes["visual-status-swatch-0"].fill.type, MSO_FILL.SOLID)
            self.assertEqual(shapes["visual-status-swatch-1"].fill.type, MSO_FILL.PATTERNED)
            self.assertLess(shapes["visual-status-label-0"].left, shapes["visual-status-label-1"].left)
        if key == ("BRAND_DECK", "03"):
            import brand

            swatches = [shapes[f"visual-swatch-{index}"] for index in range(10)]
            self.assertEqual(len({(shape.width, shape.height) for shape in swatches}), 1)
            for index, swatch in enumerate(swatches):
                token, hex_value = shapes[f"visual-swatch-label-{index}"].text.splitlines()
                self.assertEqual(hex_value, brand.HEX[token.lower()])
                self.assertEqual(str(swatch.fill.fore_color.rgb).lower(), hex_value[1:])
        if key == ("BRAND_DECK", "01"):
            self.assertEqual(str(slide.background.fill.fore_color.rgb), "0C2C25")
            self.assertEqual(str(shapes["visual-cover-0"].text_frame.paragraphs[0].runs[0].font.color.rgb), "FFFDF8")
        if key == ("GOVERNMENT_DECK", "09"):
            blanks = [shape for name, shape in shapes.items() if name.startswith("visual-unassigned-")]
            self.assertGreater(len(blanks), 0)
            self.assertTrue(all(shape.fill.type == MSO_FILL.PATTERNED and not shape.text for shape in blanks))
        if number == "10":
            self.assertIn("visual-review-options", shapes)
            self.assertTrue(any(name.startswith("visual-question-") for name in shapes))
        self.assertFalse(any(shape._element.tag.endswith(("}pic", "}graphicFrame")) for shape in slide.shapes))

    def test_all_eight_manuscripts_execute_source_visuals_with_valid_layouts(self):
        from pptx import Presentation

        with tempfile.TemporaryDirectory() as directory:
            for name in exporter.DECK_NAMES:
                with self.subTest(deck=name):
                    source = exporter.ROOT / "24_Presentations" / (name + ".md")
                    text = source.read_text(encoding="utf-8")
                    manuscript = exporter.parse_slides(text)
                    output = Path(directory) / (name + ".pptx")
                    result = exporter.render_pptx(text, exporter.blocks(text), source, output,
                                                  exporter.ROOT, exporter.digest(source.read_bytes()))
                    exporter.validate_pptx(output)
                    presentation = Presentation(output)
                    visuals = [record for record in result["slide_map"] if "; visual " in record["kind"]]
                    self.assertEqual({record["manuscript_slide"] for record in visuals},
                                     {item.number for item in manuscript})
                    for record in visuals:
                        slide = presentation.slides[record["slide"] - 1]
                        item = manuscript[int(record["manuscript_slide"]) - 1]
                        self.assertIn(item.visual, slide.notes_slide.notes_text_frame.text)
                        self.assertIn(item.notes, slide.notes_slide.notes_text_frame.text)
                        self.assertIn(item.copy, slide.notes_slide.notes_text_frame.text)
                        self.assertIn(item.evidence, slide.notes_slide.notes_text_frame.text)
                        footer = next(shape.text for shape in slide.shapes if shape.name == "evidence-footer")
                        self.assertIn(" ".join(item.evidence.split()), " ".join(footer.split()))
                        self.assertTrue(any(shape.name.startswith("visual-") for shape in slide.shapes))
                        self.assertTrue(all(shape.width >= 0 and shape.height >= 0 for shape in slide.shapes))
                        self.assert_visual_relationships(name, item.number, slide)
                    for item in manuscript:
                        copy = [presentation.slides[record["slide"] - 1] for record in result["slide_map"]
                                if record["manuscript_slide"] == item.number and "; copy " in record["kind"]]
                        actual = " ".join(shape.text for slide in copy for shape in slide.shapes if shape.name == "body")
                        expected = " ".join(exporter.projected_paragraphs(item.copy))
                        self.assertEqual(" ".join(actual.split()), " ".join(expected.split()))
                    if name in {"GOVERNMENT_DECK", "INVESTOR_DECK"}:
                        register_slides = [presentation.slides[record["slide"] - 1] for record in visuals
                                           if record["manuscript_slide"] == "03"]
                        keys = [shape.text for slide in register_slides for shape in slide.shapes
                                if re.fullmatch(r"visual-cell-\d+-0", shape.name)]
                        prefix, count = ("CE", 8) if name == "GOVERNMENT_DECK" else ("FUND", 5)
                        self.assertEqual(keys, [f"{prefix}-{index:02d}" for index in range(1, count + 1)])
                    if name == "ATLAS_DECK":
                        before = output.read_bytes()
                        exporter.render_pptx(text, exporter.blocks(text), source, output,
                                             exporter.ROOT, exporter.digest(source.read_bytes()))
                        self.assertEqual(before, output.read_bytes())

    def test_known_plan_rejects_changed_source_labels_and_unknown_briefs_are_not_inferred(self):
        source = exporter.ROOT / "24_Presentations/EDUCATION_DECK.md"
        slide = exporter.parse_slides(source.read_text(encoding="utf-8"))[5]
        with self.assertRaisesRegex(ValueError, "no longer matches manuscript"):
            exporter.visual_plan(replace(slide, visual=slide.visual.replace("Defined cohort", "Changed entity")), "EDUCATION_DECK")
        self.assertIsNone(exporter.visual_plan(slide, "UNMAPPED_DECK"))

    def test_bounds_validator_checks_empty_decorations_and_connectors(self):
        from pptx import Presentation
        from pptx.util import Pt

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, output = root / "fixture.md", root / "fixture.pptx"
            source.write_text(MANUSCRIPT, encoding="utf-8")
            exporter.render_pptx(MANUSCRIPT, exporter.blocks(MANUSCRIPT), source, output, root, "a" * 64)
            presentation = Presentation(output)
            slide = presentation.slides[0]
            canvas = exporter.VisualCanvas(slide, None, "Geometry negative control")
            inside = canvas.shape("inside", 42, 390, 20, 10)
            outside = canvas.shape("outside", 940, 390, 40, 10, hatch=True)
            presentation.save(output)
            with self.assertRaisesRegex(ValueError, "outside canvas"):
                exporter.validate_pptx(output)
            outside.left = Pt(70)
            connector = canvas.connect("out-of-bounds-connector", inside, outside)
            connector.left = Pt(-10)
            presentation.save(output)
            with self.assertRaisesRegex(ValueError, "out-of-bounds-connector.*outside canvas"):
                exporter.validate_pptx(output)

    def test_native_diagram_primitives_attach_arrows_and_keep_nonnegative_geometry(self):
        from pptx import Presentation
        from pptx.enum.dml import MSO_FILL

        presentation = Presentation()
        slide = presentation.slides.add_slide(presentation.slide_layouts[6])
        canvas = exporter.VisualCanvas(slide, None, "Defined cohort branches; no counts encoded")
        cohort = canvas.shape("cohort", 42, 240, 220, 70)
        assessed = canvas.shape("assessed", 500, 150, 220, 70)
        missing = canvas.shape("missing", 500, 330, 220, 70, hatch=True)
        for target in (assessed, missing):
            arrow = canvas.connect("branch-" + target.name, cohort, target)
            self.assertGreaterEqual(arrow.width, 0)
            self.assertGreaterEqual(arrow.height, 0)
            self.assertEqual(arrow._element.xpath(".//a:stCxn")[0].get("id"), str(cohort.shape_id))
            self.assertEqual(arrow._element.xpath(".//a:endCxn")[0].get("id"), str(target.shape_id))
            self.assertEqual(arrow._element.xpath(".//a:tailEnd")[0].get("type"), "triangle")
        self.assertEqual(missing.fill.type, MSO_FILL.PATTERNED)
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "geometry.pptx"
            presentation.save(output)
            restored = Presentation(output)
            self.assertEqual(len(restored.slides[0].shapes), 5)
            self.assertTrue(all(shape.width >= 0 and shape.height >= 0
                                for shape in restored.slides[0].shapes))

    def test_slide_contract_preserves_notes_and_excludes_appendix(self):
        slides = exporter.parse_slides(MANUSCRIPT)
        self.assertEqual(len(slides), 1)
        self.assertEqual(slides[0].number, "01")
        self.assertEqual(slides[0].notes, "These notes must survive the export in full.")
        self.assertNotIn("Not slide content", slides[0].evidence)

    def test_invalid_slide_contract_fails(self):
        for text in (MANUSCRIPT.replace("**Speaker notes:**", "Notes:"),
                     MANUSCRIPT.replace("Slide 01", "Slide 02"),
                     MANUSCRIPT + MANUSCRIPT):
            with self.assertRaises(ValueError):
                exporter.parse_slides(text)

    def test_source_discovery_excludes_outputs_and_tooling(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in ("01_A/A.md", "00_Root.md", "exports/html/no.md", "_tooling/no.md", ".cache/no.md"):
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("# DRAFT", encoding="utf-8")
            self.assertEqual([path.relative_to(root).as_posix() for path in exporter.source_documents(root)],
                             ["00_Root.md", "01_A/A.md"])

    def test_safe_links_are_relative_and_unsafe_links_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            source = root / "01_A" / "A.md"
            output = root / "exports/html/01_A/A.html"
            self.assertEqual(exporter.safe_link("../02_B/Two%20Words.md#scope", source, output, root),
                             "../02_B/Two%20Words.html#scope")
            for target in ("javascript:alert(1)", "data:text/html,bad", "//bad.test/a",
                           "../../outside.md", "%2F%2Fbad.test", "https://good.test/%0Abad"):
                self.assertIsNone(exporter.safe_link(target, source, output, root))

    def test_csv_prevents_formula_execution_without_changing_json_values(self):
        row = {"name": "=CMD()", "status": None}
        self.assertEqual(exporter.csv_text([row], ["name", "status"]), "name,status\n'=CMD(),\n")
        self.assertEqual(row["name"], "=CMD()")

    def test_document_renderers_preserve_structure_and_escape_html(self):
        from docx import Document

        fixture = MANUSCRIPT + '\n## Details\n\n- **Bold** item\n  - Nested\n\n3. Third\n4. Fourth\n\n> Quotation\n\n<script>alert(1)</script>\n\n[unsafe](javascript:alert(2))\n\n```html\n<img onerror="bad()">\n```\n'
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            source = root / "source.md"
            source.write_text(fixture, encoding="utf-8")
            outputs = root / "exports"
            outputs.mkdir()
            nodes = exporter.blocks(fixture)
            exporter.assign_headings(nodes)
            self.assertEqual(exporter.metadata(nodes)["Version"], "1.2.3")
            html_path, docx_path = outputs / "source.html", outputs / "source.docx"
            sha256 = exporter.digest(source.read_bytes())
            exporter.render_html(nodes, source, html_path, root, sha256)
            exporter.render_docx(nodes, source, docx_path, root, sha256)
            page = html_path.read_text(encoding="utf-8")
            for expected in ('<table>', '<th scope="col">', '<ul>', '<ol start="3">', '<blockquote>', '&lt;script&gt;', 'default-src'):
                self.assertIn(expected, page)
            self.assertNotIn('<script>', page)
            self.assertNotIn('href="javascript:', page)
            document = Document(docx_path)
            self.assertEqual(len(document.tables), 2)
            self.assertEqual(document.tables[0].cell(1, 1).text, "1.2.3")
            self.assertTrue(any(paragraph.style.name == "Heading 2" for paragraph in document.paragraphs))
            self.assertTrue(any(run.bold for paragraph in document.paragraphs for run in paragraph.runs))
            with zipfile.ZipFile(docx_path) as archive:
                self.assertIsNone(archive.testzip())
                self.assertIn(b'w:tblHeader', archive.read('word/document.xml'))
                self.assertIn(b'w:numPr', archive.read('word/document.xml'))
                self.assertIn(b'w:val="3"', archive.read('word/numbering.xml'))
            original = docx_path.read_bytes()
            exporter.render_docx(nodes, source, docx_path, root, sha256)
            self.assertEqual(original, docx_path.read_bytes())
            self.assertEqual(source.read_text(encoding="utf-8"), fixture)

    def test_powerpoint_is_editable_has_notes_sources_and_repeatable_bytes(self):
        from pptx import Presentation

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            source = root / "24_Presentations" / "FIXTURE_DECK.md"
            source.parent.mkdir()
            source.write_text(MANUSCRIPT, encoding="utf-8")
            charter = root / "00_Governance/Charter.md"
            charter.parent.mkdir()
            charter.write_text("# Charter\n\nDRAFT", encoding="utf-8")
            output = root / "exports/pptx/FIXTURE.pptx"
            output.parent.mkdir(parents=True)
            nodes = exporter.blocks(MANUSCRIPT)
            sha256 = exporter.digest(source.read_bytes())
            result = exporter.render_pptx(MANUSCRIPT, nodes, source, output, root, sha256)
            self.assertEqual(result["manuscript_slides"], 1)
            self.assertGreater(result["rendered_slides"], 1)
            validation = exporter.validate_pptx(output)
            self.assertEqual(validation["text_bounds"], "PASS")
            presentation = Presentation(output)
            texts = "\n".join(shape.text for slide in presentation.slides for shape in slide.shapes if shape.has_text_frame)
            self.assertIn("Programme design, not delivery.", texts)
            self.assertIn("Source Reference: C", texts)
            self.assertIn("Source", texts)
            notes = presentation.slides[0].notes_slide.notes_text_frame.text
            self.assertIn("These notes must survive the export in full.", notes)
            self.assertIn("00_Governance/Charter.md", notes)
            original = output.read_bytes()
            exporter.render_pptx(MANUSCRIPT, nodes, source, output, root, sha256)
            self.assertEqual(original, output.read_bytes())
            self.assertEqual(source.read_text(encoding="utf-8"), MANUSCRIPT)

    def test_powerpoint_bounds_validator_detects_overflow_and_overlap(self):
        from pptx import Presentation
        from pptx.util import Pt

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            source = root / "24_Presentations/Fixture.md"
            source.parent.mkdir()
            source.write_text(MANUSCRIPT, encoding="utf-8")
            output = root / "Fixture.pptx"
            exporter.render_pptx(MANUSCRIPT, exporter.blocks(MANUSCRIPT), source, output, root, "a" * 64)
            presentation = Presentation(output)
            body = next(shape for shape in presentation.slides[0].shapes if shape.name == "body")
            body.width = Pt(20)
            presentation.save(output)
            with self.assertRaisesRegex(ValueError, "horizontal text overflow"):
                exporter.validate_pptx(output)
            body.width = Pt(876)
            body.top = Pt(54)
            presentation.save(output)
            with self.assertRaisesRegex(ValueError, "overlapping text boxes"):
                exporter.validate_pptx(output)

    def test_pagination_preserves_all_words_and_splits_long_tokens(self):
        text = " ".join(f"word{index}" for index in range(100))
        pages = exporter.paginate([text], 220, 24, 4)
        self.assertGreater(len(pages), 1)
        self.assertEqual(" ".join(line for page in pages for line in page), text)
        self.assertTrue(all(len(page) <= 4 for page in pages))
        token = "x" * 150
        self.assertEqual("".join(exporter.wrapped_lines(token, 100, 24)), token)

    def test_batch_inventory_is_deterministic_and_scoped(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            source = root / "01_Founding/Source.md"
            source.parent.mkdir()
            source.write_text('# Source\n\n| Field | Value |\n|---|---|\n| Status | DRAFT |\n\n## Scope\n\n- First\n- Second\n', encoding="utf-8")
            other = root / "exports/pdf/existing.pdf"
            other.parent.mkdir(parents=True)
            other.write_bytes(b"Other worker owns this file")
            original_source = source.read_bytes()
            result = exporter.export_all(root, require_eight_decks=False)
            self.assertEqual(result["documents"], 1)
            self.assertEqual(result["pptx"], 0)
            inventory_path = root / "exports/json/document_inventory.json"
            inventory = json.loads(inventory_path.read_text(encoding="utf-8"))
            self.assertEqual(inventory["documents"][0]["source_sha256"], exporter.digest(original_source))
            self.assertEqual(inventory["documents"][0]["outputs"]["docx"]["path"], "exports/docx/01_Founding/Source.docx")
            before = {path.relative_to(root).as_posix(): path.read_bytes() for path in root.rglob("*") if path.is_file()}
            exporter.export_all(root, require_eight_decks=False)
            after = {path.relative_to(root).as_posix(): path.read_bytes() for path in root.rglob("*") if path.is_file()}
            self.assertEqual(before, after)
            self.assertEqual(source.read_bytes(), original_source)
            self.assertEqual(other.read_bytes(), b"Other worker owns this file")

    def test_missing_decks_fail_before_any_outputs_are_created(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "Source.md").write_text("# Source", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "eight"):
                exporter.export_all(root)
            self.assertFalse((root / "exports").exists())

    def test_html_validator_rejects_executable_markup(self):
        for value in ('<script>bad()</script>', '<iframe src="bad"></iframe>', '<p onclick="bad()">Text</p>', '<a href="javascript:bad()">Bad</a>'):
            with self.assertRaises(ValueError):
                exporter.HTMLAudit().feed(value)

    def test_repository_citations_remain_linked_without_widening_write_scope(self):
        with tempfile.TemporaryDirectory() as directory:
            repository = Path(directory).resolve()
            (repository / "AGENTS.md").write_text("# Test marker", encoding="utf-8")
            root = repository / "AFRA_GLOBAL"
            root.mkdir()
            source = root / "01_Founding/Source.md"
            output = root / "exports/html/01_Founding/Source.html"
            self.assertEqual(exporter.safe_link("../../AGENTS.md", source, output, root), "../../../../AGENTS.md")
            self.assertIsNone(exporter.safe_link("../../../outside.md", source, output, root))


if __name__ == "__main__":
    unittest.main()