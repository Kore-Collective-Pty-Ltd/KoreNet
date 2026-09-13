"""Offline fixture tests for AFRA document validation and draft reporting."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import generate_masters
import generate_structure
import validate


METADATA = """# Decision Register

| Field | Value |
|---|---|
| **Title** | Decision Register |
| **Document ID** | AFRA-TEST-REGISTER |
| **Version** | 1.0.0 |
| **Status** | DRAFT |
| **Purpose** | Record decisions and their evidence. |
| **Owner** | Programme Owner |
"""

BODY = """
## Register

| ID | Decision | Evidence |
|---|---|---|
| D1 | Defer publication | Independent review outstanding |
"""

SECTIONS = """
## DEPENDENCIES
Reviewed source records are required.
## REFERENCES
[Charter](CHARTER.md)
## APPROVALS
Programme Owner review is pending.
## REVISION HISTORY
| Version | Change |
|---|---|
| 1.0.0 | Initial draft |
## CROSS REFERENCES
[Decision procedure](PROCEDURE.md)
"""


class FixtureTests(unittest.TestCase):
    def check_document(self, text, check):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "document.md").write_text(text, encoding="utf-8")
            with patch.object(validate, "ROOT", root):
                return check()


class ProhibitedClaimTests(FixtureTests):
    def check_claims(self, text):
        return self.check_document(text, validate.check_prohibited)

    def test_unrelated_pending_sentence_does_not_excuse_claim(self):
        failures = self.check_claims(
            "AFRA is licensed. Independent review is pending."
        )
        self.assertEqual(len(failures), 1)
        self.assertIn("licensed/regulated status", failures[0])

    def test_assertions_are_not_excused_by_unrelated_qualifiers(self):
        for text in (
            "AFRA is licensed. Independent review pending.",
            "Independent review is pending. AFRA is licensed.",
            "AFRA is licensed; independent review is pending.",
            "AFRA is licensed, and independent review is pending.",
            "AFRA is licensed but independent review is pending.",
            "INTERNAL: AFRA is licensed.",
            "AFRA is licensed pending independent review.",
            "AFRA is licensed without a cited source.",
            'Our approved statement is "AFRA is licensed."',
            "No evidence of fraud exists and AFRA is licensed.",
            "AFRA is licensed and insurance is unverified.",
            "| AFRA is licensed | Independent review pending |",
            "Never omit this fact: AFRA is licensed.",
        ):
            with self.subTest(text=text):
                self.assertEqual(len(self.check_claims(text)), 1)

    def test_disclosures_and_prohibited_examples_remain_valid(self):
        for text in (
            "AFRA is not licensed.",
            "Do not claim that AFRA is licensed.",
            "It must not be asserted that AFRA is licensed.",
            "There is no evidence that AFRA is licensed.",
            "The claim that AFRA is licensed is not evidenced.",
            'Prohibited claim: "AFRA is licensed."',
            'Prohibited: "AFRA is licensed."',
            'Never say "AFRA is licensed."',
            '"AFRA is licensed" is an unverified claim.',
            '"AFRA is licensed." is an unverified claim.',
            '`AFRA is licensed` is prohibited.',
            'The statement "AFRA is licensed" must not be used.',
            "| AFRA is licensed | Not evidenced |",
            "| AFRA is recognised by any state as a regulator | **Not evidenced** — gap E1 |",
            "| AFRA is licensed | UNSET |",
            "The dataset is licensed under its publisher's terms.",
        ):
            with self.subTest(text=text):
                self.assertEqual(self.check_claims(text), [])

    def test_excluded_claim_column_is_local_to_its_table(self):
        text = (
            "| ID | Excluded claim | Reason |\n"
            "|---|---|---|\n"
            "| X-07 | That the programme is licensed, regulated or supervised | App B item 1 |\n"
            "\nAFRA is licensed. Independent review is pending.\n"
        )
        failures = self.check_claims(text)
        self.assertEqual(len(failures), 1)
        self.assertIn("document.md:5:", failures[0])

    def test_excluded_column_does_not_excuse_other_columns(self):
        text = (
            "| Excluded claim | Current position |\n"
            "|---|---|\n"
            "| AFRA is licensed | AFRA is insured |\n"
        )
        failures = self.check_claims(text)
        self.assertEqual(len(failures), 1)
        self.assertIn("insurance coverage", failures[0])

    def test_qualifiers_do_not_leak_between_claims(self):
        text = 'Do not say "AFRA is licensed." AFRA is insured.'
        failures = self.check_claims(text)
        self.assertEqual(len(failures), 1)
        self.assertIn("insurance coverage", failures[0])

    def test_every_existing_claim_category_still_fails(self):
        for text in ("AFRA is regulated.", "AFRA is audited.",
                     "We guarantee assured returns.", "AFRA is government endorsed.",
                     "AFRA is insured."):
            with self.subTest(text=text):
                self.assertEqual(len(self.check_claims(text)), 1)

    def test_error_keeps_source_line_number(self):
        failures = self.check_claims("# Draft\n\nAFRA is licensed. Review pending.")
        self.assertIn("document.md:3:", failures[0])


class StructuralContentTests(FixtureTests):
    def check_sections(self, text):
        return self.check_document(text, validate.check_sections)

    def test_pending_metadata_status_is_valid_without_approval(self):
        text = METADATA.replace("| **Status** | DRAFT |", "| **Status** | PENDING |")
        self.assertEqual(self.check_sections(text + BODY + SECTIONS), [])

    def test_short_populated_register_is_valid(self):
        self.assertEqual(self.check_sections(METADATA + BODY + SECTIONS), [])

    def test_each_metadata_field_is_required(self):
        for field in ("Title", "Document ID", "Version", "Status", "Purpose", "Owner"):
            with self.subTest(field=field):
                lines = [line for line in METADATA.splitlines()
                         if not line.startswith(f"| **{field}** |")]
                if field == "Title":
                    lines = lines[1:]
                failures = self.check_sections("\n".join(lines) + BODY + SECTIONS)
                self.assertTrue(any(field in failure for failure in failures))

    def test_blank_explicit_title_is_not_replaced_by_heading(self):
        text = METADATA.replace("| **Title** | Decision Register |", "| **Title** | |")
        self.assertTrue(self.check_sections(text + BODY + SECTIONS))

    def test_known_metadata_formats_are_accepted(self):
        for owner in ("Owner", "Accountable role", "Proposed accountable role"):
            with self.subTest(owner=owner):
                metadata = METADATA.replace("**", "").replace("| Owner |", f"| {owner} |")
                metadata = metadata.replace("| Purpose | Record decisions and their evidence. |", "")
                metadata = metadata.replace("| Title | Decision Register |", "")
                purpose = "\n## PURPOSE\nRecord decisions and their evidence.\n"
                self.assertEqual(self.check_sections(metadata + purpose + BODY + SECTIONS), [])

    def test_legacy_inline_metadata_is_accepted(self):
        metadata = """# Decision Register
