package korenet.bankroot_test

# Unit tests for the Bank Root RACI policy.
# Run: opa test ./policy -v
# Uses the real bundled data document (policy/data.json) — no data overrides,
# so a bundle data-mount regression is caught here too.

import data.korenet.bankroot
import future.keywords.if

passing_gate := {
	"bankIdentity": "VERIFIED",
	"bankRegulatoryStatus": "VERIFIED",
	"compliance": "APPROVED",
	"sanctions": "CLEAR",
	"bankAccount": "VERIFIED",
	"networkRoute": "VERIFIED",
	"cryptographicTrust": "VERIFIED",
	"connectivityTest": "PASSED",
	"settlementTest": "PASSED",
	"reconciliation": "MATCHED",
	"securityReview": "PASSED",
	"qaCertification": "PASSED",
	"releaseApproval": "APPROVED",
}

# --- Gate evaluation ----------------------------------------------------------

test_gate_enabled_when_all_checks_pass if {
	d := bankroot.decision with input as {
		"actor": {"role": "RELEASE_AUTHORITY"},
		"action": {"name": "ACTIVATE_PRODUCTION_ROUTE"},
		"gate_statuses": passing_gate,
	}
	d.gate.enabled == true
	d.gate.result == "ROUTING_ENABLED"
}

test_gate_denies_on_missing_check if {
	d := bankroot.decision with input as {
		"actor": {"role": "RELEASE_AUTHORITY"},
		"action": {"name": "ACTIVATE_PRODUCTION_ROUTE"},
		"gate_statuses": {"bankIdentity": "VERIFIED"},
	}
	d.gate.enabled == false
	d.gate.result == "ROUTING_DENIED"
	count(d.gate.failures) == 13
}

test_gate_denies_on_wrong_status if {
	d := bankroot.decision with input as {
		"actor": {"role": "RELEASE_AUTHORITY"},
		"action": {"name": "ACTIVATE_PRODUCTION_ROUTE"},
		"gate_statuses": object.union(passing_gate, {"sanctions": "BLOCKED"}),
	}
	d.gate.enabled == false
	"sanctions" in d.gate.failures
}

# --- Production route activation ----------------------------------------------

test_release_authority_activation_allowed_with_gate if {
	d := bankroot.decision with input as {
		"actor": {"role": "RELEASE_AUTHORITY"},
		"action": {"name": "ACTIVATE_PRODUCTION_ROUTE"},
		"gate_statuses": passing_gate,
	}
	d.allow == true
	d.rule == "ALLOWED"
}

test_treasury_plus_release_authority_coapproval_allowed if {
	d := bankroot.decision with input as {
		"actor": {"role": "TREASURY_SETTLEMENT"},
		"action": {"name": "ACTIVATE_PRODUCTION_ROUTE"},
		"co_approver_roles": ["RELEASE_AUTHORITY"],
		"gate_statuses": passing_gate,
	}
	d.allow == true
}

test_technical_lead_cannot_self_activate if {
	d := bankroot.decision with input as {
		"actor": {"role": "BRYAN_TECHNICAL_LEAD"},
		"action": {"name": "ACTIVATE_PRODUCTION_ROUTE"},
		"gate_statuses": passing_gate,
	}
	d.allow == false
	d.rule == "TECHNICAL_LEAD_CANNOT_SELF_ACTIVATE"
}

test_release_authority_required_without_coapproval if {
	d := bankroot.decision with input as {
		"actor": {"role": "BANKING_INTEGRATION"},
		"action": {"name": "ACTIVATE_PRODUCTION_ROUTE"},
		"gate_statuses": passing_gate,
	}
	d.allow == false
	d.rule == "RELEASE_AUTHORITY_REQUIRED"
}

test_reconciliation_cannot_activate_route if {
	d := bankroot.decision with input as {
		"actor": {"role": "KORELEDGER_RECONCILIATION"},
		"action": {"name": "ACTIVATE_PRODUCTION_ROUTE"},
		"co_approver_roles": ["RELEASE_AUTHORITY"],
		"gate_statuses": passing_gate,
	}
	d.allow == false
	d.rule == "RECONCILIATION_CANNOT_ACTIVATE_ROUTE"
}

test_activation_denied_when_gate_unsatisfied if {
	d := bankroot.decision with input as {
		"actor": {"role": "RELEASE_AUTHORITY"},
		"action": {"name": "ACTIVATE_PRODUCTION_ROUTE"},
	}
	d.allow == false
	d.rule == "ROOT_ACTIVATION_GATE_NOT_SATISFIED"
}

# --- Other governed actions ----------------------------------------------------

test_compliance_cannot_create_settlement_evidence if {
	d := bankroot.decision with input as {
		"actor": {"role": "COMPLIANCE_AML"},
		"action": {"name": "CREATE_SETTLEMENT_EVIDENCE"},
	}
	d.allow == false
	d.rule == "COMPLIANCE_CANNOT_CREATE_SETTLEMENT_EVIDENCE"
}

test_non_compliance_can_create_settlement_evidence if {
	d := bankroot.decision with input as {
		"actor": {"role": "KORELEDGER_RECONCILIATION"},
		"action": {"name": "CREATE_SETTLEMENT_EVIDENCE"},
	}
	d.allow == true
}

test_banking_cannot_approve_reconciliation if {
	d := bankroot.decision with input as {
		"actor": {"role": "BANKING_INTEGRATION"},
		"action": {"name": "APPROVE_RECONCILIATION"},
	}
	d.allow == false
	d.rule == "BANKING_CANNOT_APPROVE_RECONCILIATION"
}

test_treasury_cannot_override_compliance if {
	d := bankroot.decision with input as {
		"actor": {"role": "TREASURY_SETTLEMENT"},
		"action": {"name": "AUTHORIZE_ROUTE_OVERRIDE"},
		"compliance_status": "PENDING",
	}
	d.allow == false
	d.rule == "TREASURY_CANNOT_OVERRIDE_COMPLIANCE"
}

test_treasury_can_authorize_when_compliance_clear if {
	d := bankroot.decision with input as {
		"actor": {"role": "TREASURY_SETTLEMENT"},
		"action": {"name": "AUTHORIZE_ROUTE_OVERRIDE"},
		"compliance_status": "CLEAR",
	}
	d.allow == true
}

# --- Prohibited / unknown -------------------------------------------------------

test_prohibited_automatic_action_denied_for_any_role if {
	d := bankroot.decision with input as {
		"actor": {"role": "RELEASE_AUTHORITY"},
		"action": {"name": "AUTO_PRODUCTION_ACTIVATION"},
		"gate_statuses": passing_gate,
	}
	d.allow == false
	d.rule == "PROHIBITED_AUTOMATIC_ACTION"
}

test_unknown_role_denied if {
	d := bankroot.decision with input as {
		"actor": {"role": "MADE_UP_ROLE"},
		"action": {"name": "CREATE_SETTLEMENT_EVIDENCE"},
	}
	d.allow == false
	d.rule == "UNKNOWN_ROLE"
}

test_unknown_action_denied if {
	d := bankroot.decision with input as {
		"actor": {"role": "RELEASE_AUTHORITY"},
		"action": {"name": "FLY_TO_MOON"},
	}
	d.allow == false
	d.rule == "UNKNOWN_ACTION"
}

test_empty_input_denied if {
	d := bankroot.decision with input as {}
	d.allow == false
}
