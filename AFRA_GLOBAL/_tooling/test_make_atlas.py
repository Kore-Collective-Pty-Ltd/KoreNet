"""Focused atlas source-generation checks; outputs stay in temporary directories."""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import make_atlas as atlas


class AtlasTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.payloads = {code: atlas.load(code) for code, _, _ in atlas.SERIES}
        cls.data = {
            code: atlas.latest(payload) for code, payload in cls.payloads.items()
        }
        cls.names = {record["iso3"]: record["name"] for record in atlas.R.countries()}

    def render(self, continent, data=None):
        with tempfile.TemporaryDirectory() as temporary:
            with patch.object(atlas, "OUT", Path(temporary)):
                path, _, _ = atlas.build(
                    continent, "ATLAS.md", self.data if data is None else data,
                    self.names, self.payloads["SP.POP.TOTL"]["vintage"],
                )
                return path.read_text(encoding="utf-8")

    def test_country_tables_have_explicit_matching_headings(self):
        for continent, _ in atlas.VOLUMES:
            with self.subTest(continent=continent):
                text = self.render(continent).split("## 3. COUNTRY TABLE", 1)[1]
                table = [line for line in text.split("## 4.", 1)[0].splitlines()
                         if line.startswith("|")]
                header = [cell.strip() for cell in table[0].strip("|").split("|")]
                self.assertEqual(header, ["Country", "ISO"] + [
                    label for _, label, _ in atlas.SERIES
                ])
                for line in table:
                    self.assertEqual(len(line.strip("|").split("|")), 8)
                self.assertIn("Population (persons)", header)
                self.assertIn("GDP per capita (current US$)", header)
                self.assertIn("Consumer price inflation (annual %)", header)

    def test_empty_country_table_has_same_width(self):
        text = self.render("Africa", {code: {} for code, _, _ in atlas.SERIES})
        row = next(line for line in text.splitlines() if "_No data held" in line)
        self.assertEqual(len(row.strip("|").split("|")), 8)

    def test_south_africa_values_and_years_come_from_json(self):
        text = self.render("Africa")
        row = next(line for line in text.splitlines() if "| `ZAF` |" in line)
        for code, _, spec in atlas.SERIES:
            records = [record for record in self.payloads[code]["data"]
                       if record["iso3"] == "ZAF" and record["value"] is not None]
            record = max(records, key=lambda record: record["year"])
            self.assertIn(f"{spec.format(record['value'])} ({record['year']})", row)

    def test_comparison_does_not_claim_causation_accuracy_or_permission(self):
        text = self.render("Africa")
        note = text.split("## 7.", 1)[1].split("## DEPENDENCIES", 1)[0]
        self.assertIn("unequal reference", note)
        self.assertIn("**Explanation: `UNVERIFIED`.**", note)
        self.assertIn("not an independently", note)
        self.assertIn("not evidence of", note)
        self.assertIn("../34_Data/licensed/SP.POP.TOTL.json", note)
        self.assertNotIn("63,520,000", note)
        self.assertNotIn("this points to", note)
        self.assertNotIn("`DISPUTED`", note)


    def test_provenance_is_recorded_not_assumed_verified(self):
        text = self.render("Africa")
        for code, payload in self.payloads.items():
            self.assertIn(f"../34_Data/licensed/{code}.json", text)
            self.assertIn(payload["series_name"], text)
            self.assertIn(payload["vintage"], text)
        self.assertNotIn("| Classification | `VERIFIED` |", text)
        with patch.object(atlas, "load", return_value={"series_name": "Recorded | name"}):
            table = atlas.source_table(["SP.POP.TOTL"])
        self.assertIn("Recorded &#124; name", table)
        self.assertIn("| UNSET | UNSET | UNSET |", table)

    def test_volume_only_run_writes_only_owned_volumes_and_is_repeatable(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary)
            register = output / "SOURCE_LICENCE_REGISTER.md"
            register.write_text("Preserve existing user content", encoding="utf-8")
            with patch.object(atlas, "OUT", output), patch.object(
                atlas, "build_licence_register", side_effect=AssertionError("Out of scope")
            ):
                with contextlib.redirect_stdout(io.StringIO()) as captured:
                    self.assertEqual(atlas.main(["--volumes-only"]), 0)
                report = json.loads(captured.getvalue())
                self.assertEqual(report["status"], "OK")
                expected = {filename for _, filename in atlas.VOLUMES} | {"GLOBAL_ATLAS.md"}
                self.assertEqual({item["file"] for item in report["outputs"]}, expected)
                before = {path.name: path.read_bytes() for path in output.iterdir()}
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(atlas.main(["--volumes-only"]), 0)
                self.assertEqual(before, {path.name: path.read_bytes() for path in output.iterdir()})
                self.assertEqual(set(before), expected | {register.name})

    def test_global_counts_totals_and_years_match_records(self):
        with tempfile.TemporaryDirectory() as temporary:
            with patch.object(atlas, "OUT", Path(temporary)):
                path = atlas.build_global(self.data, self.names, self.payloads["SP.POP.TOTL"]["vintage"])
                text = path.read_text(encoding="utf-8")
        self.assertIn("Population sum (persons)", text)
        self.assertIn("Observation years represented", text)
        for continent, _ in atlas.VOLUMES:
            row = next(line for line in text.splitlines() if line.startswith(f"| **{continent}**"))
            cells = [cell.strip() for cell in row.strip("|").split("|")]
            members = atlas.R.CONTINENTS[continent]
            records = [max(
                (record for record in self.payloads["SP.POP.TOTL"]["data"]
                 if record["iso3"] == iso and record["value"] is not None),
                key=lambda record: record["year"], default=None,
            ) for iso in members]
            available = [record for record in records if record is not None]
            self.assertEqual(cells[1:4], [str(len(members)), str(len(available)), str(len(members) - len(available))])
            self.assertEqual(cells[4], f"{sum(record['value'] for record in available):,.0f}")
            self.assertEqual(cells[5], ", ".join(str(year) for year in sorted({record["year"] for record in available})))


if __name__ == "__main__":
    unittest.main()