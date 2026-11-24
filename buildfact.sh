#!/bin/bash
for p in KoreNet.Ledger.Core KoreCardOrchestrator.Module KoreNet.AccountsOrchestrator.Module KoreNet.SAPaymentVisibility.Module KoreNet.Sovereign.Core KoreReconcile.Data KoreVault.CreditReconciliation MLG.AnomalyHunt.Module PaymentFinality.Module Sentinel.Core Sentinel.Escalation.Module Sentinel.Inbound.Module Sentinel.Module "Sentinel/KoreNet.Sentinel.Worker"; do
  cs=$(ls "$p"/*.csproj 2>/dev/null | head -1)
  [ -z "$cs" ] && { echo "NOSPROJ $p"; continue; }
  errs=$(dotnet build "$cs" -v q --nologo 2>&1 | grep -c "error CS")
  echo "$errs $p"
done
