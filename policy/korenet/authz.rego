package korenet.authz

# KoreNet Policy-as-Code — authorization policy (Enhancement #21, Rank 1).
#
# Doctrine:
#   - Deny by default (fail-closed). Unmatched request => allow == false.
#   - Money-movement actions are NEVER auto-allowed by policy; they carry the
#     `require_dual_approval` obligation and must be routed to the runbook gate
#     (CONFIRM RUNBOOK EXECUTION + PNR preflight). See docs/architecture/enhancements/02.
#
# Expected input shape:
#   {
#     "actor":  { "tier": "quantum-sovereign", "role": "operator", "sub": "..." },
#     "action": { "name": "getSettlementTotals", "money_movement": false },
#     "resource": { "urn": "...", "classification": "internal" }   # optional
#   }
#
# Data document (policy/data.json):
#   { "allowed_actions": { "<role>": ["<actionName>", ...] } }

import future.keywords.contains
import future.keywords.if
import future.keywords.in

# --- Core decision ------------------------------------------------------------

default allow := false

# An action is allowed when the actor operates at the required sovereign tier
# AND the action name is explicitly granted to the actor's role.
allow if {
	valid_tier
	action_granted
}

valid_tier if {
	input.actor.tier == "quantum-sovereign"
}

action_granted if {
	some granted in data.allowed_actions[input.actor.role]
	granted == input.action.name
}

# --- Obligations (constraints the PEP must satisfy before proceeding) ---------

# Money movement always requires dual approval; policy never authorizes it alone.
obligations contains "require_dual_approval" if {
	input.action.money_movement == true
}

# Sensitive resource classifications require the action to be evidenced.
obligations contains "require_evidence" if {
	input.resource.classification in {"confidential", "regulated"}
}

# --- Reasons (human-readable explanation, feeds Explainability #44) -----------

reason := "deny: actor tier is not quantum-sovereign" if {
	not valid_tier
}

reason := sprintf("deny: action %q not granted to role %q", [input.action.name, input.actor.role]) if {
	valid_tier
	not action_granted
}

reason := "allow" if {
	allow
}

# --- Consolidated decision object returned to the PEP -------------------------

decision := {
	"allow": allow,
	"obligations": obligations,
	"reason": reason,
}
