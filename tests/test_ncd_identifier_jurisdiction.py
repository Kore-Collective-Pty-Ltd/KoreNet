from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
PORTAL_DIR = ROOT / "services" / "ncd-portal"


@pytest.fixture(scope="module")
def portal_module(tmp_path_factory):
    os.environ["AUTH_SESSION_SECRET"] = "test-session-secret-32-characters-minimum"
    os.environ["AUTH_BYPASS_PATHS"] = "/,/auth,/static,/health,/ready"
    os.environ["KORENET_NCD_PG_REGISTRY"] = "0"
    if str(PORTAL_DIR) not in sys.path:
        sys.path.insert(0, str(PORTAL_DIR))
    spec = importlib.util.spec_from_file_location(
        "ncd_jurisdiction_app", PORTAL_DIR / "app.py"
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("DATA_DIR", str(tmp_path_factory.mktemp("ncd-jurisdiction")))
        spec.loader.exec_module(module)
        yield module


@pytest.mark.parametrize(
    "country",
    ["US", "us", " US ", "USA", "United States", "UNITED STATES OF AMERICA"],
)
def test_cins_not_applicable_to_us_issuers(portal_module, country):
    assert portal_module._cins_applicable(country) is False


@pytest.mark.parametrize("country", ["CA", "can", "Canada"])
def test_cins_not_applicable_to_canadian_issuers(portal_module, country):
    assert portal_module._cins_applicable(country) is False


@pytest.mark.parametrize("country", ["GB", "ZA", "DE", "JP", "SG"])
def test_cins_applicable_to_foreign_issuers(portal_module, country):
    assert portal_module._cins_applicable(country) is True


@pytest.mark.parametrize("isin", ["US0378331005", "us0378331005", "CA0679011084"])
def test_us_or_canadian_isin_excludes_cins_regardless_of_country(portal_module, isin):
    assert portal_module._cins_applicable("", isin) is False
    assert portal_module._cins_applicable("GB", isin) is False


def test_foreign_isin_permits_cins(portal_module):
    assert portal_module._cins_applicable("GB", "GB0002634946") is True


def test_missing_jurisdiction_data_permits_cins(portal_module):
    assert portal_module._cins_applicable("", "") is True


def test_generated_cins_remains_structurally_valid(portal_module):
    cins = portal_module.generate_cins("ZA")
    assert len(cins) == 9
    assert portal_module.validate_cins(cins) is True
