# Trading Bot Incident Playbook

## Trading-Bot Anomaly Response

### Overview

Response to anomalous trading-bot behavior. All catalogued trading-bot contracts carry
`LiveTradingAllowed=false` — an incident here is about a bot that was never authorized
to trade, or one in shadow mode producing dangerous outputs.

### Activation Criteria

- A trading-bot contract producing execution signals it was never authorized to emit
- Shadow-mode bot output diverging catastrophically from risk bounds
- Discovery of a live-trading path that bypassed `LiveTradingAllowed=false`

### Procedure

1. Verify posture first: is this bot actually capable of execution? (`LiveTradingAllowed`)
2. If a live path exists that shouldn't: kill-switch tier, not operator response
3. Quarantine the bot's output channel — its signals stop flowing, not just get ignored
4. Forensic: what did the bot signal vs what was executed; any execution is a
   `fraud-investigation`/`smart-contract-incident` case
5. Model/input review: the training, prompts, and parameters that produced the anomaly
6. Re-enable only under `agent-quarantine`-style control with tighter bounds
7. `audit-write` the full record; feed to AI governance review

### Hard Rules

- `LiveTradingAllowed=false` is absolute — a bot that can trade is a policy violation,
  not a bug
- Shadow-mode divergence is still an incident: bad signals to humans shape real decisions
- No bot resumes output without AI-governance sign-off after an incident