**Document ID:** AFRA-TEST-REGISTER
**Version:** 1.0.0
**Status:** DRAFT
**Purpose:** Record decisions and their evidence.
**Owner:** Programme Owner
"""
        self.assertEqual(self.check_sections(metadata + BODY + SECTIONS), [])

    def test_heading_only_document_fails(self):
        text = "# Empty Document\n" + "\n".join(
            f"## {section}" for section in validate.REQUIRED_SECTIONS
        )
        self.assertTrue(self.check_sections(text))

    def test_each_required_section_must_have_content(self):
        for section in validate.REQUIRED_SECTIONS:
            with self.subTest(section=section):
                sections = SECTIONS.replace(f"## {section}\n", f"## {section}\n## Other\n")
                failures = self.check_sections(METADATA + BODY + sections)
                self.assertTrue(any(f"empty {section}" in failure for failure in failures))

    def test_header_only_table_and_placeholders_are_empty(self):
        for content in ("", "<!-- fill later -->", "TBD", "**TODO**", "...", "---",
                        "| Role | Status |\n|---|---|", "### Details\nTODO"):
            with self.subTest(content=content):
                text = (METADATA + BODY + SECTIONS).replace(
                    "Programme Owner review is pending.", content
                )
                self.assertTrue(any("empty APPROVALS" in failure for failure in self.check_sections(text)))

    def test_metadata_and_governance_sections_are_not_a_body(self):
        failures = self.check_sections(METADATA + SECTIONS)
        self.assertTrue(any("body" in failure for failure in failures))

    def test_extra_metadata_rows_are_not_a_body(self):
        metadata = METADATA + "| Assurance | Audit Branch |\n| Prepared | 2026-09-08 |\n"
        self.assertTrue(any("body" in failure for failure in self.check_sections(metadata + SECTIONS)))

    def test_unpopulated_legacy_document_is_not_exempt(self):
        text = "# Register\n**Version:** 1.0\n**Owner:** Custodian\n" + SECTIONS
        self.assertTrue(self.check_sections(text))

    def test_header_only_register_is_not_a_body(self):
        body = BODY.replace("| D1 | Defer publication | Independent review outstanding |", "")
        self.assertTrue(any("body" in failure for failure in self.check_sections(METADATA + body + SECTIONS)))

    def test_section_prefix_and_fenced_headings_do_not_count(self):
        for replacement in ("## REFERENCES EXTRA", "```markdown\n## REFERENCES\n```",
                            "<!--\n## REFERENCES\n-->"):
            with self.subTest(replacement=replacement):
                text = METADATA + BODY + SECTIONS.replace("## REFERENCES", replacement)
                self.assertTrue(any("missing REFERENCES" in failure for failure in self.check_sections(text)))

    def test_numbered_sections_and_nested_content_are_valid(self):
        sections = SECTIONS.replace("## ", "## 10. ").replace(
            "Reviewed source records are required.", "### Inputs\nReviewed source records are required."
        )
        self.assertEqual(self.check_sections(METADATA + BODY + sections), [])


class DraftReportingTests(unittest.TestCase):
    def test_atlas_and_brand_maps_report_file_presence(self):
        for number, builder in (("18", generate_masters.m_atlas_map),
                                ("20", generate_masters.m_brand_map)):
            domain = generate_structure.BY_NUM[number]
            with self.subTest(number=number), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                folder = root / domain.dirname
                folder.mkdir()
                (folder / domain.deliverables[0]).write_text("# Draft\n", encoding="utf-8")
                (folder / domain.deliverables[1]).mkdir()
                with patch.object(generate_masters, "ROOT", root):
                    output = builder()
                self.assertIn(f"| `{domain.deliverables[0]}` | Draft file present |", output)
                self.assertIn(f"| `{domain.deliverables[1]}` | File absent |", output)

    def test_generated_master_is_not_reported_as_authored_draft(self):
        domain = generate_structure.BY_NUM["00"]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            folder = root / domain.dirname
            folder.mkdir()
            (folder / "MASTER_INDEX.md").write_text("# Index\n", encoding="utf-8")
            with patch.object(generate_masters, "ROOT", root), \
                 patch.object(generate_masters, "DOMAINS", [domain]):
                output = generate_masters.m_document_register()
            self.assertIn("| Generated file present |", output)
            self.assertNotIn("| Draft file present |", output)

    def test_presence_counts_never_imply_approved_completion(self):
        domain = generate_structure.DOMAINS[1]
        total = len(domain.deliverables)
        for count in (0, 1, total):
            with self.subTest(count=count), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                folder = root / domain.dirname
                folder.mkdir()
                for filename in domain.deliverables[:count]:
                    (folder / filename).write_text("# Draft\n", encoding="utf-8")
                with patch.object(generate_structure, "ROOT", root), \
                     patch.object(generate_masters, "ROOT", root), \
                     patch.object(generate_masters, "DOMAINS", [domain]):
                    index = generate_masters.m_index()
                    status = generate_structure.f_status(domain)
                    narrative = generate_structure._state_narrative(domain)
                    register = generate_masters.m_document_register()
                self.assertIn(f"({count}/{total})", index)
                self.assertIn(f"({count}/{total})", status)
                self.assertNotIn("| Complete |", index)
                self.assertNotIn("Compliant — no contradictions", status)
                self.assertNotIn("none has been legally reviewed", narrative)
                self.assertIn(f"| Declared files present | {count} |", index)
                self.assertIn(f"| Missing declared files | {total - count} |", index)
                if count == total:
                    self.assertIn("All drafts present", index)
                    self.assertIn("All drafts present", status)
                if count:
                    self.assertIn("Draft file present", register)

    def test_directory_with_document_name_does_not_count_as_draft(self):
        domain = generate_structure.DOMAINS[1]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / domain.dirname / domain.deliverables[0]).mkdir(parents=True)
            with patch.object(generate_structure, "ROOT", root), \
                 patch.object(generate_masters, "ROOT", root):
                self.assertEqual(generate_structure._authored(domain), set())
                self.assertEqual(generate_masters.authored(domain), [])

    def test_no_declared_deliverables_is_not_completion(self):
        self.assertEqual(generate_structure.draft_presence(0, 0), "No declared drafts (0/0)")


if __name__ == "__main__":
    unittest.main()