Release Manager (dry-run default)

Overview
--------
This small utility helps gather recent transactions from JSON ledger files, runs basic validation and reconciliation, prepares payloads for KIP visibility resync, and can optionally force-post to a core endpoint when explicitly requested.

Safety
------
- By default the script runs in dry-run mode and only prints a report.
- To actually post you must pass --force and supply an endpoint and a token via environment variable.

Usage
-----
Run a dry-run for the last 7 days (default):

```powershell
py -3 -m scripts.release_manager --path . --days 7
```

Force-post to core (BE CAREFUL):

```powershell
$env:CORE_ENDPOINT = 'https://core.example/api/post'
$env:CORE_TOKEN = '<<token>>'
py -3 -m scripts.release_manager --path . --days 7 --force
```

Notes
-----
- The script looks for JSON files modified within the time window and loads objects/lists.
- Posting uses the 'requests' package; install via pip if you plan to use --force.
