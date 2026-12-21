# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""Re-apply the RB-BANK-VAULT-CREATE-001 registration onto origin/main's files.

The shared working tree is behind origin/main, so committing the local copies
would drag unrelated drift along. This patches pristine origin/main blobs and
refuses if any anchor is not found exactly once.
"""

import subprocess
import sys
from pathlib import Path

STAGE = Path(sys.argv[1])

DOCKERFILE_ANCHOR = (
    "COPY config/runbooks/RB-TYGENPAY-TENANT-ONBOARD-001.yaml "
    "./config/runbooks/RB-TYGENPAY-TENANT-ONBOARD-001.yaml\n"
)
DOCKERFILE_ADD = DOCKERFILE_ANCHOR + (
    "COPY Scripts/rb_bank_vault_create_001.py ./Scripts/rb_bank_vault_create_001.py\n"
    "COPY config/runbooks/RB-BANK-VAULT-CREATE-001.yaml "
    "./config/runbooks/RB-BANK-VAULT-CREATE-001.yaml\n"
    "# Whole directory in one layer: RB-BANK-VAULT-CREATE-001 refuses to create a vault\n"
    "# that no declaration here names, so the declarations must ship with the executor.\n"
    "COPY config/vaults/ ./config/vaults/\n"
)

ID_ANCHOR = "const VAULT_CANONICAL_IMPORT_RUNBOOK_ID = 'RB-VAULT-CANONICAL-IMPORT-001';\n"
ID_ADD = ID_ANCHOR + "const BANK_VAULT_CREATE_RUNBOOK_ID = 'RB-BANK-VAULT-CREATE-001';\n"

DISPATCH_ANCHOR = "function dispatchFnbEnloproxLocalBookTransferRunbook("
DISPATCH_ADD = """function dispatchBankVaultCreateRunbook(
  correlationId: string,
  confirmationPhrase: string,
  runbookId: string,
  parameters: Record<string, unknown>
): { status: string; exitCode: number | null; stdoutTail: string; stderrTail: string } {
  const scriptPath = path.join(REPO_ROOT, 'Scripts', 'rb_bank_vault_create_001.py');
  const proc = spawnSync('python', [scriptPath], {
    cwd: REPO_ROOT,
    encoding: 'utf8',
    timeout: 600_000,
    env: {
      ...process.env,
      KORENET_REPO_ROOT: REPO_ROOT,
      KORENET_RUNBOOK_ID: runbookId,
      KORENET_CORRELATION_ID: correlationId,
      KORENET_CONFIRMATION_PHRASE: confirmationPhrase,
      KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters),
    },
  });
  return {
    status: proc.status === 0 ? 'COMPLETED' : 'FAILED',
    exitCode: proc.status,
    stdoutTail: (proc.stdout ?? '').slice(-12000),
    stderrTail: (proc.stderr ?? '').slice(-3000),
  };
}

function dispatchFnbEnloproxLocalBookTransferRunbook("""

REGISTRY_ANCHOR = """              scriptPath: 'Scripts/rb_vault_canonical_import_001.py',
              requiredParams: ['executionIntentObject'],
              optionalParams: ['execute'],
              movesMoney: false,
              risk: 'CRITICAL',
            },
"""
REGISTRY_ADD = REGISTRY_ANCHOR + """            {
              runbookId: BANK_VAULT_CREATE_RUNBOOK_ID,
              title: 'Create Declared Bank Vault (Locked, Zero Balance)',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_bank_vault_create_001.py',
              requiredParams: ['executionIntentObject', 'bankDeclarationRef', 'vaultId'],
              optionalParams: ['currency', 'ownerId', 'execute'],
              movesMoney: false,
              risk: 'CRITICAL',
              note:
                'Creates one vault that a reviewed config/vaults/ declaration already names, ' +
                'locked at zero balance with all limits zero. Refuses funding or unlock ' +
                'parameters. Does not fund, unlock, or pair the vault.',
            },
"""

BRANCH_ANCHOR = """        throw new Error(
          `[RUNBOOK] ${VAULT_CANONICAL_IMPORT_RUNBOOK_ID} failed (exit ${dispatched.exitCode}).`
        );
      }
    } else if (runbookId === KORENET_GO_LIVE_PROD_RUNBOOK_ID) {"""
BRANCH_ADD = """        throw new Error(
          `[RUNBOOK] ${VAULT_CANONICAL_IMPORT_RUNBOOK_ID} failed (exit ${dispatched.exitCode}).`
        );
      }
    } else if (runbookId === BANK_VAULT_CREATE_RUNBOOK_ID) {
      const dispatched = dispatchBankVaultCreateRunbook(
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(BANK_VAULT_CREATE_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-vault-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${BANK_VAULT_CREATE_RUNBOOK_ID} failed (exit ${dispatched.exitCode}).`
        );
      }
    } else if (runbookId === KORENET_GO_LIVE_PROD_RUNBOOK_ID) {"""


def read_main_blob(rel: str) -> str:
    raw = subprocess.run(
        ["git", "cat-file", "blob", f"origin/main:{rel}"],
        capture_output=True, check=True,
    ).stdout
    return raw.decode("utf-8")


def patch(text: str, anchor: str, replacement: str, label: str) -> str:
    count = text.count(anchor)
    if count != 1:
        raise SystemExit(f"REFUSED: anchor '{label}' found {count} times, expected 1")
    return text.replace(anchor, replacement, 1)


def write(rel: str, text: str) -> None:
    out = STAGE / rel
    out.parent.mkdir(parents=True, exist_ok=True)
    # newline='' keeps the origin/main line endings exactly as they were.
    with open(out, "w", encoding="utf-8", newline="") as handle:
        handle.write(text)


def main() -> None:
    df = read_main_blob("Tools/runbook-executor/Dockerfile")
    df = patch(df, DOCKERFILE_ANCHOR, DOCKERFILE_ADD, "dockerfile-copy")
    write("Tools/runbook-executor/Dockerfile", df)

    idx = read_main_blob("Tools/runbook-executor/src/index.ts")
    idx = patch(idx, ID_ANCHOR, ID_ADD, "id-constant")
    idx = patch(idx, DISPATCH_ANCHOR, DISPATCH_ADD, "dispatcher")
    idx = patch(idx, REGISTRY_ANCHOR, REGISTRY_ADD, "registry-entry")
    idx = patch(idx, BRANCH_ANCHOR, BRANCH_ADD, "dispatch-branch")
    write("Tools/runbook-executor/src/index.ts", idx)

    crlf = df.count("\r\n"), idx.count("\r\n")
    print(f"patched OK  dockerfile_crlf={crlf[0]}  index_crlf={crlf[1]}")


if __name__ == "__main__":
    main()
