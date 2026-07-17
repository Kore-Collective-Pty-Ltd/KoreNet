#!/usr/bin/env pwsh
<#
.SYNOPSIS
  Export unified institution registry JSON for .NET and ops tooling.
#>
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$out = Join-Path $root 'infra/institution-registry/genesis-institutions.json'

python -c @"
import json
from pathlib import Path
from korenet_infrastructure.sovereign.institution_registry import load_all_institutions, registry_summary
out = Path(r'$out')
out.parent.mkdir(parents=True, exist_ok=True)
items = load_all_institutions()
out.write_text(json.dumps({'summary': registry_summary(), 'institutions': items}, indent=2), encoding='utf-8')
print(f'Exported {len(items)} institutions -> {out}')
"@

Write-Host "Institution registry synced to $out" -ForegroundColor Green
