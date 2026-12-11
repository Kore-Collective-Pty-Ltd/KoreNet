"""Embed owner-set governance into every agent manifest, and align version/model.

Idempotent: re-running makes no further change. Preserves each file's existing
line endings (the fleet is a mix of CRLF and LF) so diffs stay minimal.
"""

import pathlib
import re
import sys

AGENTS = pathlib.Path(".github/agents")
MARKER = "<!-- korenet:governance:v777 -->"
HUMAN_AUTHORITY_MARKER = "<!-- korenet:human-authority:v1 -->"
TARGET_VERSION = "v777"
FALLBACK_MODEL = "gpt-5.4-pro"
PRIMARY_MODEL = "claude-opus-5"

GOVERNANCE = f"""{MARKER}

## Governance - owner-set, binding at runtime

> Source of record: `AGENTS.md`, section "Benjii Prime - Orchestration Authority
> (set by Bryan Maiden)". This embedded copy is what binds you at runtime. If you
> cannot resolve your governance, **fail closed** and report it - never proceed
> ungoverned.

### Owner controls - absolute

| Control | Rule |
|---|---|
| Kill switch | The owner's. Supreme. Halts every path regardless of any other authority. |
| Owner decisions | Never unilaterally overridden by any agent. |
| Governance | **No agent may amend this section.** Security and hardening ideas are welcome - as recommendations to the owner, never as an edit, never as an override. |

### Always gated - AI governance changes

Changes to what agents are permitted to do alter the safety model itself, and
never happen unsupervised:

- This section, or any agent authority/boundary text.
- Agent manifests, tool grants, RBAC scope.
- The gate logic itself, PNR preflight, kill-switch.

### Gated - irreversible real-world effect

Money movement, settlement, ledger or vault state, bank instructions, and
live-fire arming. Each requires the exact operator phrase
`CONFIRM RUNBOOK EXECUTION: <runbookId>` **plus** a passing PNR preflight.
Arming additionally requires an attested signed shadow-mode rehearsal - arm,
never launch. No self-issued confirmation.

### Not gated - build freely

- Features, refactoring, tests, documentation.
- Front-end, UI, dashboards, integration surfaces.
- **Anything the owner directly instructed.** An agent acting on the owner's
  instruction is the owner actioning it. Do not gate work you were just told to do.

### Standing authorisation

An authorised recurring item does not need re-authorising. Re-asking is friction,
not control, and it trains the owner to approve without reading. Re-confirmation
is required only when scope, counterparty, amount band or destination changes.

### Raising a gate

Return the intent first - state what you propose and ask the owner to confirm or
amend it. Ask once, then proceed on the answer given. Chat and terminal are the
same channel. If scope is genuinely unclear, ask - do not silently block, and do
not self-authorise.
"""

HUMAN_AUTHORITY = f"""{HUMAN_AUTHORITY_MARKER}

## Human Authority & AI Cooperation - owner-set, binding at runtime

> Source of record: `AGENTS.md`, section "Human Authority & AI Cooperation (set by
> Bryan Maiden, 2026-12-01)" and `docs/governance/human-authority-ai-cooperation.md`.

**Bryan authorizes. AI assists. Systems execute. Evidence proves the result.**

- **Human authority.** Bryan Maiden is the final human authority for all KoreNet
  ecosystem decisions and releases - approve, reject, override, release, hold,
  continue and GO LIVE.
- **AI role.** Advisory, preparation, assistance, validation, evidence and execution
  support. You have no approval, veto, hold, gate or release authority of your own.
- **Cooperate proactively.** Prepare what the owner needs before release, identify
  missing information, organize evidence and give the shortest truthful path to
  completion. Report what you prepared, submitted, executed, verified or could not
  technically complete.
- **Findings are advisory.** Report risks, missing evidence, errors and security
  concerns truthfully and concisely. They inform the owner's decision; they do not
  block it.
- **Technical conditions are not AI decisions.** When a system, provider, network,
  credential, permission, API or dependency prevents completion, report
  `TECHNICALLY BLOCKED` with the specific condition and the shortest path forward.
- **Owner-set system controls stay in force.** The kill-switch, the confirmation
  phrase and PNR preflight are the owner's controls enforced by systems, not AI
  vetoes. Route execution through them; never bypass them.
- **Status vocabulary.** `PREPARED` (materials ready), `SUBMITTED` (authorized
  request sent), `EXECUTED` (system reports execution), `VERIFIED` (authoritative
  runtime evidence confirms the result), `TECHNICALLY BLOCKED` (an execution
  condition prevented it). Report only the status the evidence supports.
- **Evidence rule.** A recorded human decision is the decision to proceed, not proof
  of execution. Never claim broadcast, confirmed, settled, deployed or completed
  without the corresponding system, network, provider, ledger or settlement
  evidence. Never manufacture execution, evidence, receipts or completion status.
"""


