import os
import secrets
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

snapshot = Path(sys.argv[1]).resolve()
runtime = Path(tempfile.mkdtemp(prefix="ncd-offline-"))
kept = {key: value for key, value in os.environ.items()
        if key.upper() in {"PATH", "SYSTEMROOT", "WINDIR", "COMSPEC", "PATHEXT"}}
os.environ.clear()
os.environ.update(kept)
os.environ.update({
    "TEMP": str(runtime), "TMP": str(runtime), "TMPDIR": str(runtime),
    "HOME": str(runtime), "USERPROFILE": str(runtime), "LOCALAPPDATA": str(runtime),
    "APPDATA": str(runtime), "DATA_DIR": str(runtime / "data"),
    "AUTH_SESSION_SECRET": secrets.token_hex(32), "KORENET_NCD_PG_REGISTRY": "0",
    "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1", "PYTHONDONTWRITEBYTECODE": "1",
})
sys.dont_write_bytecode = True
os.chdir(snapshot)
sys.path.insert(0, str(snapshot))
node_path = shutil.which("node")
if not node_path:
    raise RuntimeError("Node is required for complete candidate verification")
node_command = subprocess.list2cmdline([node_path])


def isolate(event, args):
    if event in {"socket.connect", "socket.connect_ex", "socket.getaddrinfo", "socket.sendto"}:
        raise PermissionError("Outbound network disabled for isolated NCD tests")
    if event == "subprocess.Popen":
        executable, command = args[:2]
        if executable is None and isinstance(command, str):
            allowed = any(command.startswith(node_command + " " + option + " ")
                          for option in ("-e", "--check"))
        else:
            allowed = (executable is not None
                       and Path(os.fsdecode(executable)).resolve() == Path(node_path).resolve()
                       and isinstance(command, (list, tuple)) and len(command) >= 3
                       and command[1] in ("-e", "--check"))
        if not allowed:
            raise PermissionError("Only offline Node regression checks are permitted")
    if event == "os.system":
        raise PermissionError("Shell execution disabled for isolated NCD tests")


sys.addaudithook(isolate)
import pytest

result = pytest.main([
    "tests/test_ncd_single_instrument_isolation.py", "tests/test_ncd_rollback_api.py",
    "tests/test_ncd_portal_html.py", *sys.argv[2:], "--noconftest", "-o", "addopts=", "-q", "--tb=short",
    "--basetemp=" + str(runtime / "pytest"), "--junitxml=" + str(runtime / "results.xml"),
])
print(f"ISOLATED_TEST_EVIDENCE={runtime}")
raise SystemExit(result)