"""SYNTHETIC TEST FIXTURES only. No fixture is a programme financial input."""

import hashlib
import io
import ast
import tempfile
import unittest
import zipfile
from decimal import Decimal
from pathlib import Path

from openpyxl import load_workbook

from export_workbooks import (
    BLOCKED, CONTROLS, MODELS, ROOT, RUN_FIELDS, SCHEMA, build_workbook,
    decimal_waterfall, guarded, libreoffice_path, recalculate_copy, require_decimal,
    workbook_bytes,
)


SYNTHETIC_WATERFALL = {
    "C0": "1000.00", "F0": "1000.00", "Y0": "40.00", "K": "100.00",
    "U": "20.00", "J": "60.00", "pi": "0.03", "Oreq": "10.00",
    "kappa": "0.25", "s": "0.04", "S": "1000.00", "Breq": "30.00",
    "Lfuture": "15.00", "O": "10.00", "D": "30.00",
}
SYNTHETIC_COMMON = {
    "r_real": "0.02", "I_prior": "100", "I_current": "103", "I_base": "100",
    "Vnominal": "1030", "A": "100", "w_1": "0.25",
    "bridge_opening": "100", "bridge_external_in": "20", "bridge_external_out": "10",
    "bridge_valuation": "5", "bridge_translation": "-2", "bridge_closing": "113",
    "delta_r": "-0.01", "delta_pi": "0.02", "stress_fx": "2", "delta_f": "-0.1",
    "stress_cost": "10", "delta_u": "0.2", "availability": "1", "delay": "2",
    "stress_L": "100", "h": "0.25", "reference_metric": "100", "stressed_metric": "80",
}


def independent_waterfall(fixture):
    values = {name: Decimal(text) for name, text in fixture.items()}
    capital_before = sum(values[name] for name in ("C0", "K", "U"))
    floor_before = values["F0"] + values["F0"] * values["pi"] + values["K"]
    yield_before = values["Y0"] + values["J"]
    deficit = max(Decimal("0"), floor_before - capital_before)
    restored = min(deficit, max(Decimal("0"), yield_before))
    if yield_before < 0 or deficit > restored:
        operating = Decimal("0")
        distribution = Decimal("0")
    else:
        operating = min(values["Oreq"], max(Decimal("0"), values["J"]) * values["kappa"], max(Decimal("0"), yield_before - restored))
        distribution = min(values["Breq"], values["s"] * values["S"], max(Decimal("0"), yield_before - restored - operating - values["Lfuture"]))
    result = {"Cpre": capital_before, "Fpre": floor_before, "Ypre": yield_before,
              "H": deficit, "Rpres": restored, "PreservationGap": deficit - restored,
              "Ocapacity": operating, "Dcapacity": distribution,
              "OperatingGap": values["Oreq"] - operating, "BenefitGap": values["Breq"] - distribution}
    if deficit == restored and yield_before >= 0 and result["OperatingGap"] == 0 and values["O"] <= operating and values["D"] <= distribution and values["Lfuture"] <= yield_before - restored - values["O"] - values["D"]:
        reinvested = max(Decimal("0"), yield_before - restored - values["O"] - values["D"] - values["Lfuture"])
        result.update(Rgrowth=reinvested, Cclose=capital_before + restored + reinvested,
                      Fclose=floor_before + reinvested,
                      Yclose=yield_before - restored - values["O"] - values["D"] - reinvested)
    return result


def populate_synthetic(book, values):
    if set(values) != set(book.input_rows):
        raise AssertionError(f"Explicit synthetic fixture mismatch: {set(values) ^ set(book.input_rows)}")
    for row, field in enumerate(RUN_FIELDS, 2):
        book.run.cell(row, 2, {
            "period_start": "2000-01-01", "period_end": "2000-02-01", "as_of_date": "2000-01-01",
            "currency": "USD", "precision_scale": "12", "rounding_mode": "ROUND_HALF_EVEN",
            "input_snapshot_sha256": hashlib.sha256(b"SYNTHETIC TEST FIXTURES").hexdigest(),
            "output_classification": "ASSUMPTION",
        }.get(field, "SYNTHETIC TEST FIXTURE " + field))
    for row in range(2, len(CONTROLS) + 2):
        book.controls.cell(row, 2, "PASS")
        for column in (3, 4, 5):
            book.controls.cell(row, column, "SYNTHETIC TEST ONLY")
    for symbol, row in book.input_rows.items():
        book.inputs.cell(row, 2, values[symbol])
        for column, field in enumerate(SCHEMA, 8):
            if field in ("supersedes", "missing_input_reason"):
                book.inputs.cell(row, column).value = None
            else:
                book.inputs.cell(row, column, {
                    "evidence_class": "ASSUMPTION", "confidence": "High",
                    "review_due": "2000-12-31", "effective_at": "2000-01-01",
                    "period_start": "2000-01-01", "period_end": "2000-02-01",
                    "currency": "USD", "vintage": "2000-01-01",
                }.get(field, f"SYNTHETIC {symbol} {field}"))