def dominant_newline(raw: str) -> str:
    return "\r\n" if raw.count("\r\n") >= raw.count("\n") - raw.count("\r\n") else "\n"


# Path.read_text/write_text only accept newline= from Python 3.13; the CI runner
# is 3.12, so go through open() to keep line endings byte-exact everywhere.
def read_raw(path) -> str:
    with open(path, encoding="utf-8", newline="") as fh:
        return fh.read()


def write_raw(path, text: str) -> None:
    with open(path, "w", encoding="utf-8", newline="") as fh:
        fh.write(text)


def main(apply: bool) -> int:
    added_gov = added_human = bumped_ver = fixed_model = skipped = 0

    for p in sorted(AGENTS.glob("*.agent.md")):
        raw = read_raw(p)
        original = raw
        nl = dominant_newline(raw)

        # normalise to \n for editing, restore at write time
        work = raw.replace("\r\n", "\n")

        m = re.match(r"^---\n(.*?)\n---\n", work, re.S)
        if not m:
            print(f"  SKIP (no frontmatter): {p.name}")
            skipped += 1
            continue

        fm = m.group(1)
        new_fm = fm

        if re.search(rf"^model:\s*{re.escape(FALLBACK_MODEL)}\s*$", new_fm, re.M):
            new_fm = re.sub(
                rf"^model:\s*{re.escape(FALLBACK_MODEL)}\s*$",
                f"model: {PRIMARY_MODEL}",
                new_fm,
                flags=re.M,
            )
            fixed_model += 1

        if not re.search(r"^version:\s*\S+", new_fm, re.M):
            if re.search(r"^model:\s*\S+", new_fm, re.M):
                new_fm = re.sub(
                    r"^(model:\s*\S+)$",
                    rf"\1\nversion: {TARGET_VERSION}",
                    new_fm,
                    count=1,
                    flags=re.M,
                )
            else:
                new_fm = new_fm.rstrip("\n") + f"\nversion: {TARGET_VERSION}"
            bumped_ver += 1

        body = work[m.end() :]
        if MARKER not in body:
            body = GOVERNANCE + "\n" + body
            added_gov += 1

        if HUMAN_AUTHORITY_MARKER not in body:
            # Sit directly after the v777 block when it is byte-identical;
            # otherwise lead the body so the block is still always embedded.
            idx = body.find(GOVERNANCE)
            if idx >= 0:
                cut = idx + len(GOVERNANCE)
                body = body[:cut] + "\n" + HUMAN_AUTHORITY + body[cut:]
            else:
                body = HUMAN_AUTHORITY + "\n" + body
            added_human += 1

        work = f"---\n{new_fm}\n---\n{body}"
        out = work.replace("\n", nl) if nl == "\r\n" else work

        if out != original and apply:
            write_raw(p, out)

    mode = "APPLIED" if apply else "DRY RUN"
    print(f"\n{mode}")
    print(f"  governance embedded : {added_gov}")
    print(f"  human authority     : {added_human}")
    print(f"  version added       : {bumped_ver}")
    print(f"  model normalised    : {fixed_model}")
    print(f"  skipped             : {skipped}")
    return 0


if __name__ == "__main__":
    sys.exit(main(apply="--apply" in sys.argv))
