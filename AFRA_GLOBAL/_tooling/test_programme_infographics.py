"""Validate rich programme content, graphic exports and disclosure rejection."""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from PIL import Image, ImageStat

import make_programme_infographics as programme


class ProgrammeInfographicTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        programme.campaign.brand.register_fonts()

    def scenes(self):
        return [programme.build_scene(board, number)
                for number, board in enumerate(programme.BOARDS, 1)]

    def test_ten_substantial_multi_topic_compositions(self):
        boards = programme.BOARDS
        self.assertEqual(len(boards), 10)
        self.assertEqual(len({board["name"] for board in boards}), 10)
        self.assertGreaterEqual(len({board["mode"] for board in boards}), 4)
        for board in boards:
            self.assertEqual(len(board["nodes"]), 4)
            self.assertEqual(len(board["sections"]), 4)
            self.assertEqual(len(board["table"]), 4)
            self.assertGreaterEqual(sum(len(body.split()) for _, body in board["sections"]), 150)
            self.assertTrue(set(board["sources"].split()) <= programme.SOURCES.keys())

    def test_all_final_pdf_geometry(self):
        counts = programme.verify(self.scenes(), programme.OUT / "AFRA_AID_programme_explained_10_infographics.pdf")
        self.assertEqual(len(counts), 10)

    def test_missing_disclosure_rejected(self):
        scenes = self.scenes()
        scenes[0].elements = [element for element in scenes[0].elements
                              if element.get("text") != programme.campaign.STATUS]
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "missing-disclosure.pdf"
            programme.campaign.render_pdf(scenes, path)
            with self.assertRaises(AssertionError):
                programme.verify(scenes, path)

    def test_overlapping_text_rejected(self):
        scenes = self.scenes()
        text = next(element for element in scenes[0].elements if element["kind"] == "text")
        scenes[0].elements.append(dict(text))
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "overlap.pdf"
            programme.campaign.render_pdf(scenes, path)
            with self.assertRaisesRegex(AssertionError, "overlap"):
                programme.verify(scenes, path)

    def test_ten_nonblank_images_and_accessible_svg(self):
        for board in programme.BOARDS:
            path = programme.OUT / board["name"]
            with Image.open(path.with_suffix(".png")) as image:
                self.assertEqual(image.size, (2400, 3300))
                self.assertGreater(sum(ImageStat.Stat(image).stddev), 20)
            root = ET.parse(path.with_suffix(".svg")).getroot()
            self.assertEqual(root.attrib["role"], "img")
            self.assertIn("PROPOSED", root.find("{http://www.w3.org/2000/svg}desc").text)
            self.assertIn("SOURCES", path.with_suffix(".txt").read_text(encoding="utf-8"))

    def test_sources_files_and_zip_integrity(self):
        manifest = json.loads((programme.OUT / "source_and_validation_manifest.json").read_text(encoding="utf-8"))
        for name, expected in manifest["files"].items():
            self.assertEqual(hashlib.sha256((programme.OUT / name).read_bytes()).hexdigest(), expected)
        for key, record in manifest["sources"].items():
            if key != "U":
                self.assertEqual(hashlib.sha256((programme.ROOT / record["reference"]).read_bytes()).hexdigest(), record["sha256"])
        self.assertEqual(manifest["annual_illustration"]["usd"], sum([500] * 12))
        with ZipFile(programme.OUT.parent / "AFRA_AID_10_rich_programme_infographics.zip") as bundle:
            self.assertIsNone(bundle.testzip())
            for name in manifest["files"]:
                self.assertEqual(bundle.read(name), (programme.OUT / name).read_bytes())


if __name__ == "__main__":
    unittest.main()