class GatingTests(unittest.TestCase):
    def test_formula_guards_every_reference_and_control(self):
        formula = guarded("MAX(0,B2-B3)", ["B2", "B3"])
        self.assertIn("'Run Controls'!$F$2=\"PASS\"", formula)
        self.assertIn("ISNUMBER(B2),ISNUMBER(B3)", formula)
        self.assertEqual(formula.count(BLOCKED), 2)

    def test_zero_is_not_unset(self):
        self.assertEqual(require_decimal("0"), Decimal(0))
        for value in (None, ""):
            with self.assertRaisesRegex(ValueError, BLOCKED):
                require_decimal(value)
        with self.assertRaises(TypeError):
            require_decimal(0.1)
        with self.assertRaises(ValueError):
            require_decimal("NaN")


class DecimalReferenceTests(unittest.TestCase):
    def test_independent_endowment_rebuild(self):
        expected = independent_waterfall(SYNTHETIC_WATERFALL)
        actual = decimal_waterfall(SYNTHETIC_WATERFALL)
        for name, value in expected.items():
            self.assertEqual(actual[name], value, name)
        self.assertEqual(actual["Dcapacity"], Decimal("30.00"))
        self.assertEqual(actual["Cclose"], Decimal("1165.00"))
        self.assertEqual(actual["Yclose"], Decimal("15.00"))

    def test_adversarial_cash_and_preservation(self):
        for changes in (
            {"J": "0", "Y0": "0"}, {"U": "-500"}, {"J": "-100"},
            {"U": "10000", "J": "0", "Y0": "0"}, {"J": "1", "Oreq": "100"},
        ):
            fixture = {**SYNTHETIC_WATERFALL, **changes}
            actual = decimal_waterfall(fixture)
            for name, expected in independent_waterfall(fixture).items():
                self.assertEqual(actual[name], expected, (changes, name))
            self.assertEqual(actual["closing_status"], "BLOCKED_FEASIBILITY")
            self.assertNotIn("Cclose", actual)

    def test_contributions_do_not_create_yield(self):
        base = decimal_waterfall(SYNTHETIC_WATERFALL)
        more = decimal_waterfall({**SYNTHETIC_WATERFALL, "K": "9000"})
        for name in ("Ypre", "H", "Rpres", "Dcapacity"):
            self.assertEqual(base[name], more[name])

    def test_reinvestment_cancels_and_decimal_cents_stay_exact(self):
        fixture = {**SYNTHETIC_WATERFALL, "Y0": "40.10", "J": "60.20"}
        result = decimal_waterfall(fixture)
        opening_plus_external = sum(Decimal(fixture[name]) for name in ("C0", "Y0", "K", "U", "J"))
        final_plus_uses = result["Cclose"] + result["Yclose"] + Decimal(fixture["O"]) + Decimal(fixture["D"])
        self.assertEqual(final_plus_uses, opening_plus_external)

    def test_every_missing_waterfall_input_blocks(self):
        for name in SYNTHETIC_WATERFALL:
            with self.assertRaisesRegex(ValueError, BLOCKED, msg=name):
                decimal_waterfall({**SYNTHETIC_WATERFALL, name: None})


class WorkbookStructureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.books = {}
        for model in MODELS:
            print(f"Building structural test design: {model}", flush=True)
            cls.books[model] = build_workbook(model, 1)

    def test_complete_deliverable_coverage_and_input_metadata(self):
        self.assertEqual(len(self.books), 15)
        for book in self.books.values():
            self.assertTrue((ROOT / book.source).exists())
            self.assertIn("Variable Dictionary", book.workbook.sheetnames)
            self.assertIn("Stress Definitions", book.workbook.sheetnames)
            self.assertEqual([cell.value for cell in book.inputs[1]][7:], list(SCHEMA))
            for row in book.input_rows.values():
                self.assertIsNone(book.inputs.cell(row, 2).value)
                self.assertEqual(book.inputs.cell(row, 24).value, "UNSET")
                self.assertIn(BLOCKED, book.inputs.cell(row, 6).value)
                self.assertIn("ISNUMBER(VALUE(", book.inputs.cell(row, 7).value)
            for row in book.results.iter_rows(min_row=2):
                self.assertEqual(row[1].data_type, "f")
                self.assertIn(BLOCKED, row[1].value)
                self.assertIn("'Run Controls'!$F$2", row[1].value)

    def test_model_inventory_matches_domain_table(self):
        tree = ast.parse((ROOT / "_tooling/generate_structure.py").read_text(encoding="utf-8-sig"))
        domain = next(node for node in ast.walk(tree) if isinstance(node, ast.Call)
                      and isinstance(node.func, ast.Name) and node.func.id == "D"
                      and node.args and isinstance(node.args[0], ast.Constant) and node.args[0].value == "08")
        declared = ast.literal_eval(domain.args[6])
        self.assertEqual(set(declared), {model + ".md" for model in MODELS})

    def test_formula_protection_only_inputs_editable(self):
        for book in self.books.values():
            for sheet in book.workbook:
                self.assertTrue(sheet.protection.sheet)
                for row in sheet:
                    for cell in row:
                        self.assertEqual(cell.protection.locked, cell.data_type == "f", (sheet.title, cell.coordinate))
            self.assertTrue(book.inputs.data_validations.count)
            self.assertEqual(book.inputs["B2"].number_format, "@")

    def test_reproducible_archive_and_no_external_links_macros(self):
        book = self.books["BENJII_GLOBAL_ENDOWMENT"]
        first = workbook_bytes(book.workbook)
        self.assertEqual(first, workbook_bytes(book.workbook))
        with zipfile.ZipFile(io.BytesIO(first)) as archive:
            self.assertFalse(any("externalLinks" in name or "vba" in name.lower() for name in archive.namelist()))
            self.assertFalse(any(b'TargetMode="External"' in archive.read(name) for name in archive.namelist() if name.endswith(".rels")))
        loaded = load_workbook(io.BytesIO(first), data_only=True)
        self.assertTrue(all(row[1].value is None for row in loaded["Calculations"].iter_rows(min_row=2)))

    def test_sources_match_exact_bytes_and_brand(self):
        for book in self.books.values():
            for relative, digest in book.source_hashes.items():
                self.assertEqual(digest, hashlib.sha256((ROOT / relative).read_bytes()).hexdigest())
            self.assertEqual(book.inputs["A1"].fill.fgColor.rgb[-6:], "163f34")
            self.assertIn("CUR-04", str(list(book.workbook["Read Me"].values)))

    def test_waterfall_formula_lineage_excludes_capital_from_yield(self):
        book = self.books["BENJII_GLOBAL_ENDOWMENT"]
        formula = book.results.cell(book.result_rows["Ypre"], 2).value
        self.assertIn(f'{book.refs["Y0"]}+{book.refs["J"]}', formula)
        self.assertNotIn(book.refs["K"], formula)
        self.assertNotIn(book.refs["C0"], formula)
        self.assertIn(f'{book.refs["W"]}=1', book.results.cell(book.result_rows["S"], 2).value)
        self.assertIn("MAX(0,", book.results.cell(book.result_rows["Dcapacity"], 2).value)


