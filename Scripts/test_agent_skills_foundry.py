"""Agent/Skills Foundry catalog tests (OmegaPrime Wave 008)."""

from __future__ import annotations

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "Scripts"))

import agent_skills_foundry as foundry  # noqa: E402


def _write_agent(d: pathlib.Path, name: str, tools: str = "[]",
                 governance: bool = True) -> None:
    gov = "<!-- korenet:governance:v777 -->" if governance else ""
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{name}.agent.md").write_text(
        "---\n"
        f"name: {name}\n"
        "description: test agent\n"
        "model: auto\n"
        "version: v1\n"
        f"tools: {tools}\n"
        "---\n\n" + gov + "\nbody\n",
        encoding="utf-8",
    )


def _write_skill(d: pathlib.Path, name: str, fm_name: str | None = None,
                 description: str = "does things") -> None:
    skill_dir = d / name
    skill_dir.mkdir(parents=True, exist_ok=True)
    (skill_dir / "SKILL.md").write_text(
        "---\n"
        f"name: {fm_name or name}\n"
        f"description: {description}\n"
        "---\n\n# Body\n",
        encoding="utf-8",
    )


def test_catalog_counts_and_summary(tmp_path):
    agents = tmp_path / "agents"
    skills = tmp_path / "skills"
    _write_agent(agents, "bunny", tools="['web', 'read']")
    _write_skill(skills, "pr-governance")
    cat = foundry.build_catalog(agents, skills)
    assert cat["summary"]["agents"] == 1
    assert cat["summary"]["skills"] == 1
    assert cat["summary"]["skillViolations"] == 0
    a = cat["agents"]["entries"][0]
    assert a["toolGrants"] == 2
    assert a["governanceEmbedded"] is True


def test_skill_name_mismatch_is_violation(tmp_path):
    agents = tmp_path / "agents"
    skills = tmp_path / "skills"
    agents.mkdir()
    _write_skill(skills, "real-dir", fm_name="other-name")
    cat = foundry.build_catalog(agents, skills)
    assert cat["summary"]["skillViolations"] == 1
    assert "!= directory" in cat["skills"]["violations"][0]


def test_skill_missing_frontmatter_violation(tmp_path):
    agents = tmp_path / "agents"
    skills = tmp_path / "skills"
    agents.mkdir()
    d = skills / "bare"
    d.mkdir(parents=True)
    (d / "SKILL.md").write_text("# No frontmatter\n", encoding="utf-8")
    cat = foundry.build_catalog(agents, skills)
    assert cat["summary"]["skillViolations"] == 1
    assert "frontmatter" in cat["skills"]["violations"][0]


def test_skill_empty_description_violation(tmp_path):
    agents = tmp_path / "agents"
    skills = tmp_path / "skills"
    agents.mkdir()
    _write_skill(skills, "nodesc", description="   ")
    cat = foundry.build_catalog(agents, skills)
    assert cat["summary"]["skillViolations"] == 1
    assert "description" in cat["skills"]["violations"][0]


def test_agent_governance_gap_reported_not_failed(tmp_path):
    agents = tmp_path / "agents"
    skills = tmp_path / "skills"
    skills.mkdir()
    _write_agent(agents, "rogue", governance=False)
    cat = foundry.build_catalog(agents, skills)
    # governance gaps are reported in the catalog; deep validation stays
    # with validate_agent_manifests.py / the manifest-guard CI
    assert cat["agents"]["missingGovernance"] == ["rogue"]
    assert cat["summary"]["skillViolations"] == 0


def test_critical_servers_listed(tmp_path):
    agents = tmp_path / "agents"
    skills = tmp_path / "skills"
    skills.mkdir()
    _write_agent(agents, "ops", tools="['pnr-mcp/*', 'koreops-mcp/*', 'web']")
    cat = foundry.build_catalog(agents, skills)
    a = cat["agents"]["entries"][0]
    assert a["criticalServers"] == ["koreops-mcp/*", "pnr-mcp/*"]
