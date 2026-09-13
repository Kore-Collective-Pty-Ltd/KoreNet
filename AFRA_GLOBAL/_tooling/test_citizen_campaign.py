"""Focused checks for the citizen campaign's content and editable exports."""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET

import pymupdf
from pptx import Presentation

import make_citizen_campaign as campaign


class CitizenCampaignTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        campaign.brand.register_fonts()
        cls.posters = [campaign.income(), campaign.healthcare(), campaign.education(),
                       campaign.passport(), campaign.ecosystem()]
        cls.slides = campaign.presentation()

    def test_all_pages_have_proposal_disclosure_and_notes(self):
        self.assertEqual(len(self.posters), 5)
        self.assertEqual(len(self.slides), 12)
        for scene in self.posters + self.slides:
            text = " ".join(element["text"] for element in scene.elements if element["kind"] == "text")
            self.assertIn(campaign.STATUS, text)
            self.assertIn("Subject to funding", text)
            self.assertTrue(scene.notes)
            self.assertTrue(set(scene.source_keys.split()) <= campaign.SOURCES.keys())

    def test_income_is_proposed_and_annual_is_illustrative(self):
        text = " ".join(element.get("text", "") for element in self.posters[0].elements)
        self.assertIn("US$500", text)
        self.assertIn("PER ELIGIBLE PERSON", text)
        self.assertIn("12-month illustration", text)
        self.assertIn("Not an approved annual commitment", text)
        self.assertEqual(sum(500 for _ in range(12)), 6000)

    def test_passport_not_travel_credential(self):
        text = " ".join(element.get("text", "") for element in self.posters[3].elements)
        self.assertIn("NOT A VALID CREDENTIAL", text)
        self.assertIn("Not a border document", text)
        self.assertIn("does not establish citizenship", text)

    def test_text_overflow_is_rejected(self):
        scene = campaign.Scene("negative-control", 1200, 1500)
        with self.assertRaises(AssertionError):
            scene.text(70, 200, "unbreakable" * 200, width=50)
        with self.assertRaises(AssertionError):
            scene.text(70, 1495, "outside page")

    def test_pdf_text_inside_page_and_not_overlapping(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "proof.pdf"
            campaign.render_pdf(self.posters + self.slides, path)
            with pymupdf.open(path) as document:
                self.assertEqual(len(document), 17)
                for page in document:
                    spans = [span for block in page.get_text("dict")["blocks"]
                             if "lines" in block for line in block["lines"] for span in line["spans"]
                             if span["text"].strip()]
                    self.assertTrue(spans)
                    for index, span in enumerate(spans):
                        bounds = pymupdf.Rect(span["bbox"])
                        self.assertTrue(page.rect.contains(bounds), (page.number, span["text"]))
                        for other in spans[index + 1:]:
                            overlap = bounds & pymupdf.Rect(other["bbox"])
                            self.assertLessEqual(overlap.get_area(), 1, (page.number, span["text"], other["text"]))

    def test_powerpoint_native_shapes_and_notes(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "editable.pptx"
            campaign.render_pptx(self.slides, path)
            deck = Presentation(path)
            self.assertEqual(len(deck.slides), 12)
            for page, scene in zip(deck.slides, self.slides):
                text = " ".join(shape.text for shape in page.shapes if shape.has_text_frame)
                self.assertIn(campaign.STATUS, text)
                self.assertIn("Sources:", page.notes_slide.notes_text_frame.text)
                expected_text = [element["text"] for element in scene.elements if element["kind"] == "text" and element["text"]]
                actual_text = [shape.text for shape in page.shapes if shape.has_text_frame and shape.text]
                self.assertEqual(actual_text, expected_text)
                for shape in page.shapes:
                    self.assertGreaterEqual(shape.left, 0)
                    self.assertGreaterEqual(shape.top, 0)
                    self.assertLessEqual(shape.left + shape.width, deck.slide_width)
                    self.assertLessEqual(shape.top + shape.height, deck.slide_height)

    def test_svg_accessibility_and_parsing(self):
        with tempfile.TemporaryDirectory() as temporary:
            for scene in self.posters:
                path = Path(temporary) / (scene.name + ".svg")
                campaign.render_svg(scene, path)
                root = ET.parse(path).getroot()
                self.assertEqual(root.attrib["role"], "img")
                self.assertEqual(root.find("{http://www.w3.org/2000/svg}desc").text, scene.notes)

    def test_published_manifest_hashes(self):
        manifest = json.loads((campaign.OUT / "campaign_manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["monthly_ubi_usd"], 500)
        self.assertEqual(manifest["annual_illustration_usd"], 12 * manifest["monthly_ubi_usd"])
        for name, expected in manifest["files"].items():
            self.assertEqual(hashlib.sha256((campaign.OUT / name).read_bytes()).hexdigest(), expected)
        for key, record in manifest["sources"].items():
            if key != "U":
                self.assertEqual(hashlib.sha256((campaign.ROOT / record["reference"]).read_bytes()).hexdigest(), record["sha256"])


if __name__ == "__main__":
    unittest.main()