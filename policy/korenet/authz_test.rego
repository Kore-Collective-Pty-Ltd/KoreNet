package korenet.authz_test

# Unit tests for the KoreNet authorization policy (Enhancement #21).
# Run: opa test ./policy -v

import data.korenet.authz
import future.keywords.if

# Shared test data document (mirrors policy/data/allowed_actions.json).
# NOTE: must NOT be named with a `test_` prefix — OPA would run it as a test.
sample_data := {"allowed_actions": {
	"operator": ["getSettlementTotals", "getPendingSettlements"],
	"commander": ["getSettlementTotals", "proposeRunbook"],
}}

# --- Deny-by-default ----------------------------------------------------------

test_deny_by_default_empty_input if {
	not authz.allow with input as {}
}

test_deny_unknown_role if {
	not authz.allow with input as {
		"actor": {"tier": "quantum-sovereign", "role": "stranger"},
		"action": {"name": "getSettlementTotals", "money_movement": false},
	}
		with data.allowed_actions as sample_data.allowed_actions
}

test_deny_wrong_tier if {
	not authz.allow with input as {
		"actor": {"tier": "standard", "role": "operator"},
		"action": {"name": "getSettlementTotals", "money_movement": false},
	}
		with data.allowed_actions as sample_data.allowed_actions
}

test_deny_ungranted_action if {
	not authz.allow with input as {
		"actor": {"tier": "quantum-sovereign", "role": "operator"},
		"action": {"name": "proposeRunbook", "money_movement": false},
	}
		with data.allowed_actions as sample_data.allowed_actions
}

# --- Allow paths --------------------------------------------------------------

test_allow_granted_readonly_action if {
	authz.allow with input as {
		"actor": {"tier": "quantum-sovereign", "role": "operator"},
		"action": {"name": "getSettlementTotals", "money_movement": false},
	}
		with data.allowed_actions as sample_data.allowed_actions
}

test_allow_commander_propose if {
	authz.allow with input as {
		"actor": {"tier": "quantum-sovereign", "role": "commander"},
		"action": {"name": "proposeRunbook", "money_movement": false},
	}
		with data.allowed_actions as sample_data.allowed_actions
}

# --- Obligations --------------------------------------------------------------

test_money_movement_requires_dual_approval if {
	authz.obligations.require_dual_approval with input as {
		"actor": {"tier": "quantum-sovereign", "role": "commander"},
		"action": {"name": "proposeRunbook", "money_movement": true},
	}
		with data.allowed_actions as sample_data.allowed_actions
}

test_no_dual_approval_for_readonly if {
	not authz.obligations.require_dual_approval with input as {
		"actor": {"tier": "quantum-sovereign", "role": "operator"},
		"action": {"name": "getSettlementTotals", "money_movement": false},
	}
		with data.allowed_actions as sample_data.allowed_actions
}

test_confidential_resource_requires_evidence if {
	authz.obligations.require_evidence with input as {
		"actor": {"tier": "quantum-sovereign", "role": "operator"},
		"action": {"name": "getSettlementTotals", "money_movement": false},
		"resource": {"urn": "settlement/totals", "classification": "confidential"},
	}
		with data.allowed_actions as sample_data.allowed_actions
}

# --- Decision object ----------------------------------------------------------

test_decision_object_shape if {
	d := authz.decision with input as {
		"actor": {"tier": "quantum-sovereign", "role": "operator"},
		"action": {"name": "getSettlementTotals", "money_movement": false},
	}
		with data.allowed_actions as sample_data.allowed_actions
	d.allow == true
	d.reason == "allow"
}

# --- Regression: real bundled data (policy/data.json) MUST mount at ------------
# --- data.allowed_actions. These tests deliberately do NOT override data so ---
# --- a bundle data-mount regression (e.g. wrong filename/path) is caught. -----

test_bundled_data_mounts_operator_grant if {
	authz.allow with input as {
		"actor": {"tier": "quantum-sovereign", "role": "operator"},
		"action": {"name": "getSettlementTotals", "money_movement": false},
	}
}

test_bundled_data_mounts_commander_propose if {
	authz.allow with input as {
		"actor": {"tier": "quantum-sovereign", "role": "commander"},
		"action": {"name": "proposeRunbook", "money_movement": false},
	}
}

test_bundled_data_denies_operator_propose if {
	not authz.allow with input as {
		"actor": {"tier": "quantum-sovereign", "role": "operator"},
		"action": {"name": "proposeRunbook", "money_movement": false},
	}
}
