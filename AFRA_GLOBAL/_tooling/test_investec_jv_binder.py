"""Independent integrity, arithmetic and publication checks for the JV binder."""

import csv
import hashlib
import json
import unittest
from decimal import Decimal

import pymupdf

import build_investec_jv_binder as publication


class InvestecBinderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = json.loads((publication.OUT / "BUILD_MANIFEST.json").read_text(encoding="utf-8"))

    def test_output_and_source_hashes(self):
        for record in self.manifest["outputs"].values():
            self.assertEqual(hashlib.sha256(publication.Path(record["path"]).read_bytes()).hexdigest(), record["sha256"])
        for key, record in self.manifest["sources"].items():
            if key != "U":
                self.assertEqual(hashlib.sha256(publication.Path(record["path"]).read_bytes()).hexdigest(), record["sha256"])

    def test_commercial_arithmetic(self):
        expected = [("Investec", 7), ("SARB / Government", 5), ("Kore Collective", 5),
                ("Perpetual Trade", 5), ("Mandate", 3), ("KoreNation", 3),
                ("Support Staff", 1), ("Everyone Else", 1)]
        self.assertEqual(publication.ALLOCATIONS, expected)
        rates = [rate for _, rate in expected]
        base = Decimal(500_000_000)
        pool = base * 130 / 100
        remainder = pool
        for rate in rates:
            remainder -= base * rate / 100
        self.assertEqual(sum(rates), 30)
        self.assertEqual(remainder, Decimal(self.manifest["calculations"]["residual_usd"]))
        self.assertEqual(base - remainder, Decimal(0))
        self.assertEqual(remainder / base, Decimal(1))
        self.assertEqual(pool - remainder, Decimal(150_000_000))
        self.assertEqual(self.manifest["calculations"]["allocation_base"], "B")
        self.assertEqual(Decimal(self.manifest["calculations"]["proposed_available_principal_usd"]), base)
        self.assertEqual(remainder, base)
        self.assertNotIn("principal_draw_usd", self.manifest["calculations"])
        self.assertNotIn("post_draw_residual_usd", self.manifest["calculations"])
        self.assertEqual(Decimal(self.manifest["calculations"]["kore_collective_combined_principal_and_allocation_usd"]), base * Decimal("1.05"))
        for entry, (recipient, rate) in zip(self.manifest["calculations"]["allocations"], expected):
            self.assertEqual(entry["recipient"], recipient)
            self.assertEqual(entry["percent_of_B"], rate)
            self.assertEqual(Decimal(entry["illustrative_usd"]), base * rate / 100)

    def test_country_inventory_preserved(self):
        source = json.loads((publication.REPO / publication.SOURCES["C"]).read_text(encoding="utf-8-sig"))
        with pymupdf.open(publication.OUT / "INVESTEC_KORE_EXECUTIVE_PROPOSAL.pdf") as document:
            country_text = " ".join(page.get_text() for page in document if "Country proposal inventory /" in page.get_text())
        country_text = " ".join(country_text.split())
        self.assertEqual(len(source["packs"]), 197)
        self.assertEqual(len({row["iso2"] for row in source["packs"]}), 197)
        for row in source["packs"]:
            self.assertIn(row["country"] + " / " + row["iso2"], country_text)
            self.assertIn(publication.money(row["proposedGrantUsd"]), country_text)
        self.assertIn("NO FUNDS COMMITTED OR DISBURSED", country_text)

    def test_ncd_safe_fields_match_source(self):
        source = json.loads((publication.REPO / publication.SOURCES["N"]).read_text(encoding="utf-8-sig"), parse_float=Decimal)
        with (publication.OUT / "CORPORATE_NCD_CANDIDATE_INVENTORY.csv").open(encoding="utf-8", newline="") as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual(len(rows), len(source["instruments"]))
        self.assertEqual(len(rows), 47)
        for row, original in zip(rows, source["instruments"]):
            self.assertEqual(row["issuer_as_recorded"], original["issuer"])
            self.assertEqual(Decimal(row["principal_as_recorded"]), Decimal(str(original["principal"])))
            self.assertEqual(row["currency"], original["currency"])
            self.assertEqual(row["status_as_recorded"], original["status"])
            self.assertNotIn("holder", row)
            self.assertNotIn("isin", row)

    def test_core_terms_and_limitations_present(self):
        with pymupdf.open(publication.OUT / "INVESTEC_KORE_EXECUTIVE_PROPOSAL.pdf") as document:
            text = " ".join(page.get_text() for page in document)
        text = " ".join(text.split())
        for term in ["US$10 million", "US$500 million", "51%", "49%", "camt.053", "MT940", "130%",
                     "US$500m available", "30% of B", "US$525m", "available for disposal", "No immediate outward payment is assumed", "15%", "40%", "300 kingdoms", "600 billion", "100 trillion", "20%",
                     "Ajax", "ClearBank", "ABN AMRO", "Microsoft", "KoreOne", "China", "ACB",
                     "Genesis", "50%", "60%", "US$300 million", "derecognition",
                     "Existing credit-line alternative", "An undrawn facility is borrowing capacity", "actual drawable facility amount",
                     "Exact original not identified", "candidate internal snapshot", "NO FUNDS COMMITTED OR DISBURSED"]:
            self.assertTrue(term in text, f"Required phrase missing: {term}")
        self.assertIn("does not amend", text)
        self.assertTrue("Not an agreement, balance confirmation, bank instrument or regulatory approval." in text,
                "Cover disclaimer missing")
        for stale in ["92.3%", "29% of P", "71% of P", "US$188.5m", "US$461.5m", "residual shortfall", "2% KoreNation", "130% placed. 100% retained.", "US$0 left in this pool", "US$500m draw. US$150m allocated."]:
            self.assertNotIn(stale, text)

    def test_allocation_table_and_brand_hierarchy(self):
        with pymupdf.open(publication.OUT / "INVESTEC_KORE_EXECUTIVE_PROPOSAL.pdf") as document:
            for page in document:
                spans = [span for block in page.get_text("dict")["blocks"] if "lines" in block
                         for line in block["lines"] for span in line["spans"]]
                header = [span for span in spans if span["bbox"][1] < 55]
                primary = next(span for span in header if span["text"] == "KoreNation")
                secondary = next(span for span in header if span["text"] == "KORE COLLECTIVE")
                self.assertGreater(primary["size"], secondary["size"])
                self.assertLess(primary["bbox"][0], secondary["bbox"][0])
                if "Allocation arithmetic, made explicit" in page.get_text():
                    text = " ".join(page.get_text().split())
                    for recipient, rate in publication.ALLOCATIONS:
                        self.assertIn(f"{recipient} {rate}% {publication.money(Decimal(500000000) * rate / 100)}", text)
            self.assertEqual(self.manifest["branding"]["primary"], "KoreNation")
            self.assertEqual(publication.NAVY, "#062957")
            self.assertEqual(publication.FOREST, "#084C91")
            self.assertEqual(publication.GOLD, "#D4AF37")

    def test_supplied_brand_assets_embedded(self):
        for name, record in self.manifest["branding"]["assets"].items():
            self.assertEqual(hashlib.sha256(publication.Path(record["path"]).read_bytes()).hexdigest(), record["sha256"])
            self.assertIn(name, {"logo", "crest", "seal"})
        with pymupdf.open(publication.OUT / "INVESTEC_KORE_EXECUTIVE_PROPOSAL.pdf") as document:
            self.assertGreaterEqual(len(document[0].get_images()), 3)
            for page in document:
                images = [block for block in page.get_text("dict")["blocks"] if block["type"] == 1]
                self.assertGreaterEqual(len(images), 2)
                for image in images:
                    self.assertTrue(page.rect.contains(pymupdf.Rect(image["bbox"])))

    def test_credit_alternative_not_cash_or_double_counted(self):
        with pymupdf.open(publication.OUT / "URGENT_USD10M_EXECUTIVE_REQUEST.pdf") as document:
            text = " ".join(" ".join(page.get_text() for page in document).split())
        self.assertIn("credit line confirmed drawable", text)
        self.assertIn("alternatives, not cumulative amounts", text)
        self.assertIn("undrawn credit is not deposited cash", text)
        self.assertEqual(len(self.manifest["calculations"]["liquidity_alternatives"]), 2)
        self.assertIn("undrawn line does not fund", self.manifest["calculations"]["allocation_funding"])

    def test_all_authored_page_geometry(self):
        for filename in ["INVESTEC_KORE_EXECUTIVE_PROPOSAL.pdf", "URGENT_USD10M_EXECUTIVE_REQUEST.pdf"]:
            with pymupdf.open(publication.OUT / filename) as document:
                for page in document:
                    spans = [span for block in page.get_text("dict")["blocks"] if "lines" in block
                             for line in block["lines"] for span in line["spans"] if span["text"].strip()]
                    self.assertTrue(spans, (filename, page.number))
                    for index, span in enumerate(spans):
                        bounds = pymupdf.Rect(span["bbox"])
                        self.assertTrue(page.rect.contains(bounds), (filename, page.number, span["text"]))
                        for other in spans[index + 1:]:
                            intersection = bounds & pymupdf.Rect(other["bbox"])
                            self.assertLessEqual(intersection.get_area(), 1, (filename, page.number, span["text"], other["text"]))

    def test_original_annexures_and_appended_pages(self):
        with pymupdf.open(publication.OUT / "KORENATION_INVESTEC_SOVEREIGN_BINDER_BLUE_GOLD.pdf") as combined:
            self.assertTrue(combined.get_toc())
            expected = self.manifest["proposal_pages"] + 3
            ack = publication.OUT / "OPENING_FUNDS_ACKNOWLEDGEMENT_ADDENDUM.pdf"
            with pymupdf.open(ack) as document:
                expected += len(document)
            expected += sum(record["pages"] for record in self.manifest["annexures"])
            self.assertEqual(len(combined), expected)
            start = len(combined) - sum(record["pages"] for record in self.manifest["annexures"]) - 1
            for index, record in enumerate(self.manifest["annexures"]):
                original = publication.Path(record["path"])
                copied = publication.Path(record["file"])
                self.assertEqual(original.read_bytes(), copied.read_bytes())
                with pymupdf.open(original) as document:
                    for offset, page in enumerate(document):
                        actual = combined[start + offset]
                        self.assertEqual(page.rect, actual.rect)
                        self.assertEqual(page.get_text(), actual.get_text())
                        self.assertEqual(page.get_pixmap(matrix=pymupdf.Matrix(0.3, 0.3)).digest,
                                         actual.get_pixmap(matrix=pymupdf.Matrix(0.3, 0.3)).digest)
                start += record["pages"] + 1


if __name__ == "__main__":
    unittest.main()