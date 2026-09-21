"""Reproducible AFRA Global design workbooks; never financial execution."""

from __future__ import annotations

import argparse
import ast
import hashlib
import io
import json
import re
import shutil
import subprocess
import tempfile
import uuid
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VERSION = "1.0.0"
BLOCKED = "BLOCKED_INPUT"
FIXED_TIME = datetime(2000, 1, 1)
CHARTER = "00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md"
GOVERNANCE = "08_Financial_Models/MODEL_GOVERNANCE.md"
ENDOWMENT = "08_Financial_Models/BENJII_GLOBAL_ENDOWMENT.md"
STRESS = "08_Financial_Models/STRESS_TEST_LIBRARY.md"
REGIONS = ("AFRICA", "ASIA", "EUROPE", "AMERICAS", "OCEANIA", "MIDDLE_EAST")
LEVELS = ("COUNTRY", "PROVINCIAL", "CITY", "DISTRICT", "COMMUNITY")
MODELS = ("GLOBAL_MODEL", *(f"{region}_MODEL" for region in REGIONS),
          *(f"{level}_MODEL_TEMPLATE" for level in LEVELS),
          "BENJII_GLOBAL_ENDOWMENT", "MODEL_GOVERNANCE", "STRESS_TEST_LIBRARY")
SCHEMA = (
    "parameter_id", "definition_version", "node_id", "legal_owner", "restriction_id",
    "period_start", "period_end", "effective_at", "currency", "price_basis",
    "source_ref", "source_record", "publisher", "series", "vintage", "licence_ref",
    "evidence_class", "confidence", "limitation", "prepared_by", "reviewed_by",
    "approved_ref", "review_due", "stock_flow", "cash_accrual", "scenario",
    "supersedes", "missing_input_reason",
)
RUN_FIELDS = (
    "run_id", "purpose", "node_id", "legal_owner", "restriction_id", "currency",
    "period_start", "period_end", "as_of_date", "scenario_version", "hierarchy_version",
    "input_snapshot_sha256", "precision_scale", "rounding_mode", "residual_rule",
    "independent_reviewer", "owner_adoption_ref", "IPS_ref", "output_classification",
)
CONTROLS = (
    "Source completeness and no stale or disputed input", "Adopted IPS and period conversion",
    "Legal owner, currency and restriction compatibility", "Exclusive acyclic hierarchy and typed bypasses",
    "Unique atomic events; no parent/child dual posting", "Paired internal transfers and perimeter",
    "Yield origin; no corpus, borrowing or contribution funding", "Cash versus valuation; no double fees",
    "Licensed population and lawful participant deduplication", "Consent, eligibility and provider evidence",
    "Unique yield reservations liquid before EVERY commitment due date", "Complete approved smoothing history",
    "Retention and reinvestment policy adopted", "Independent Decimal source rebuild and residual review",
    "Bank, custody and accounting bridges reconciled", "Scenario basis, order, duration and recovery reviewed",
    "All model-specific review-form requirements reviewed", "No unresolved reconciliation differences",
    *(f"CE-{index:02d}" for index in range(1, 9)),
    *(f"PE-{index:02d}" for index in range(1, 8)),
)


