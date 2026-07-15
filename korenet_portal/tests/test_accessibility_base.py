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


# --- Increment #4: reusable component library + real data-freshness badge ---

import re


def _render_component(macro_call: str) -> str:
    """Render a _components.html macro through the live app Jinja env."""
    from app.main import templates

    tmpl = templates.env.from_string(
        "{% from '_components.html' import "
        "empty_state, error_state, status_pill, skeleton, freshness_badge %}"
        + macro_call
    )
    return tmpl.render()


def test_footer_freshness_badge_uses_real_iso_timestamp(app_client):
    """The footer freshness badge must render a real ISO-8601 UTC timestamp
    from the server (not a placeholder) inside a <time datetime> element."""
    r = app_client.get("/")
    assert r.status_code == 200
    html = r.text
    assert 'class="freshness' in html
    assert 'role="status"' in html
    assert re.search(
        r'<time datetime="\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z">', html
    ), "freshness badge must contain a real ISO-8601 UTC datetime"


def test_freshness_badge_component_tones():
    html = _render_component(
        "{{ freshness_badge('2026-07-14T09:13:00Z', 'July 14 09:13 UTC', "
        "label='Updated', tone='stale') }}"
    )
    assert "freshness--stale" in html
    assert 'datetime="2026-07-14T09:13:00Z"' in html
    assert "Updated" in html


def test_empty_state_component_full():
    html = _render_component(
        "{{ empty_state('No deals yet', 'Deals will appear here once created.', "
        "'Create deal', '/deals/new') }}"
    )
    assert "state-block--empty" in html
    assert 'role="status"' in html
    assert "No deals yet" in html
    assert 'href="/deals/new"' in html
    assert "Create deal" in html


def test_empty_state_component_without_action():
    html = _render_component("{{ empty_state('Nothing here', 'Come back later.') }}")
    assert "state-block--empty" in html
    # No action provided => no button rendered.
    assert 'class="button' not in html


def test_error_state_component_full():
    html = _render_component(
        "{{ error_state('Failed to load deals', 'The service is unavailable.', '/deals') }}"
    )
    assert "state-block--error" in html
    assert 'role="alert"' in html
    assert "Failed to load deals" in html
    assert "Try again" in html
    assert 'href="/deals"' in html


def test_status_pill_component():
    for state in ("ok", "warn", "danger", "info", "neutral"):
        html = _render_component(f"{{{{ status_pill('{state}', 'Label-{state}') }}}}")
        assert f"pill pill--{state}" in html
        assert f"Label-{state}" in html


def test_skeleton_component_row_count():
    html = _render_component("{{ skeleton(4) }}")
    assert 'aria-busy="true"' in html
    assert 'aria-hidden="true"' in html
    assert html.count("skeleton__line") == 4


# --- Increment #5: components wired into a real page (packs catalogue) ---


def test_packs_page_renders_gracefully(app_client):
    """The welcome-packs catalogue must render 200 whether packs exist or
    not — never a 500 from an undefined collection. It shows either real
    pack cards or the graceful empty_state, plus a catalogue freshness badge."""
    r = app_client.get("/packs")
    assert r.status_code == 200
    html = r.text
    assert ("Download ZIP" in html) or (
        "state-block--empty" in html
    ), "packs page must show either pack cards or the empty state"
    assert (
        'class="freshness' in html
    ), "packs page must show a catalogue freshness badge"


def test_packs_empty_state_has_onboarding_cta(app_client):
    """When no packs are present, the empty state must guide the user to a
    real next action (contact onboarding), not a dead end."""
    r = app_client.get("/packs")
    assert r.status_code == 200
    if "state-block--empty" in r.text:
        assert "mailto:onboarding@korenet.cloud" in r.text
        assert "No welcome packs available yet" in r.text


# --- Increment #6: dashboard snapshot freshness badge (authenticated page) ---


def _render_template(name: str, **context) -> str:
    """Render a full template (extending base.html) through the live Jinja
    env with an explicit context — exercises the authenticated dashboard
    without needing an OAuth tenant session."""
    from types import SimpleNamespace

    from app.main import templates

    context.setdefault(
        "request", SimpleNamespace(url=SimpleNamespace(path="/dashboard"), session={})
    )
    context.setdefault("now", "July 14, 2026 · 09:13 UTC")
    context.setdefault("generated_at_iso", "2026-07-14T09:13:00Z")
    context.setdefault("version", "Rev 7.7.12")
    context.setdefault("registration", "Kore Collective (Pty) Ltd")
    context.setdefault("tenants", {})
    return templates.env.get_template(name).render(**context)


def _mock_tenant():
    from types import SimpleNamespace

    return SimpleNamespace(
        display="South African Reserve Bank",
        tenant_type="CENTRAL_BANK",
        subdomain="sarb.korenet.cloud",
        swift="SARBZAJJ",
        signatories_required=4,
        cert_valid_until="2027-01-01",
        cert_sha256="a" * 64,
        expires="2027-01-01",
        scopes=["ncd:issue", "vault:admin", "ledger:read"],
        permissions=["read", "write", "sign"],
        sentinel_tier="0",
        roles=["regulator", "issuer"],
        tenant_id="sarb",
        rails_url="https://sarb.korenet.cloud",
        jurisdiction="South Africa",
        regulatory_tier="TIER_0",
        weekly_limit="Unlimited",
    )


def test_dashboard_renders_snapshot_freshness_badge():
    """The authenticated dashboard must render a real snapshot freshness
    badge with a machine-readable ISO timestamp, plus the tenant content."""
    t = _mock_tenant()
    html = _render_template("dashboard.html", t=t, tenant=t)
    assert "South African Reserve Bank" in html
    assert 'class="freshness' in html
    assert 'datetime="2026-07-14T09:13:00Z"' in html
    assert "Snapshot as of" in html
    # base-layout accessibility scaffolding must be present on the dashboard too.
    assert 'class="skip-link"' in html
    assert '<main id="main-content" tabindex="-1">' in html
