"""Accessibility regression tests for the shared base layout (base.html).

Increment #1 of the digital-experience enhancement programme: verify the
portal-wide WCAG 2.1 AA quick wins render on every page that extends
base.html. Uses a public page (the Vector Zulu overview) so no auth is
needed. These are pure markup/CSS assertions — no financial logic touched.
"""

from __future__ import annotations


def test_skip_link_present_and_targets_main(app_client):
    """WCAG 2.4.1 Bypass Blocks: a skip link must be the first focusable
    element and point at the main landmark."""
    r = app_client.get("/")
    assert r.status_code == 200
    html = r.text
    assert 'class="skip-link"' in html
    assert 'href="#main-content"' in html
    # Skip link must appear before the main content it targets.
    assert html.index('class="skip-link"') < html.index('id="main-content"')


def test_main_landmark_is_focusable(app_client):
    """The skip-link target must be a focusable landmark (tabindex=-1)."""
    r = app_client.get("/")
    assert r.status_code == 200
    assert '<main id="main-content" tabindex="-1">' in r.text


def test_visible_focus_indicator_defined(app_client):
    """WCAG 2.4.7 Focus Visible: a :focus-visible outline must be defined
    (the portal previously had no visible keyboard focus indicator)."""
    r = app_client.get("/")
    assert r.status_code == 200
    assert ":focus-visible" in r.text
    assert "outline:" in r.text


def test_reduced_motion_respected(app_client):
    """Respect prefers-reduced-motion for vestibular-sensitive users."""
    r = app_client.get("/")
    assert r.status_code == 200
    assert "prefers-reduced-motion" in r.text
