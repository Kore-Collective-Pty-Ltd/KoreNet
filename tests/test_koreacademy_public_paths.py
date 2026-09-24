"""KoreAcademy public browsing must not expose authenticated surfaces.

Bypass matching is exact-or-slash-delimited, so a bare "/" entry exposes only the
landing page - but a stray "/admin" or "/tutor" entry would be a real hole.
"""

import os

import yaml

_MANIFEST = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "services",
    "koreacademy",
    "k8s.yaml",
)

MUST_STAY_AUTHENTICATED = [
    "/admin",
    "/tutor",
    "/exam",
    "/certificate",
    "/dashboard",
    "/my",
    "/my/certifications",
    "/api/academy/sitrep",
]

MUST_BE_PUBLIC = [
    "/",
    "/course",
    "/paths",
    "/catalogue",
    "/prospectus",
    "/api/academy/catalogue",
]


def _bypass_paths() -> list:
    with open(_MANIFEST, encoding="utf-8") as handle:
        docs = [d for d in yaml.safe_load_all(handle) if d]
    deployments = [d for d in docs if d.get("kind") == "Deployment"]
    assert deployments, "no Deployment in koreacademy manifest"
    env = {
        e["name"]: e.get("value", "")
        for e in deployments[0]["spec"]["template"]["spec"]["containers"][0]["env"]
    }
    raw = env.get("AUTH_BYPASS_PATHS", "")
    return [p.strip() for p in raw.split(",") if p.strip()]


def test_public_browsing_paths_are_anonymous():
    paths = _bypass_paths()
    missing = [p for p in MUST_BE_PUBLIC if p not in paths]
    assert not missing, f"expected anonymous access: {missing}"


def test_authenticated_surfaces_are_not_bypassed():
    paths = _bypass_paths()
    exposed = [p for p in MUST_STAY_AUTHENTICATED if p in paths]
    assert not exposed, f"authenticated surfaces exposed anonymously: {exposed}"


def test_no_bypass_prefix_swallows_protected_routes():
    # "/x" also matches "/x/..." so a public prefix must not be a parent of a protected route.
    paths = _bypass_paths()
    for public in paths:
        if public == "/":
            continue
        for protected in MUST_STAY_AUTHENTICATED:
            assert not protected.startswith(
                public + "/"
            ), f"{public} would expose {protected}"
            assert protected != public