def literal_mapping(path: Path, name: str) -> dict:
    tree = ast.parse(path.read_text(encoding="utf-8-sig"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == name for target in node.targets
        ):
            return ast.literal_eval(node.value)
    raise ValueError(f"Missing source mapping: {path.name}:{name}")


def guarded(expression: str, references: list[str], predicates: tuple[str, ...] = ()) -> str:
    checks = ['\'Run Controls\'!$F$2="PASS"']
    checks.extend(f"ISNUMBER({reference})" for reference in references)
    checks.extend(predicates)
    return f'=IFERROR(IF(AND({",".join(checks)}),{expression},"{BLOCKED}"),"{BLOCKED}")'


def require_decimal(value: str | None):
    from decimal import Decimal

    if value is None or value == "":
        raise ValueError(BLOCKED)
    if not isinstance(value, str):
        raise TypeError("Decimal inputs must be strings, never binary floats")
    result = Decimal(value)
    if not result.is_finite():
        raise ValueError("Non-finite financial input")
    return result


def decimal_waterfall(values: dict[str, str | None]) -> dict:
    from decimal import Decimal, localcontext

    numbers = {name: require_decimal(values[name]) for name in (
        "C0", "F0", "Y0", "K", "U", "J", "pi", "Oreq", "kappa", "s", "S", "Breq", "Lfuture", "O", "D"
    )}
    with localcontext() as context:
        context.prec = max(64, sum(len(number.as_tuple().digits) + abs(number.as_tuple().exponent)
                                   for number in numbers.values()) * 4)
        zero = Decimal(0)
        if any(numbers[name] < zero for name in numbers if name not in ("U", "J", "pi")):
            raise ValueError("Negative nonnegative input")
        if numbers["pi"] <= -1 or any(numbers[name] > 1 for name in ("s", "kappa")):
            raise ValueError("Invalid rate")
        result = {}
        result["Cpre"] = numbers["C0"] + numbers["K"] + numbers["U"]
        result["Fpre"] = numbers["F0"] * (1 + numbers["pi"]) + numbers["K"]
        result["Ypre"] = numbers["Y0"] + numbers["J"]
        result["H"] = max(zero, result["Fpre"] - result["Cpre"])
        result["Rpres"] = min(max(zero, result["Ypre"]), result["H"])
        result["PreservationGap"] = result["H"] - result["Rpres"]
        result["Ocap"] = numbers["kappa"] * max(zero, numbers["J"])
        preservation_pass = result["Ypre"] >= zero and result["PreservationGap"] == zero
        result["Ocapacity"] = min(numbers["Oreq"], result["Ocap"], max(zero, result["Ypre"] - result["Rpres"])) if preservation_pass else zero
        result["OperatingGap"] = numbers["Oreq"] - result["Ocapacity"]
        result["Scap"] = numbers["s"] * numbers["S"]
        result["Dcapacity"] = min(numbers["Breq"], result["Scap"], max(zero, result["Ypre"] - result["Rpres"] - result["Ocapacity"] - numbers["Lfuture"])) if preservation_pass else zero
        result["BenefitGap"] = numbers["Breq"] - result["Dcapacity"]
        if not preservation_pass or result["OperatingGap"] > zero or numbers["O"] > result["Ocapacity"] or numbers["D"] > result["Dcapacity"] or numbers["Lfuture"] > result["Ypre"] - result["Rpres"] - numbers["O"] - numbers["D"]:
            result["closing_status"] = "BLOCKED_FEASIBILITY"
            return result
        result["Rgrowth"] = max(zero, result["Ypre"] - result["Rpres"] - numbers["O"] - numbers["D"] - numbers["Lfuture"])
        result["Yclose"] = result["Ypre"] - result["Rpres"] - numbers["O"] - numbers["D"] - result["Rgrowth"]
        result["Cclose"] = result["Cpre"] + result["Rpres"] + result["Rgrowth"]
        result["Fclose"] = result["Fpre"] + result["Rgrowth"]
        return result


class DesignBook:
    def __init__(self, model: str, slots: int, root: Path = ROOT):
        from openpyxl import Workbook
        from openpyxl.workbook.properties import CalcProperties

        if slots < 1 or slots > 100:
            raise ValueError("slots must be between 1 and 100; capacity is not observed data")
        self.root, self.model, self.slots = root, model, slots
        self.source = f"08_Financial_Models/{model}.md"
        self.palette = literal_mapping(root / "_tooling/brand.py", "HEX")
        self.workbook = Workbook()
        self.workbook.remove(self.workbook.active)
        self.workbook.calculation = CalcProperties(calcMode="auto", fullCalcOnLoad=True, forceFullCalc=True)
        self.workbook.properties.creator = "AFRA Global / KoreNation"
        self.workbook.properties.title = f"AFRA Global - {model.replace('_', ' ').title()}"
        self.workbook.properties.description = "INTERNAL DRAFT - design only; blank financial inputs; no execution authority"
        self.workbook.properties.created = FIXED_TIME
        self.workbook.properties.modified = FIXED_TIME
        self.workbook.properties.version = VERSION
        self.refs = {}
        self.input_rows = {}
        self.result_rows = {}
        self.readme()
        self.run = self.sheet("Run Inputs", ["Field", "Owner supplied value", "Requirement"])
        for field in RUN_FIELDS:
            self.run.append([field, None, "UNSET; owner-supplied approved record required"])
        self.controls = self.sheet("Run Controls", ["Control", "Decision", "Evidence / N-A rationale", "Reviewer", "Approval reference", "Design gate"])
        for control in CONTROLS:
            self.controls.append([control, "UNKNOWN", None, None, None])
        input_title = model.replace("_MODEL_TEMPLATE", "").replace("_MODEL", "").title().replace("_", " ")
        self.inputs = self.sheet((input_title[:23] + " Inputs")[:31],
                                 ["Symbol", "Exact decimal text (UNSET = blank)", "Unit", "Constraint", "Equation source", "Numeric preview", "Input state", *SCHEMA])
        self.results = self.sheet("Calculations", ["Measure", "Formula-driven preview", "Unit", "Source / clause", "Classification"])
        self.dictionary = self.sheet("Variable Dictionary", ["Symbol", "Input cell", "Definition / unit", "Constraint", "Parameter / source"])
        self.add_input("r_real", "INV-01; approved period net real return, not realised cash", "rate", "return", GOVERNANCE)
        self.controls["F2"] = (
            f'=IFERROR(IF(AND(COUNTA(\'Run Inputs\'!B2:B{len(RUN_FIELDS)+1})={len(RUN_FIELDS)},'
            f'COUNTIF(B2:B{len(CONTROLS)+1},"PASS")={len(CONTROLS)},'
            f'COUNTA(C2:E{len(CONTROLS)+1})={len(CONTROLS)*3},'
            f"'{self.inputs.title}'!G2=\"PASS\"),\"PASS\",\"{BLOCKED}\"),\"{BLOCKED}\")"
        )
        self.list_validation(self.controls, f"B2:B{len(CONTROLS)+1}", "PASS,FAIL,UNKNOWN")
        self.sources()

    def sheet(self, name: str, headers: list[str]):
        sheet = self.workbook.create_sheet(name)
        sheet.append(headers)
        sheet.freeze_panes = "B2"
        sheet.sheet_view.showGridLines = False
        return sheet

    def readme(self):
        sheet = self.sheet("Read Me", ["AFRA GLOBAL + KORENATION", "INTERNAL DRAFT - DESIGN ONLY"])
        for row in (
            ("Version", VERSION),
            ("Purpose", "Formula-driven design; no supplied financial inputs or programme outputs."),
            ("Scope", self.model),
            ("Dependencies", "Approved IPS INV-01, evidence, eligible yield, country/PE controls, adopted assumptions."),
            ("References", CHARTER + "; " + self.source + "; Sources sheet contains exact source text and SHA-256."),
            ("Approvals", "PENDING. Approval fields are declarations to be independently checked, not digital signatures."),
            ("Revision History", "1.0.0 - initial workbook design; generated reproducibly from cited specifications."),
            ("Cross References", GOVERNANCE + "; " + ENDOWMENT + "; " + STRESS),
            ("Appendices", "Variable Dictionary, Sources, Input register, Reconciliation, Stress Definitions."),
            ("Missingness", "UNSET = blank. Every financial output stays BLOCKED_INPUT until its required inputs and Run Controls pass. An explicit evidenced zero is valid."),
            ("Input cells", "Enter decimal strings in the text-formatted input column. No example return, capital, population, FX or shock is prefilled."),
            ("Preview input precision", "Plain decimal text only, at most 15 digits including zeros. Higher-precision source values must remain in the controlled evidence system and require exact Decimal calculation outside this spreadsheet; they are not silently rounded here."),
            ("Template capacity", f"{self.slots} row slots per repeating input set. This is worksheet capacity, not a financial count. Regenerate --slots for the exact adopted set; all declared slots require evidence."),
            ("Instance boundary", "One period, legal-owner/restriction-compatible pool and price basis per instance. Separate incompatible pools; no country membership is preassigned. Parent/child/atomic views are alternatives, never additive."),
            ("Run metadata", "ISO 8601 dates as text; ISO 4217 currencies; ISO 3166 country/subdivision identifiers. No real participant names or account numbers."),
            ("Evidence", "Every numeric input carries the full common schema. N/A text requires a documented reason. PASS requires current evidence, approval and distinct preparer/reviewer."),
            ("Precision limitation", "Excel/LibreOffice numeric cells use binary floating point, not exact decimal. These are NON-AUTHORITATIVE DESIGN PREVIEWS and do not satisfy CUR-04 as accounting outputs. Enter exact source strings; require independent Python Decimal rebuild, adopted division/rounding policy and disclosed residual before any reliance."),
            ("Calculation limitation", "openpyxl writes formulas; it does not calculate them. Exported formula caches are empty. Recalculate a COPY in Excel/LibreOffice. No Excel validation is asserted."),
            ("Control boundary", "Controls are human evidence attestations. Workbook cannot verify licences, bank statements, legal eligibility, every due date or full-horizon security. Inspect source records independently."),
            ("Scenario boundary", "Stress sheets define tests; magnitudes, event order, duration, recovery and reverse grid are UNSET. Stress does not execute transactions or change obligations."),
            ("Formula protection", "Only formula cells locked. All other used cells editable. Worksheet protection prevents accidents; it is NOT access control or proof of approval."),
            ("Export safety", "No macros, external workbook links, network calls or transactions. Source locators are plain text, not external hyperlinks."),
            ("Archive timestamp", "2000-01-01 ZIP/core timestamp is a reproducibility sentinel, NOT preparation, evidence or approval date."),
        ):
            sheet.append(row)

    @staticmethod
    def list_validation(sheet, cells: str, options: str):
        from openpyxl.worksheet.datavalidation import DataValidation

        validation = DataValidation(type="list", formula1=f'"{options}"', allow_blank=True)
        validation.errorTitle = "Invalid design input"
        validation.error = "Choose a declared state. Unknown does not mean PASS."
        validation.showErrorMessage = True
        validation.errorStyle = "stop"
        sheet.add_data_validation(validation)
        validation.add(cells)

    def add_input(self, symbol: str, definition: str, unit: str = "local currency", constraint: str = "nonnegative", source: str | None = None) -> str:
        from openpyxl.utils import get_column_letter
        from openpyxl.worksheet.datavalidation import DataValidation

        source = source or self.source
        row = self.inputs.max_row + 1
        self.inputs.append([symbol, None, unit, constraint, source + " Appendix A/B", None, None])
        self.inputs.cell(row, 2).number_format = "@"
        for offset, field in enumerate(SCHEMA, 8):
            if field == "parameter_id":
                self.inputs.cell(row, offset, definition.split(";")[0])
            elif field == "definition_version":
                self.inputs.cell(row, offset, VERSION)
            elif field == "evidence_class":
                self.inputs.cell(row, offset, "UNSET")
            elif field == "missing_input_reason":
                self.inputs.cell(row, offset, "Owner-supplied approved input required")
        value = f"VALUE(B{row})"
        stripped = f"B{row}"
        for character in "0123456789.-":
            stripped = f'SUBSTITUTE({stripped},"{character}","")'
        lexical = (
            f'ISTEXT(B{row}),LEN({stripped})=0,'
            f'LEN(B{row})-LEN(SUBSTITUTE(B{row},".",""))<=1,'
            f'LEN(B{row})-LEN(SUBSTITUTE(B{row},"-",""))=IF(LEFT(B{row},1)="-",1,0),'
            f'LEN(SUBSTITUTE(SUBSTITUTE(B{row},".",""),"-",""))<=15'
        )
        condition = {
            "nonnegative": f"{value}>=0", "positive": f"{value}>0",
            "fraction": f"AND({value}>=0,{value}<=1)",
            "integer": f"AND({value}>=0,MOD({value},1)=0)",
            "positive_integer": f"AND({value}>0,MOD({value},1)=0)",
            "return": f"{value}>-1", "signed": "TRUE",
        }[constraint]
        metadata = {field: f"{get_column_letter(offset)}{row}" for offset, field in enumerate(SCHEMA, 8)}
        required = [reference for field, reference in metadata.items() if field not in ("supersedes", "missing_input_reason")]
        present = ",".join(f'{reference}<>""' for reference in required)
        evidence = metadata["evidence_class"]
        self.inputs.cell(row, 7, (
            f'=IFERROR(IF(AND(B{row}<>"",ISNUMBER({value}),{lexical},{condition},{present},'
            f'OR({evidence}="VERIFIED",{evidence}="INTERNAL",{evidence}="ASSUMPTION"),'
            f'{metadata["prepared_by"]}<>{metadata["reviewed_by"]},'
            f'LEN({metadata["review_due"]})=10,LEN(\'Run Inputs\'!B10)=10,'
            f'TEXT(DATEVALUE({metadata["review_due"]}),"yyyy-mm-dd")={metadata["review_due"]},'
            f'TEXT(DATEVALUE(\'Run Inputs\'!B10),"yyyy-mm-dd")=\'Run Inputs\'!B10,'
            f'{metadata["review_due"]}>=\'Run Inputs\'!B10),"PASS","{BLOCKED}"),"{BLOCKED}")'
        ))
        self.inputs.cell(row, 6, f'=IFERROR(IF(G{row}="PASS",{value},"{BLOCKED}"),"{BLOCKED}")')
        validation = DataValidation(type="custom", formula1=f'IFERROR(AND(B{row}<>"",ISNUMBER({value}),{lexical},{condition}),FALSE)', allow_blank=True)
        validation.showErrorMessage, validation.errorStyle = True, "stop"
        validation.error = "Enter plain decimal TEXT within the constraint, maximum 15 digits for preview. No currency symbols, percent, exponent or separators. Leave UNSET blank."
        self.inputs.add_data_validation(validation)
        validation.add(f"B{row}")
        self.list_validation(self.inputs, evidence, "UNSET,INTERNAL,ASSUMPTION,VERIFIED,DISPUTED")
        self.list_validation(self.inputs, metadata["confidence"], "High,Moderate,Low")
        reference = f"'{self.inputs.title}'!$F${row}"
        self.refs[symbol] = reference
        self.input_rows[symbol] = row
        self.dictionary.append([symbol, f"{self.inputs.title}!B{row}", definition + "; " + unit, constraint, source + " Appendix A/B"])
        return reference

    def calculate(self, name: str, expression: str, dependencies: list[str], unit: str = "local currency", source: str | None = None, predicates: tuple[str, ...] = ()) -> str:
        row = self.results.max_row + 1
        self.results.append([name, guarded(expression, dependencies, predicates), unit, (source or self.source) + " Appendix B", "ASSUMPTION - NON-AUTHORITATIVE DESIGN PREVIEW"])
        reference = f"'Calculations'!$B${row}"
        self.refs[name] = reference
        self.result_rows[name] = row
        return reference

    def repeated(self, prefix: str, definition: str, unit: str = "local currency", constraint: str = "nonnegative") -> list[str]:
        return [self.add_input(f"{prefix}_{index}", definition, unit, constraint) for index in range(1, self.slots + 1)]

    def total(self, name: str, references: list[str], unit: str = "local currency", source: str | None = None) -> str:
        return self.calculate(name, "+".join(references), references, unit, source)

    def common(self):
        prior = self.add_input("I_prior", "INFL-01; prior country index", "index", "positive", GOVERNANCE)
        current = self.add_input("I_current", "INFL-01; current matching country index", "index", "positive", GOVERNANCE)
        base = self.add_input("I_base", "INFL-01; base country index", "index", "positive", GOVERNANCE)
        nominal = self.add_input("Vnominal", "MD-NOMINAL; original local nominal value", source=GOVERNANCE)
        self.calculate("pi", f"{current}/{prior}-1", [current, prior], "rate", GOVERNANCE, (f"{prior}>0",))
        self.calculate("Vreal", f"{nominal}*{base}/{current}", [nominal, base, current], source=GOVERNANCE, predicates=(f"{current}>0",))
        self.calculate("NominalNetGrowthFactor", f'(1+{self.refs["r_real"]})*(1+{self.refs["pi"]})', [self.refs["r_real"], self.refs["pi"]], "factor; NOT cash yield", GOVERNANCE)
        self.allocation()
        self.reconciliation()
        self.stress()

    def allocation(self):
        pool = self.add_input("A", "MD-ALLOCATION; parent compatible yield envelope", source=GOVERNANCE)
        weights = self.repeated("w", "MD-WEIGHT; approved nonnegative child share", "fraction", "fraction")
        total_weight = self.total("WeightSum", weights, "fraction", GOVERNANCE)
        children = [self.calculate(f"ChildEnvelope_{index}", f"{pool}*{weight}", [pool, *weights], source=GOVERNANCE, predicates=(f"{total_weight}<=1",)) for index, weight in enumerate(weights, 1)]
        retained = self.calculate("Retained", f'{pool}-({"+".join(children)})', [pool, *children], source=GOVERNANCE)
        self.calculate("AllocationResidual", f'{pool}-({"+".join(children)})-{retained}', [pool, *children, retained], source=GOVERNANCE)
        sheet = self.sheet("Allocation Review", ["Child slot (not a node)", "Child ID", "Typed parent / bypass", "Restriction and yield lot", "Usability", "Decision evidence", "Reserved proposed amount"])
        for index, child in enumerate(children, 1):
            sheet.append([f"slot {index}", None, None, None, "UNKNOWN", None, guarded(child, [child])])
        self.list_validation(sheet, f"E2:E{self.slots+1}", "PASS,FAIL,UNKNOWN")
        sheet.append(["No automatic reweighting. Blocked-child budgets remain reserved; no financial action is authorised."])

    def reconciliation(self):
        source = GOVERNANCE
        names = ("opening", "external_in", "external_out", "valuation", "translation", "closing")
        references = [self.add_input(f"bridge_{name}", f"MD-STOCK-BRIDGE; {name}", constraint="signed" if name in ("valuation", "translation") else "nonnegative", source=source) for name in names]
        opening, inflow, outflow, valuation, translation, closing = references
        self.calculate("StockBridgeResidual", f"{opening}+{inflow}-{outflow}+{valuation}+{translation}-{closing}", references, source=source)
        sheet = self.sheet("Reconciliation", ["Measure", "Independent exact Decimal text", "Rebuild evidence", "Reviewer", "Adopted residual decision", "Preview difference", "Comparison state"])
        for name in ("AllocationResidual", "StockBridgeResidual"):
            self.rebuild_row(sheet, name)
        sheet.append(["Rebuild from original evidence, not the preview. Binary preview differences never establish exact-decimal equality."])

    def rebuild_row(self, sheet, name: str):
        row = sheet.max_row + 1
        reference = self.refs[name]
        sheet.append([name, None, None, None, None,
                      guarded(f"{reference}-VALUE(B{row})", [reference], (f'B{row}<>""', f'C{row}<>""', f'D{row}<>""', f'E{row}<>""')),
                      f'=IF(ISNUMBER(F{row}),IF(F{row}=0,"MATCH_PREVIEW_ONLY","DISPUTED"),"{BLOCKED}")'])
        sheet.cell(row, 2).number_format = "@"

    def stress(self):
        definitions = self.sheet("Stress Definitions", ["Scenario", "Exact transformation / control", "Shock / grid input", "Source", "Reference run", "Order", "Start", "Duration", "Recovery", "Affected nodes / restrictions", "Acceptance", "Approval"])
        for name, expression in (
            ("Return pressure", "r'=r+delta_r; cash/valuation decomposition separately approved"),
            ("Inflation divergence", "pi'=pi+delta_pi; affected country only"),
            ("FX move", "f'=f*(1+delta_f); local cash unchanged"),
            ("Cost pressure", "u'=u*(1+delta_u); quantity unchanged"),
            ("Cash delay", "availability'=availability+d; original due dates unchanged"),
            ("Liquidity restriction", "L'=L*(1-h); not a valuation haircut"),
            ("Counterparty concentration", "Recompute named exposures against approved RISK-08 limit; no probability supplied"),
            ("Shared-cost overlap", "Duplicate invoice/allocation must reject before aggregation"),
            ("Geography collision", "Two effective primary parents must reject before aggregation"),
            ("Evidence/control outage", "Expired or UNKNOWN controlling evidence -> BLOCKED_INPUT"),
            ("Joint stress", "Apply only approved transformations in explicit event order to cloned source snapshot"),
            ("Reverse stress", "g_fail=min{g in ordered approved G:F(g)=false}; unknown F -> BLOCKED; no extrapolation"),
        ):
            definitions.append([name, expression, None, STRESS + " Appendix B/C"])
        delta_return = self.add_input("delta_r", "MD-STRESS-RETURN; approved period net real return change", "rate", "signed", STRESS)
        delta_inflation = self.add_input("delta_pi", "MD-STRESS-INFLATION; country inflation change", "rate", "signed", STRESS)
        fx = self.add_input("stress_fx", "CUR-03; original FX USD per local unit", "USD/local", "positive", STRESS)
        delta_fx = self.add_input("delta_f", "MD-STRESS-FX; fractional FX change", "fraction", "return", STRESS)
        cost = self.add_input("stress_cost", "MD-UNIT-COST; original service unit cost", source=STRESS)
        delta_cost = self.add_input("delta_u", "MD-STRESS-COST; fractional unit cost change", "fraction", "signed", STRESS)
        availability = self.add_input("availability", "MD-AVAILABILITY; original availability period index", "period index", "integer", STRESS)
        delay = self.add_input("delay", "MD-STRESS-DELAY; availability delay", "periods", "integer", STRESS)
        cash = self.add_input("stress_L", "MD-LIQUIDITY; identified yield cash", source=STRESS)
        haircut = self.add_input("h", "MD-STRESS-LIQUIDITY; inaccessible cash fraction", "fraction", "fraction", STRESS)
        real_return = self.refs["r_real"]
        inflation = self.refs["pi"]
        self.calculate("StressedReturn", f"{real_return}+{delta_return}", [real_return, delta_return], "rate", STRESS, (f"{real_return}+{delta_return}>-1",))
        self.calculate("StressedInflation", f"{inflation}+{delta_inflation}", [inflation, delta_inflation], "rate", STRESS, (f"{inflation}+{delta_inflation}>-1",))
        self.calculate("StressedFX", f"{fx}*(1+{delta_fx})", [fx, delta_fx], "USD/local", STRESS)
        self.calculate("StressedCost", f"{cost}*(1+{delta_cost})", [cost, delta_cost], source=STRESS, predicates=(f"1+{delta_cost}>=0",))
        self.calculate("DelayedAvailability", f"{availability}+{delay}", [availability, delay], "period index", STRESS)
        self.calculate("RestrictedLiquidity", f"{cash}*(1-{haircut})", [cash, haircut], source=STRESS)
        reference = self.add_input("reference_metric", "MD-REFERENCE; sourced reference metric", constraint="signed", source=STRESS)
        stressed = self.add_input("stressed_metric", "MD-STRESSED; independently sourced stressed metric", constraint="signed", source=STRESS)
        self.calculate("DeltaMetric", f"{stressed}-{reference}", [stressed, reference], source=STRESS)
        self.calculate("RelativeDelta", f'IF({reference}=0,"UNDEFINED_ZERO_REFERENCE",({stressed}-{reference})/ABS({reference}))', [stressed, reference], "fraction", STRESS)

    def endowment(self):
        definitions = {
            "C0": ("MD-CORPUS-OPEN; opening corpus excluding yield", "nonnegative"),
            "F0": ("MD-REAL-FLOOR; opening protected real floor", "nonnegative"),
            "Y0": ("MD-YIELD-OPEN; separate unspent liquid yield", "nonnegative"),
            "K": ("FUND-02; bank-confirmed end-period corpus receipt", "nonnegative"),
            "U": ("MD-CAPITAL-MOVEMENT; excludes K, J and reinvestment", "signed"),
            "J": ("MD-CASH-YIELD; net realised yield after investment cash fees", "signed"),
            "Oreq": ("MD-OPERATING-DUE; obligations remain due", "nonnegative"),
            "kappa": ("MD-COST-CAP; ratio of positive current net cash yield", "fraction"),
            "s": ("INV-05; approved period spending fraction", "fraction"),
            "W": ("INV-06; complete prior closing history count", "positive_integer"),
            "Breq": ("MD-BENEFIT-DUE; due benefit obligations", "nonnegative"),
            "Lfuture": ("MD-YIELD-RESERVE; future uniquely reserved cash", "nonnegative"),
            "O": ("MD-OPERATING-DESIGN; proposed use, NOT instruction", "nonnegative"),
            "D": ("MD-DISTRIBUTION-DESIGN; proposed use, NOT instruction", "nonnegative"),
        }
        for name, (definition, constraint) in definitions.items():
            self.add_input(name, definition, "periods" if name == "W" else "fraction" if name in ("kappa", "s") else "local currency", constraint, ENDOWMENT)
        history = self.repeated("history", "MD-SMOOTHED-CORPUS; prior closing corpus observation")
        self.calculate("S", f'({"+".join(history)})/{self.refs["W"]}', [*history, self.refs["W"]], source=ENDOWMENT, predicates=(f'{self.refs["W"]}={len(history)}',))
        operations = (
            ("Cpre", "{C0}+{K}+{U}", ("C0", "K", "U")),
            ("Fpre", "{F0}*(1+{pi})+{K}", ("F0", "pi", "K")),
            ("Ypre", "{Y0}+{J}", ("Y0", "J")),
            ("H", "MAX(0,{Fpre}-{Cpre})", ("Fpre", "Cpre")),
            ("Rpres", "MIN(MAX(0,{Ypre}),{H})", ("Ypre", "H")),
            ("PreservationGap", "{H}-{Rpres}", ("H", "Rpres")),
            ("Ocap", "{kappa}*MAX(0,{J})", ("kappa", "J")),
            ("Ocapacity", "IF(OR({Ypre}<0,{PreservationGap}>0),0,MIN({Oreq},{Ocap},MAX(0,{Ypre}-{Rpres})))", ("Ypre", "PreservationGap", "Oreq", "Ocap", "Rpres")),
            ("OperatingGap", "{Oreq}-{Ocapacity}", ("Oreq", "Ocapacity")),
            ("Scap", "{s}*{S}", ("s", "S")),
            ("Dcapacity", "IF(OR({Ypre}<0,{PreservationGap}>0),0,MIN({Breq},{Scap},MAX(0,{Ypre}-{Rpres}-{Ocapacity}-{Lfuture})))", ("Ypre", "PreservationGap", "Breq", "Scap", "Rpres", "Ocapacity", "Lfuture")),
            ("BenefitGap", "{Breq}-{Dcapacity}", ("Breq", "Dcapacity")),
            ("Rgrowth", "MAX(0,{Ypre}-{Rpres}-{O}-{D}-{Lfuture})", ("Ypre", "Rpres", "O", "D", "Lfuture")),
            ("Yclose", "{Ypre}-{Rpres}-{O}-{D}-{Rgrowth}", ("Ypre", "Rpres", "O", "D", "Rgrowth")),
            ("Cclose", "{Cpre}+{Rpres}+{Rgrowth}", ("Cpre", "Rpres", "Rgrowth")),
            ("Fclose", "{Fpre}+{Rgrowth}", ("Fpre", "Rgrowth")),
            ("FundIdentityResidual", "{Cclose}+{Yclose}-({C0}+{Y0}+{K}+{U}+{J}-{O}-{D})", ("Cclose", "Yclose", "C0", "Y0", "K", "U", "J", "O", "D")),
        )
        for name, expression, dependencies in operations:
            predicates = ()
            if name == "Rgrowth":
                predicates = tuple(condition.format(**self.refs) for condition in (
                    "{Ypre}>=0", "{PreservationGap}=0", "{OperatingGap}=0", "{O}<={Ocapacity}",
                    "{D}<={Dcapacity}", "{Lfuture}<={Ypre}-{Rpres}-{O}-{D}",
                ))
                dependencies = (*dependencies, "PreservationGap", "OperatingGap", "Ocapacity", "Dcapacity")
            self.calculate(name, expression.format(**self.refs), [self.refs[key] for key in dependencies], source=ENDOWMENT, predicates=predicates)
        self.rebuild_row(self.workbook["Reconciliation"], "FundIdentityResidual")

    def geographic(self):
        level = self.model.split("_MODEL")[0]
        if level == "GLOBAL" or level in REGIONS:
            amounts = self.repeated("atomic_external", "MD-ATOMIC-FLOW; unique external row after paired elimination", constraint="signed")
            if level == "AMERICAS":
                self.period_flows()
                amounts = [f"'Period Flow Dates'!E{row}" for row in range(2, self.slots+2)]
            rates = self.repeated("flow_fx", "CUR-03; approved dated USD/local for matched atomic row", "USD/local", "positive")
            translated = [self.calculate(f"AtomicUSD_{index}", f"{amount}*{rate}", [amount, rate], "USD") for index, (amount, rate) in enumerate(zip(amounts, rates), 1)]
            own = self.add_input("own_usd", "MD-OWN-COST; separately owned external flow USD, signed", "USD", "signed")
            atomic = self.total("GlobalUSD" if level == "GLOBAL" else "RegionalUSD", [*translated, own], "USD")
            child_usd = self.repeated("child_gross_usd", "MD-CHILD-GROSS; independent gross child view USD", "USD", "signed")
            internal = self.add_input("internal_usd", "MD-ELIMINATION; matched paired internal USD; explicit zero if views net", "USD", "signed")
            self.calculate("ConsolidationResidual", f'{atomic}-({"+".join(child_usd)}+{own}-{internal})', [atomic, *child_usd, own, internal], "USD")
            self.rebuild_row(self.workbook["Reconciliation"], "ConsolidationResidual")
            if level == "GLOBAL":
                yields = self.repeated("approved_usable_yield_usd", "MD-POOL; compatible fund usable yield USD, unique lots", "USD")
                pool = self.total("Pool", yields, "USD")
                self.calculate("PoolEnvelopeResidual", f'{pool}-{self.refs["A"]}', [pool, self.refs["A"]], "USD")
                self.rebuild_row(self.workbook["Reconciliation"], "PoolEnvelopeResidual")
            if level == "ASIA":
                access = self.add_input("a", "MD-ASIA-ACCESS; accessible cash share", "fraction", "fraction")
                liquidity = self.add_input("L", "MD-LIQUIDITY; identified yield cash")
                due = self.add_input("Due", "MD-OBLIGATIONS; same-currency amount due")
                accessible = self.calculate("Laccess", f"{access}*{liquidity}", [access, liquidity])
                self.calculate("CashGap", f"MAX(0,{due}-{accessible})", [due, accessible])
            if level == "EUROPE":
                invoice = self.add_input("V", "MD-EUROPE-INVOICE; original single invoice")
                drivers = self.repeated("driver", "MD-EUROPE-DRIVER; same-unit sourced allocation driver", "driver unit")
                denominator = self.total("DriverSum", drivers, "driver unit")
                shares = [self.calculate(f"InvoiceShare_{index}", f"{invoice}*{driver}/{denominator}", [invoice, driver, denominator], predicates=(f"{denominator}>0",)) for index, driver in enumerate(drivers, 1)]
                self.calculate("InvoiceResidual", f'{invoice}-({"+".join(shares)})', [invoice, *shares])
                self.rebuild_row(self.workbook["Reconciliation"], "InvoiceResidual")
            if level == "OCEANIA":
                trips = self.repeated("trips", "MD-OCEANIA-TRIPS; approved route trips", "trips", "integer")
                costs = self.repeated("trip_cost", "MD-OCEANIA-ROUTE-COST; cost per trip")
                fixed = self.repeated("route_fixed", "MD-OCEANIA-ROUTE-COST; fixed charge once per route")
                for index, (quantity, cost, charge) in enumerate(zip(trips, costs, fixed), 1):
                    self.calculate(f"RouteNeed_{index}", f"{quantity}*{cost}+{charge}", [quantity, cost, charge])
            if level == "AMERICAS":
                for name in ("Gaward", "Gcash"):
                    self.add_input(name, "FUND-04; award and bank receipt separate, never yield")
            return
        self.cohorts()
        benefits = self.repeated("benefit", "MD-BENEFIT; unique eligible individual amount; not uniform assumption")
        quantities = self.repeated("quantity", "MD-DEMAND; unique service units", "service units")
        costs = self.repeated("unit_cost", "MD-UNIT-COST; same-unit sourced cost")
        operating = self.add_input("own_cost", "MD-OWN-COST; uniquely owned direct operating need")
        cash_need = self.calculate("CashNeed", "+".join(benefits), [*benefits, self.refs["N"]])
        services = [self.calculate(f"ServiceCost_{index}", f"{quantity}*{cost}", [quantity, cost]) for index, (quantity, cost) in enumerate(zip(quantities, costs), 1)]
        service_need = self.total("ServiceNeed", services)
        parts = [cash_need, service_need, operating]
        if level == "PROVINCIAL":
            build = self.repeated("build", "MD-PROVINCE-BUILD; sourced construction due")
            maintenance = self.repeated("maintain", "MD-PROVINCE-LIFECYCLE; maintenance due")
            parts.extend([*build, *maintenance])
        if level == "DISTRICT":
            referrals = self.repeated("referral_cost", "MD-DISTRICT-REFERRAL-COST; unique owned invoice episode")
            parts.append(self.total("ReferralNeed", referrals))
        if level == "CITY":
            fixed = self.repeated("fixed", "MD-CITY-FIXED; once-per-facility fixed cost")
            capacity = self.repeated("capacity", "MD-CITY-CAPACITY; evidenced deliverable service units", "service units")
            deliverable_costs = []
            for index, (quantity, cap, cost, charge) in enumerate(zip(quantities, capacity, costs, fixed), 1):
                deliverable = self.calculate(f"Deliverable_{index}", f"MIN({quantity},{cap})", [quantity, cap], "service units")
                self.calculate(f"Unmet_{index}", f"MAX(0,{quantity}-{cap})", [quantity, cap], "service units")
                deliverable_costs.append(self.calculate(f"DeliverableServiceCost_{index}", f"{deliverable}*{cost}+{charge}", [deliverable, cost, charge]))
            self.total("DeliverableCost", [*deliverable_costs, cash_need, operating])
            parts.extend(fixed)
        own = self.total("OwnNeed", parts)
        if level == "CITY":
            self.calculate("DemandCost", own, [own])
        if level != "COMMUNITY":
            child_needs = self.repeated("child_need", "MD-CHILD-NEED; disjoint independently rebuilt child need")
            self.total("TotalNeed", [own, *child_needs])
        self.calculate("BudgetGap", f'MAX(0,{own}-{self.refs["Retained"] if level != "COMMUNITY" else self.refs["A"]})', [own, self.refs["Retained"] if level != "COMMUNITY" else self.refs["A"]])
        if level == "COUNTRY":
            current, base = self.refs["I_current"], self.refs["I_base"]
            total_need = self.refs["TotalNeed"]
            self.calculate("RealNeed", f"{total_need}*{base}/{current}", [total_need, base, current], predicates=(f"{current}>0",))
            original_cost = self.add_input("indexed_base_cost", "MD-UNIT-COST; contractually index-linked base cost")
            self.calculate("IndexedUnitCost", f"{original_cost}*{current}/{base}", [original_cost, current, base], predicates=(f"{base}>0",))
        self.horizon()
        if level == "DISTRICT":
            due = self.add_input("district_due", "MD-OBLIGATIONS; current district obligations")
            liquid = self.add_input("district_liquidity", "MD-LIQUIDITY; currently available reserved yield")
            self.calculate("CashGap", f"MAX(0,{due}-{liquid})", [due, liquid])

    def period_flows(self):
        sheet = self.sheet("Period Flow Dates", ["Atomic slot", "Recognition date ISO", "Original timezone", "Conversion basis", "Half-open period included amount"])
        for index in range(1, self.slots + 1):
            row = index + 1
            amount = self.refs[f"atomic_external_{index}"]
            sheet.append([f"slot {index}", None, None, None,
                          guarded(f'IF(AND(B{row}>=\'Run Inputs\'!$B$8,B{row}<\'Run Inputs\'!$B$9),{amount},0)', [amount], (f'LEN(B{row})=10', f'C{row}<>""', f'D{row}<>""'))])
        self.calculate("FlowInPeriod", f'SUM(\'Period Flow Dates\'!E2:E{self.slots+1})', [f"'Period Flow Dates'!E{row}" for row in range(2, self.slots+2)])

    def horizon(self):
        due = self.repeated("due", "MD-OBLIGATIONS; unique obligation amount at each due date")
        reservations = self.repeated("reserved_yield", "MD-COMMUNITY-RESERVATION; unique liquid yield-origin reservation")
        sheet = self.sheet("Horizon", ["Slot", "Obligation ID", "Due ISO date", "Reservation ID", "Available ISO date", "Yield lot", "Currency", "Restriction", "Ownership/liquidity evidence", "Cumulative due", "Available reservations", "Funding gap"])
        for index, (obligation, reserve) in enumerate(zip(due, reservations), 2):
            sheet.append([f"slot {index-1}", None, None, None, None, None, None, None, None])
            checks = (
                f'COUNTA(B2:I{self.slots+1})={8*self.slots}',
                *(f'COUNTIF({column}$2:{column}${self.slots+1},{column}{other})=1' for column in ("B", "D", "F") for other in range(2, self.slots+2)),
                *(f'TEXT(DATEVALUE({column}{other}),"yyyy-mm-dd")={column}{other}' for column in ("C", "E") for other in range(2, self.slots+2)),
                f'COUNTIF(G$2:G${self.slots+1},\'Run Inputs\'!$B$7)={self.slots}',
                f'COUNTIF(H$2:H${self.slots+1},\'Run Inputs\'!$B$6)={self.slots}',
            )
            cumulative = "+".join(f'IF(C{other}<=C{index},{amount},0)' for other, amount in enumerate(due, 2))
            available = "+".join(f'IF(E{other}<=C{index},{amount},0)' for other, amount in enumerate(reservations, 2))
            sheet.cell(index, 10, guarded(cumulative, due, checks))
            sheet.cell(index, 11, guarded(available, reservations, checks))
            sheet.cell(index, 12, guarded(f"MAX(0,J{index}-K{index})", [f"J{index}", f"K{index}"]))

    def cohorts(self):
        sheet = self.sheet("Cohort Ownership", ["Benefit slot", "Pseudonymous ID", "Paying owner", "Eligibility", "Consent/rule evidence", "Effective date", "Review due", "Unique included person"])
        for index in range(2, self.slots + 2):
            sheet.append([f"slot {index-1}", None, None, "UNKNOWN", None, None, None,
                          guarded("1", [], (f'B{index}<>""', f'C{index}=\'Run Inputs\'!$B$4', f'D{index}="PASS"', f'E{index}<>""', f'LEN(F{index})=10', f'F{index}<=\'Run Inputs\'!$B$10', f'LEN(G{index})=10', f'G{index}>=\'Run Inputs\'!$B$10', f'COUNTIF(B$2:B${self.slots+1},B{index})=1'))])
        self.list_validation(sheet, f"D2:D{self.slots+1}", "PASS,FAIL,UNKNOWN")
        self.calculate("N", f"SUM('Cohort Ownership'!H2:H{self.slots+1})", [f"'Cohort Ownership'!H{row}" for row in range(2, self.slots+2)], "persons")

    def sources(self):
        sheet = self.sheet("Sources", ["Source path", "SHA-256 exact bytes", "Line", "Verbatim source text / formula definition"])
        paths = sorted({CHARTER, GOVERNANCE, ENDOWMENT, STRESS, self.source,
                        "08_Financial_Models/GLOBAL_MODEL.md", "08_Financial_Models/QUALITY_STANDARD.md",
                        "20_Brand/KORENATION_BRAND_GUIDE.md", "20_Brand/AFRA_BRAND_GUIDE.md",
                        "_tooling/brand.py", "_tooling/generate_structure.py"})
        self.source_hashes = {}
        output_row = 2
        for relative in paths:
            raw = (self.root / relative).read_bytes()
            digest = hashlib.sha256(raw).hexdigest()
            self.source_hashes[relative] = digest
            for line_number, line in enumerate(raw.decode("utf-8-sig").splitlines(), 1):
                sheet.append([relative, digest, line_number, line])
                sheet.cell(output_row, 4).data_type = "s"
                output_row += 1

    def finish(self):
        from openpyxl.comments import Comment
        from openpyxl.styles import Alignment, Font, PatternFill, Protection
        from openpyxl.utils import get_column_letter

        for sheet in self.workbook:
            sheet.sheet_format.outlineLevelCol = 0
            for row in sheet:
                for cell in row:
                    formula = cell.data_type == "f"
                    if formula and len(cell.value) > 8192:
                        raise ValueError("Excel formula length exceeded; reduce --slots and partition compatible instances")
                    cell.protection = Protection(locked=formula)
                    cell.font = Font(name="Trebuchet MS", size=10, color=self.palette["ink"].lstrip("#"))
                    cell.alignment = Alignment(vertical="top", wrap_text=True)
                    cell.fill = PatternFill("solid", fgColor=self.palette["paper" if cell.row % 2 else "white"].lstrip("#"))
                    if formula:
                        cell.comment = Comment("Design preview. Sources and Variable Dictionary provide the governing equations. Blank inputs must remain BLOCKED_INPUT. Independent Decimal rebuild required.", "AFRA Global")
                        cell.number_format = "0.###############;[Red]-0.###############;0"
            for cell in sheet[1]:
                cell.font = Font(name="Georgia", size=11, bold=True, color=self.palette["white"].lstrip("#"))
                cell.fill = PatternFill("solid", fgColor=self.palette["forest"].lstrip("#"))
            for column in range(1, sheet.max_column + 1):
                sheet.column_dimensions[get_column_letter(column)].width = 28 if column != 1 else 38
            sheet.row_dimensions[1].height = 36
            sheet.auto_filter.ref = sheet.dimensions
            sheet.protection.sheet = True
            sheet.protection.autoFilter = False
            sheet.print_options.horizontalCentered = True
            sheet.sheet_properties.pageSetUpPr.fitToPage = True
            sheet.page_setup.orientation = "landscape"
            sheet.page_setup.paperSize = sheet.PAPERSIZE_A3
            sheet.page_setup.fitToWidth = 1
            sheet.page_setup.fitToHeight = 0
            sheet.print_title_rows = "1:1"
            sheet.oddHeader.center.text = "AFRA Global + KoreNation | INTERNAL DRAFT"
            sheet.oddFooter.center.text = "Design only | Not a financial instruction | &P / &N"
        self.workbook["Read Me"].column_dimensions["B"].width = 115
        for row in range(2, self.workbook["Read Me"].max_row + 1):
            self.workbook["Read Me"].row_dimensions[row].height = 54
        self.workbook["Sources"].column_dimensions["D"].width = 110
        self.workbook["Sources"].column_dimensions["B"].width = 70
        self.workbook["Variable Dictionary"].column_dimensions["C"].width = 75
        self.results.column_dimensions["D"].width = 65
        self.controls.column_dimensions["A"].width = 65
        return self.workbook


def build_workbook(model: str, slots: int = 3, root: Path = ROOT) -> DesignBook:
    if model not in MODELS:
        raise ValueError("Unknown financial deliverable")
    book = DesignBook(model, slots, root)
    book.common()
    if model == "BENJII_GLOBAL_ENDOWMENT":
        book.endowment()
    elif model not in ("MODEL_GOVERNANCE", "STRESS_TEST_LIBRARY"):
        book.geographic()
    book.finish()
    return book


def workbook_bytes(workbook) -> bytes:
    buffer = io.BytesIO()
    for sheet in workbook:
        sheet.column_dimensions.to_tree()
    workbook.properties.modified = FIXED_TIME
    workbook.save(buffer)
    output = io.BytesIO()
    with zipfile.ZipFile(buffer) as source, zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as target:
        for name in sorted(source.namelist()):
            data = source.read(name)
            if name == "docProps/core.xml":
                data = re.sub(rb"(<dcterms:modified[^>]*>)[^<]+", rb"\g<1>2000-01-01T00:00:00Z", data)
            info = zipfile.ZipInfo(name, (2000, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            target.writestr(info, data)
    return output.getvalue()


def libreoffice_path() -> str | None:
    return shutil.which("soffice.com") or next((str(path) for path in (
        Path("C:/Program Files/LibreOffice/program/soffice.com"),
        Path("C:/Program Files (x86)/LibreOffice/program/soffice.com"),
        Path("C:/Program Files/LibreOffice/program/soffice.exe"),
        Path("C:/Program Files (x86)/LibreOffice/program/soffice.exe"),
    ) if path.exists()), None) or shutil.which("soffice")


def recalculate_copy(source: Path, output: Path, profile: Path) -> Path:
    executable = libreoffice_path()
    if not executable:
        raise RuntimeError("LibreOffice unavailable; calculation engine validation NOT performed")
    output.mkdir(parents=True, exist_ok=True)
    print(f"LibreOffice: recalculating design copy {source.name}", flush=True)
    completed = subprocess.run([executable, f"-env:UserInstallation={profile.resolve().as_uri()}", "--headless", "--convert-to", "xlsx", "--outdir", str(output), str(source)], timeout=90, check=True)
    result = output / source.name
    if not result.exists():
        raise RuntimeError(f"LibreOffice produced no workbook (exit {completed.returncode})")
    return result


def export_all(output: Path, slots: int = 3) -> list[dict]:
    output.mkdir(parents=True, exist_ok=True)
    entries = []
    for model in MODELS:
        print(f"Exporting design: {model}", flush=True)
        book = build_workbook(model, slots)
        data = workbook_bytes(book.workbook)
        path = output / f"{model}.xlsx"
        path.write_bytes(data)
        entries.append({"path": path.name, "sha256": hashlib.sha256(data).hexdigest(),
                        "sheets": len(book.workbook.sheetnames),
                        "formulas": sum(cell.data_type == "f" for sheet in book.workbook for row in sheet for cell in row),
                        "source_sha256": book.source_hashes})
    manifest = {"version": VERSION, "classification": "INTERNAL DRAFT - design only", "input_state": "UNSET", "run_state": BLOCKED,
                "calculation": "openpyxl does not calculate; source formula caches empty; Excel untested",
                "precision": "Binary spreadsheet previews require independent exact Decimal rebuild; not CUR-04 accounting outputs",
                "slots": slots, "workbooks": entries}
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return entries


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--slots", type=int, default=3, help="Exact adopted input-set capacity; not a financial assumption")
    parser.add_argument("--verify-libreoffice", action="store_true", help="Recalculate temporary copies and require every blank financial preview to stay blocked")
    arguments = parser.parse_args()
    output = ROOT / "exports/xlsx"
    correlation = str(uuid.uuid4())
    try:
        entries = export_all(output, arguments.slots)
        verification = "NOT_REQUESTED; Excel untested"
        if arguments.verify_libreoffice:
            from openpyxl import load_workbook

            if not libreoffice_path():
                verification = "UNAVAILABLE; LibreOffice and Excel calculated values NOT tested"
            else:
                with tempfile.TemporaryDirectory(prefix="afra-xlsx-verify-") as temporary:
                    base = Path(temporary)
                    for entry in entries:
                        path = recalculate_copy(output / entry["path"], base / "calculated", base / "profile")
                        workbook = load_workbook(path, data_only=True)
                        if workbook["Run Controls"]["F2"].value != BLOCKED or any(row[1].value != BLOCKED for row in workbook["Calculations"].iter_rows(min_row=2)):
                            raise ValueError(f"Blank workbook failed closed-gate validation: {entry['path']}")
                verification = "PASS: LibreOffice recalculated blank copies; every financial preview BLOCKED_INPUT. Excel untested."
        event = {"eventType": "AFRA_XLSX_DESIGN_EXPORTED", "correlationId": correlation, "causationId": correlation,
                 "timestampUtc": datetime.now(timezone.utc).isoformat(), "source": "export_workbooks", "severity": "LOW",
                 "workbook_count": len(entries), "verification": verification}
        (output / "verification.json").write_text(json.dumps(event, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(event))
        return 0
    except Exception as error:
        print(json.dumps({"eventType": "AFRA_XLSX_EXPORT_FAILED", "correlationId": correlation, "causationId": correlation,
                          "timestampUtc": datetime.now(timezone.utc).isoformat(), "source": "export_workbooks", "severity": "HIGH",
                          "error": str(error), "routing": "Offline artifact tool; parent must route failures through approved EventBus/Teams boundary"}))
        raise


if __name__ == "__main__":
    raise SystemExit(main())