@unittest.skipUnless(libreoffice_path(), "LibreOffice unavailable: calculated values NOT tested in LibreOffice or Excel")
class LibreOfficeTests(unittest.TestCase):
    def recalculate(self, book, name="synthetic.xlsx"):
        temporary = tempfile.TemporaryDirectory(prefix="afra-synthetic-xlsx-")
        self.addCleanup(temporary.cleanup)
        base = Path(temporary.name)
        source = base / name
        source.write_bytes(workbook_bytes(book.workbook))
        path = recalculate_copy(source, base / "calculated", base / "profile")
        return load_workbook(path, data_only=True)

    def test_blank_workbook_every_formula_output_blocked(self):
        book = build_workbook("BENJII_GLOBAL_ENDOWMENT", 1)
        actual = self.recalculate(book, "blank.xlsx")
        self.assertEqual(actual["Run Controls"]["F2"].value, BLOCKED)
        for row in actual["Calculations"].iter_rows(min_row=2):
            self.assertEqual(row[1].value, BLOCKED, row[0].value)

    def test_synthetic_engine_against_independent_decimal(self):
        book = build_workbook("BENJII_GLOBAL_ENDOWMENT", 1)
        values = {**SYNTHETIC_COMMON, **{name: value for name, value in SYNTHETIC_WATERFALL.items() if name not in ("S", "pi")}, "W": "1", "history_1": "1000"}
        populate_synthetic(book, values)
        actual = self.recalculate(book)
        self.assertEqual(actual["Run Controls"]["F2"].value, "PASS")
        expected = {**independent_waterfall(SYNTHETIC_WATERFALL), "Vreal": Decimal("1000"),
                    "ChildEnvelope_1": Decimal("25"), "Retained": Decimal("75"),
                    "AllocationResidual": Decimal("0"), "StockBridgeResidual": Decimal("0"),
                    "FundIdentityResidual": Decimal("0"), "StressedReturn": Decimal("0.01"),
                    "StressedInflation": Decimal("0.05"), "StressedFX": Decimal("1.8"),
                    "StressedCost": Decimal("12"), "DelayedAvailability": Decimal("3"),
                    "RestrictedLiquidity": Decimal("75"), "DeltaMetric": Decimal("-20"),
                    "RelativeDelta": Decimal("-0.2")}
        for name, target in expected.items():
            observed = actual["Calculations"].cell(book.result_rows[name], 2).value
            self.assertIsInstance(observed, (int, float), name)
            self.assertLessEqual(abs(Decimal(str(observed)) - target), Decimal("0.000000000001"), name)

    def test_missing_smoothing_zero_return_and_zero_reference(self):
        book = build_workbook("BENJII_GLOBAL_ENDOWMENT", 1)
        values = {**SYNTHETIC_COMMON, **{name: value for name, value in SYNTHETIC_WATERFALL.items() if name not in ("S", "pi")}, "W": "2", "history_1": "1000", "r_real": "0", "reference_metric": "0"}
        populate_synthetic(book, values)
        actual = self.recalculate(book, "zero-and-history.xlsx")
        self.assertEqual(actual["Run Controls"]["F2"].value, "PASS")
        self.assertEqual(actual["Calculations"].cell(book.result_rows["S"], 2).value, BLOCKED)
        self.assertEqual(actual["Calculations"].cell(book.result_rows["Dcapacity"], 2).value, BLOCKED)
        self.assertEqual(actual["Calculations"].cell(book.result_rows["RelativeDelta"], 2).value, "UNDEFINED_ZERO_REFERENCE")

    def test_unset_return_overrides_filled_inputs(self):
        book = build_workbook("MODEL_GOVERNANCE", 1)
        populate_synthetic(book, SYNTHETIC_COMMON)
        book.inputs.cell(book.input_rows["r_real"], 2).value = None
        actual = self.recalculate(book, "missing-inv01.xlsx")
        self.assertEqual(actual["Run Controls"]["F2"].value, BLOCKED)
        self.assertTrue(all(row[1].value == BLOCKED for row in actual["Calculations"].iter_rows(min_row=2)))

    def test_disputed_and_stale_evidence_block(self):
        book = build_workbook("MODEL_GOVERNANCE", 1)
        populate_synthetic(book, SYNTHETIC_COMMON)
        book.inputs.cell(book.input_rows["I_current"], 24, "DISPUTED")
        book.inputs.cell(book.input_rows["w_1"], 30, "1999-12-31")
        actual = self.recalculate(book, "stale-disputed.xlsx")
        for name in ("Vreal", "pi", "ChildEnvelope_1", "Retained"):
            self.assertEqual(actual["Calculations"].cell(book.result_rows[name], 2).value, BLOCKED, name)

    def test_decimal_text_validation_rejects_coercion(self):
        book = build_workbook("MODEL_GOVERNANCE", 1)
        populate_synthetic(book, {**SYNTHETIC_COMMON, "reference_metric": "1000000000000001", "stress_cost": "$10", "w_1": "25%"})
        actual = self.recalculate(book, "invalid-decimal-text.xlsx")
        for name in ("reference_metric", "stress_cost", "w_1"):
            self.assertEqual(actual[book.inputs.title].cell(book.input_rows[name], 7).value, BLOCKED, name)

    def test_city_capacity_and_horizon_against_decimal(self):
        book = build_workbook("CITY_MODEL_TEMPLATE", 1)
        fixture = {**SYNTHETIC_COMMON, "benefit_1": "5", "quantity_1": "2", "unit_cost_1": "3",
                   "own_cost": "4", "fixed_1": "7", "capacity_1": "1", "child_need_1": "20",
                   "due_1": "100", "reserved_yield_1": "80"}
        populate_synthetic(book, fixture)
        cohort = book.workbook["Cohort Ownership"]
        for column, value in enumerate(("SYNTHETIC person", "SYNTHETIC TEST FIXTURE node_id", "PASS", "SYNTHETIC consent", "2000-01-01", "2000-12-31"), 2):
            cohort.cell(2, column, value)
        horizon = book.workbook["Horizon"]
        for column, value in enumerate(("SYNTHETIC obligation", "2000-01-20", "SYNTHETIC reservation", "2000-01-10", "SYNTHETIC yield lot", "USD", "SYNTHETIC TEST FIXTURE restriction_id", "SYNTHETIC liquidity evidence"), 2):
            horizon.cell(2, column, value)
        actual = self.recalculate(book, "city.xlsx")
        demand = Decimal("2") * Decimal("3") + Decimal("7") + Decimal("5") + Decimal("4")
        deliverable = min(Decimal("2"), Decimal("1")) * Decimal("3") + Decimal("7") + Decimal("5") + Decimal("4")
        expected = {"N": Decimal("1"), "DemandCost": demand, "DeliverableCost": deliverable,
                    "Unmet_1": Decimal("1"), "TotalNeed": demand + Decimal("20")}
        for name, target in expected.items():
            self.assertEqual(Decimal(str(actual["Calculations"].cell(book.result_rows[name], 2).value)), target)
        self.assertEqual(Decimal(str(actual["Horizon"]["L2"].value)), Decimal("100") - Decimal("80"))

    def test_europe_zero_driver_denominator_blocks(self):
        book = build_workbook("EUROPE_MODEL", 1)
        populate_synthetic(book, {**SYNTHETIC_COMMON, "atomic_external_1": "10", "flow_fx_1": "2",
                                  "own_usd": "3", "child_gross_usd_1": "20", "internal_usd": "0",
                                  "V": "10", "driver_1": "0"})
        actual = self.recalculate(book, "zero-driver.xlsx")
        self.assertEqual(actual["Calculations"].cell(book.result_rows["InvoiceShare_1"], 2).value, BLOCKED)
        self.assertEqual(actual["Calculations"].cell(book.result_rows["ConsolidationResidual"], 2).value, 0)

    def test_americas_end_boundary_excluded_from_regional_total(self):
        book = build_workbook("AMERICAS_MODEL", 1)
        populate_synthetic(book, {**SYNTHETIC_COMMON, "atomic_external_1": "10", "flow_fx_1": "2",
                                  "own_usd": "3", "child_gross_usd_1": "0", "internal_usd": "0",
                                  "Gaward": "100", "Gcash": "20"})
        sheet = book.workbook["Period Flow Dates"]
        sheet["B2"], sheet["C2"], sheet["D2"] = "2000-02-01", "UTC", "SYNTHETIC no conversion"
        actual = self.recalculate(book, "half-open-period.xlsx")
        self.assertEqual(actual["Period Flow Dates"]["E2"].value, 0)
        self.assertEqual(actual["Calculations"].cell(book.result_rows["RegionalUSD"], 2).value, 3)

    def test_horizon_duplicates_restrictions_and_absent_cohort_block(self):
        book = build_workbook("COMMUNITY_MODEL_TEMPLATE", 2)
        fixture = {**SYNTHETIC_COMMON, "w_2": "0.25", "benefit_1": "5", "benefit_2": "7",
                   "quantity_1": "2", "quantity_2": "3", "unit_cost_1": "3", "unit_cost_2": "4",
                   "own_cost": "4", "due_1": "100", "due_2": "150", "reserved_yield_1": "80", "reserved_yield_2": "200"}
        populate_synthetic(book, fixture)
        horizon = book.workbook["Horizon"]
        for row in (2, 3):
            for column, value in enumerate((f"SYNTHETIC obligation {row}", "2000-01-20", "SYNTHETIC DUPLICATE RESERVATION", "2000-01-10", f"SYNTHETIC lot {row}", "USD", "WRONG RESTRICTION", "SYNTHETIC liquidity evidence"), 2):
                horizon.cell(row, column, value)
        actual = self.recalculate(book, "invalid-horizon.xlsx")
        self.assertEqual(actual["Horizon"]["L2"].value, BLOCKED)
        self.assertEqual(actual["Horizon"]["L3"].value, BLOCKED)
        self.assertEqual(actual["Calculations"].cell(book.result_rows["CashNeed"], 2).value, BLOCKED)

    def test_missing_approval_and_preparer_reviewer_separation(self):
        book = build_workbook("MODEL_GOVERNANCE", 1)
        populate_synthetic(book, SYNTHETIC_COMMON)
        book.controls["E2"].value = None
        row = book.input_rows["w_1"]
        book.inputs.cell(row, 28, book.inputs.cell(row, 27).value)
        actual = self.recalculate(book, "missing-approval.xlsx")
        self.assertEqual(actual["Run Controls"]["F2"].value, BLOCKED)
        self.assertEqual(actual[book.inputs.title].cell(row, 7).value, BLOCKED)


if __name__ == "__main__":
    unittest.main()