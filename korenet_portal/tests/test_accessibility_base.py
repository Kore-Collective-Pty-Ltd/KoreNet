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


# --- Increment #2: navigation landmark semantics + external-link affordance ---

def test_primary_nav_landmark_labelled(app_client):
    """WCAG 1.3.1: the primary navigation landmark must be labelled so
    screen-reader users can distinguish it from other nav regions."""
    r = app_client.get("/")
    assert r.status_code == 200
    assert '<nav aria-label="Primary">' in r.text


def test_visually_hidden_utility_defined(app_client):
    """A screen-reader-only utility class must exist for offscreen text."""
    r = app_client.get("/")
    assert r.status_code == 200
    assert ".visually-hidden" in r.text


def test_external_new_tab_link_is_announced(app_client):
    """WCAG 3.2.5: links opening a new tab must warn the user. The Academy
    link carries a visible marker (aria-hidden) plus screen-reader text."""
    r = app_client.get("/")
    assert r.status_code == 200
    html = r.text
    assert 'target="_blank"' in html
    assert 'rel="noopener"' in html
    assert "(opens in a new tab)" in html


# --- Increment #3: current-page indication on navigation ---

def test_active_nav_link_has_aria_current(app_client):
    """WCAG 4.1.2 / current-location: the active primary nav link must
    carry aria-current="page" (added via the navlink macro), not just a
    visual .active class."""
    r = app_client.get("/")
    assert r.status_code == 200
    html = r.text
    assert 'aria-current="page"' in html
    # The Home link is active on "/" and must be the current page.
    assert 'href="/" class="active" aria-current="page"' in html


def test_inactive_nav_link_has_no_aria_current(app_client):
    """Non-current links must NOT claim aria-current (would confuse SR users)."""
    r = app_client.get("/signin")
    assert r.status_code == 200
    # On /signin, Home is not current — its link must not be aria-current.
    assert 'href="/" class="active" aria-current="page"' not in r.text
