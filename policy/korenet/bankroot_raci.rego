package korenet.bankroot

# KoreNet Bank Root Orchestrator — RACI enforcement policy.
#
# Source of truth: config/governance/korenet-bank-root-raci.json
# Data document:   data.bank_root_raci (policy/data.json)
#
# Doctrine (mirrors governance/bank-root/bank_root_raci.py):
#   - Deny by default (fail-closed). Unknown roles/actions are denied.
#   - Production route activation requires RELEASE_AUTHORITY involvement and
#     a fully satisfied root activation gate. Policy alone never activates.
#   - prohibitedAutomaticActions are never allowed under any role.
#   - Separation-of-duties: the technical lead cannot self-activate, compliance
#     cannot mint settlement evidence, treasury cannot override compliance,
#     banking cannot approve reconciliation, reconciliation cannot activate.
#
# Expected input shape:
#   {
#     "actor":              { "role": "RELEASE_AUTHORITY" },
#     "action":             { "name": "ACTIVATE_PRODUCTION_ROUTE" },
#     "co_approver_roles":  ["RELEASE_AUTHORITY"],        # optional
#     "compliance_status":  "CLEAR",                      # optional
#     "gate_statuses":      { "bankIdentity": "VERIFIED", ... }  # optional
#   }

import future.keywords.contains
import future.keywords.if
import future.keywords.in

# --- Root activation gate -----------------------------------------------------

# A gate check fails when the supplied status is absent or not the required value.
gate_failures contains check if {
	some check, expected in data.bank_root_raci.activation_gate
	not input.gate_statuses[check] == expected
}

default gate_enabled := false

gate_enabled if {
	count(gate_failures) == 0
}

gate_result := data.bank_root_raci.gate_result_enabled if {
	gate_enabled
}

gate_result := data.bank_root_raci.gate_result_denied if {
	not gate_enabled
}

# --- Actor / action primitives -------------------------------------------------

actor_role := input.actor.role

action_name := input.action.name

role_known if {
	actor_role in data.bank_root_raci.roles
}

co_approvers contains role if {
	some role in input.co_approver_roles
}

release_authority_involved if {
	actor_role == data.bank_root_raci.release_authority_role
}

release_authority_involved if {
	data.bank_root_raci.release_authority_role in co_approvers
}

prohibited if {
	action_name in data.bank_root_raci.prohibited_actions
}

# --- Action handlers -----------------------------------------------------------

# Production route activation: gated, never automatic.
allow if {
	action_name == "ACTIVATE_PRODUCTION_ROUTE"
	role_known
	not prohibited
	gate_enabled
	release_authority_involved
	not sod_violation
}

sod_violation if {
	actor_role == data.bank_root_raci.technical_lead_role
	not data.bank_root_raci.release_authority_role in co_approvers
}

sod_violation if {
	actor_role == data.bank_root_raci.reconciliation_role
}

# Settlement evidence: compliance approval is not proof of settlement.
allow if {
	action_name == "CREATE_SETTLEMENT_EVIDENCE"
	role_known
	not prohibited
	actor_role != data.bank_root_raci.compliance_role
}

# Reconciliation approval: rail validation cannot self-approve recon.
allow if {
	action_name == "APPROVE_RECONCILIATION"
	role_known
	not prohibited
	actor_role != data.bank_root_raci.banking_role
}

# Route override: treasury cannot bypass KYC/AML/sanctions.
allow if {
	action_name == "AUTHORIZE_ROUTE_OVERRIDE"
	role_known
	not prohibited
	not treasury_compliance_violation
}

treasury_compliance_violation if {
	actor_role == data.bank_root_raci.treasury_role
	not input.compliance_status in data.bank_root_raci.compliant_statuses
}

# --- Decision object ------------------------------------------------------------

default allow := false

decision := {
	"allow": allow,
	"gate": {
		"enabled": gate_enabled,
		"result": gate_result,
		"failures": gate_failures,
	},
	"rule": deny_rule,
	"reason": reason,
}

deny_rule := "PROHIBITED_AUTOMATIC_ACTION" if {
	prohibited
}

deny_rule := "UNKNOWN_ROLE" if {
	not prohibited
	not role_known
}

deny_rule := "UNKNOWN_ACTION" if {
	not prohibited
	role_known
	not recognised_action
}

deny_rule := "ROOT_ACTIVATION_GATE_NOT_SATISFIED" if {
	not prohibited
	role_known
	action_name == "ACTIVATE_PRODUCTION_ROUTE"
	not gate_enabled
}

deny_rule := "TECHNICAL_LEAD_CANNOT_SELF_ACTIVATE" if {
	not prohibited
	role_known
	action_name == "ACTIVATE_PRODUCTION_ROUTE"
	gate_enabled
	actor_role == data.bank_root_raci.technical_lead_role
	not release_authority_involved
}

deny_rule := "RECONCILIATION_CANNOT_ACTIVATE_ROUTE" if {
	not prohibited
	role_known
	action_name == "ACTIVATE_PRODUCTION_ROUTE"
	gate_enabled
	release_authority_involved
	actor_role == data.bank_root_raci.reconciliation_role
}

deny_rule := "RELEASE_AUTHORITY_REQUIRED" if {
	not prohibited
	role_known
	action_name == "ACTIVATE_PRODUCTION_ROUTE"
	gate_enabled
	not release_authority_involved
	actor_role != data.bank_root_raci.technical_lead_role
}

deny_rule := "COMPLIANCE_CANNOT_CREATE_SETTLEMENT_EVIDENCE" if {
	not prohibited
	role_known
	action_name == "CREATE_SETTLEMENT_EVIDENCE"
	actor_role == data.bank_root_raci.compliance_role
}

deny_rule := "BANKING_CANNOT_APPROVE_RECONCILIATION" if {
	not prohibited
	role_known
	action_name == "APPROVE_RECONCILIATION"
	actor_role == data.bank_root_raci.banking_role
}

deny_rule := "TREASURY_CANNOT_OVERRIDE_COMPLIANCE" if {
	not prohibited
	role_known
	action_name == "AUTHORIZE_ROUTE_OVERRIDE"
	treasury_compliance_violation
}

deny_rule := "ALLOWED" if {
	allow
}

recognised_action if {
	action_name in {
		"ACTIVATE_PRODUCTION_ROUTE",
		"CREATE_SETTLEMENT_EVIDENCE",
		"APPROVE_RECONCILIATION",
		"AUTHORIZE_ROUTE_OVERRIDE",
	}
}

reason := sprintf("allow: %s by %s", [action_name, actor_role]) if {
	allow
}

reason := sprintf("deny: %s", [deny_rule]) if {
	not allow
	deny_rule != ""
}
