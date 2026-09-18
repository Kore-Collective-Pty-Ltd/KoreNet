# KoreNet Security Automation

## Automated Dependency Upgrades
- Run `Scripts/upgrade_python_deps.ps1` to upgrade Python dependencies.
- Run `Scripts/upgrade_js_deps.ps1` to upgrade JavaScript dependencies.

## Secret Scanning
- Run `Scripts/scan_secrets.ps1` to scan for secrets using TruffleHog.

## Recommendations
- Schedule these scripts to run regularly (e.g., via CI/CD or Windows Task Scheduler).
- Review `secret_leak_report.txt` after each scan.
- Keep `requirements.txt` up to date with secure, pinned versions.
- Use `pip-audit` and `npm audit` for additional vulnerability checks.
