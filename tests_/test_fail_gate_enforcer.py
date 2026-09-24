"""Tests for FailGateEnforcer -- regex scanning, category classification,
module resolution, and fail-closed error handling."""

import re
from unittest.mock import MagicMock, patch

from korenet_infrastructure.sovereign.fail_gate_enforcer import (
    ALL_MODULES,
    BANNED_PATTERN_CATEGORIES,
    BANNED_PATTERNS,
    EXTRA_FAIL_GATED_MODULES,
    FailGateEnforcer,
    ModuleValidationResult,
    _build_pattern_regex,
)

# ---------------------------------------------------------------------------
# BANNED_PATTERN_CATEGORIES / BANNED_PATTERNS consistency
# ---------------------------------------------------------------------------


def test_banned_patterns_derived_from_categories():
    """BANNED_PATTERNS must be exactly the keys of BANNED_PATTERN_CATEGORIES."""
    assert BANNED_PATTERNS == list(BANNED_PATTERN_CATEGORIES)


def test_all_categories_are_known():
    """Every value in BANNED_PATTERN_CATEGORIES must be a recognised bucket."""
    valid = {"stubs", "hardwired", "placeholders", "simulators"}
    for pat, cat in BANNED_PATTERN_CATEGORIES.items():
        assert cat in valid, f"Pattern {pat!r} has unknown category {cat!r}"


def test_category_keys_are_lowercase():
    """Keys must be lowercase so matched_text.lower() lookups work."""
    for key in BANNED_PATTERN_CATEGORIES:
        assert key == key.lower(), f"Key {key!r} must be lowercase"


# ---------------------------------------------------------------------------
# _build_pattern_regex / _BANNED_RE
# ---------------------------------------------------------------------------


class TestBuildPatternRegex:
    def setup_method(self):
        self.regex = FailGateEnforcer._BANNED_RE

    def test_stub_matches_standalone(self):
        assert self.regex.search("this is a stub function")

    def test_stub_capitalised_matches(self):
        """Case-insensitive: 'Stub' should match."""
        assert self.regex.search("this is a Stub function")

    def test_stub_does_not_match_inside_word(self):
        """'no_stubs' should NOT trigger 'stub' -- word boundary required."""
        assert self.regex.search("no_stubs") is None

    def test_not_implemented_matches(self):
        assert self.regex.search("raise not implemented error")

    def test_hardcoded_matches(self):
        assert self.regex.search("# hardcoded account value")

    def test_hardwired_matches(self):
        assert self.regex.search("hardwired routing")

    def test_static_data_matches(self):
        assert self.regex.search("static data payload")

    def test_pass_hash_matches(self):
        """'pass  #' (two spaces) should match."""
        assert self.regex.search("        pass  # pragma")

    def test_pass_single_space_hash_no_match(self):
        """'pass # comment' (single space) should NOT match the 'pass  #' pattern."""
        m = self.regex.search("pass # comment")
        # The pattern is "pass  #" with two spaces; single-space should not match it.
        if m:
            assert m.group() != "pass  #"

    def test_todo_matches(self):
        assert self.regex.search("# TODO: clean up later")

    def test_todo_lowercase_matches(self):
        """Case-insensitive: 'todo' should match just like 'TODO'."""
        assert self.regex.search("# todo: clean up later")

    def test_todo_mixed_case_matches(self):
        assert self.regex.search("# Todo: clean up later")

    def test_fixme_matches(self):
        assert self.regex.search("# FIXME: broken edge case")

    def test_fixme_lowercase_matches(self):
        assert self.regex.search("# fixme: broken edge case")

    def test_mock_matches_standalone(self):
        assert self.regex.search("use mock data")

    def test_mock_capitalised_matches(self):
        assert self.regex.search("use Mock data")

    def test_mock_does_not_match_inside_word(self):
        assert self.regex.search("hammock") is None

    def test_fake_matches(self):
        assert self.regex.search("return fake value")

    def test_placeholder_matches(self):
        assert self.regex.search("this is a placeholder")

    def test_simulator_matches(self):
        assert self.regex.search("run the simulator")

    def test_hack_matches(self):
        assert self.regex.search("# HACK: workaround for now")

    def test_hack_lowercase_matches(self):
        assert self.regex.search("# hack: workaround for now")

    def test_in_memory_matches(self):
        assert self.regex.search("backend switched to in_memory mode")

    def test_in_memory_hyphenated_matches(self):
        assert self.regex.search("using in-memory backend")

    def test_fallback_matches(self):
        assert self.regex.search("graceful fallback engaged")

    def test_simulation_matches(self):
        assert self.regex.search("failure simulation enabled")

    def test_regex_is_eagerly_compiled(self):
        """_BANNED_RE must be a compiled Pattern, not None (eager init)."""
        assert isinstance(FailGateEnforcer._BANNED_RE, re.Pattern)

    def test_clean_line_no_match(self):
        assert self.regex.search("result = compute(x, y)") is None


# ---------------------------------------------------------------------------
# _scan_source -- category counting
# ---------------------------------------------------------------------------


class TestScanSource:
    def setup_method(self):
        self.enforcer = FailGateEnforcer()

    def test_clean_source_passes(self):
        source = "def hello():\n    return 'world'\n"
        result = self.enforcer._scan_source(source)
        assert result.passed is True
        assert result.stubs_found == 0
        assert result.hardwired_found == 0
        assert result.placeholders_found == 0
        assert result.simulators_found == 0
        assert result.banned_patterns_found == []

    def test_stub_counted_correctly(self):
        source = "def f():\n    raise stub error\n"
        result = self.enforcer._scan_source(source)
        assert result.passed is False
        assert result.stubs_found == 1

    def test_placeholder_counted_correctly(self):
        source = "# TODO: finish this\n# FIXME: broken\n"
        result = self.enforcer._scan_source(source)
        assert result.passed is False
        assert result.placeholders_found == 2

    def test_hardwired_counted_correctly(self):
        source = "# hardcoded value\nconfig uses static data\n"
        result = self.enforcer._scan_source(source)
        assert result.passed is False
        assert result.hardwired_found == 2

    def test_placeholder_lowercase_counted(self):
        """Case-insensitive: 'todo' and 'fixme' should be counted as placeholders."""
        source = "# todo: finish this\n# fixme: broken\n"
        result = self.enforcer._scan_source(source)
        assert result.passed is False
        assert result.placeholders_found == 2

    def test_simulator_counted_correctly(self):
        source = "data = fake\nrun mock server\n"
        result = self.enforcer._scan_source(source)
        assert result.passed is False
        assert result.simulators_found == 2

    def test_in_memory_and_fallback_counted_as_simulators(self):
        source = "using in-memory backend\nlocal in_memory store\ngraceful fallback\n"
        result = self.enforcer._scan_source(source)
        assert result.passed is False
        assert result.simulators_found == 3

    def test_mixed_categories(self):
        source = "stub function\n" "# hardcoded value\n" "# TODO: later\n" "fake data\n"
        result = self.enforcer._scan_source(source)
        assert result.passed is False
        assert result.stubs_found == 1
        assert result.hardwired_found == 1
        assert result.placeholders_found == 1
        assert result.simulators_found == 1
        assert len(result.banned_patterns_found) == 4

    def test_production_grade_false_when_failed(self):
        result = self.enforcer._scan_source("stub")
        assert result.production_grade is False

    def test_production_grade_true_when_passed(self):
        result = self.enforcer._scan_source("clean code")
        assert result.production_grade is True


# ---------------------------------------------------------------------------
# validate_module -- import failure vs source unavailable
# ---------------------------------------------------------------------------


class TestValidateModule:
    def setup_method(self):
        self.enforcer = FailGateEnforcer()

    def test_nonexistent_module_returns_import_failed(self):
        result = self.enforcer.validate_module("totally_nonexistent_xyz")
        assert result.passed is False
        assert result.production_grade is False
        assert any("IMPORT_FAILED" in p for p in result.banned_patterns_found)

    def test_source_unavailable_when_getsource_fails(self):
        """If import succeeds but getsource raises, label should be SOURCE_UNAVAILABLE."""
        fake_mod = MagicMock()
        with (
            patch("importlib.import_module", return_value=fake_mod),
            patch("inspect.getsource", side_effect=OSError("could not get source")),
        ):
            result = self.enforcer.validate_module("some_c_extension")
        assert result.passed is False
        assert any("SOURCE_UNAVAILABLE" in p for p in result.banned_patterns_found)
        assert not any("IMPORT_FAILED" in p for p in result.banned_patterns_found)

    def test_result_stored_in_validation_results(self):
        self.enforcer.validate_module("totally_nonexistent_xyz")
        assert "totally_nonexistent_xyz" in self.enforcer.validation_results


# ---------------------------------------------------------------------------
# _resolve_module_package
# ---------------------------------------------------------------------------


class TestResolveModulePackage:
    def test_all_modules_resolve_to_sovereign(self):
        """Every entry in ALL_MODULES must resolve to korenet_infrastructure.sovereign.*."""
        for mod in ALL_MODULES:
            fq = FailGateEnforcer._resolve_module_package(mod)
            assert fq.startswith(
                "korenet_infrastructure.sovereign."
            ), f"{mod} resolved to {fq}, expected sovereign prefix"

    def test_extra_fail_gated_modules_stay_fully_qualified(self):
        for mod in EXTRA_FAIL_GATED_MODULES:
            fq = FailGateEnforcer._resolve_module_package(mod)
            assert fq == mod

    def test_fail_gate_enforcer_resolves_to_sovereign(self):
        fq = FailGateEnforcer._resolve_module_package("fail_gate_enforcer")
        assert fq == "korenet_infrastructure.sovereign.fail_gate_enforcer"

    def test_unknown_module_resolves_to_services(self):
        fq = FailGateEnforcer._resolve_module_package("some_random_service")
        assert fq == "korenet_infrastructure.services.some_random_service"
