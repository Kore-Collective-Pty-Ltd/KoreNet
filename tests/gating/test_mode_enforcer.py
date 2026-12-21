"""
Tests for ModeEnforcer - mode enforcement and gating.
"""

import sys
import os
from unittest.mock import Mock, patch, MagicMock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from korenet_gating.mode_enforcer import ModeEnforcer, GenesisMode, KrptMode, LickMode
from korenet_gating.gate_client import GateDecision
from korenet_gating.action_types import ActionType


class TestModeEnforcer:
    """Tests for ModeEnforcer"""

    def setup_method(self):
        """Set up test fixtures"""
        self.mock_gate_client = Mock()
        self.mock_key_provider = Mock()
        self.mock_key_provider.execution_enabled = True
        self.mock_key_provider.is_key_available = True

    @patch.dict(os.environ, {
        "GENESIS_MODE": "DRY_RUN",
        "KRPT_MODE": "LISTEN_ONLY",
        "LICK_MODE": "VALIDATION_ONLY",
        "SENTINEL_GATE_REQUIRED": "false"
    })
    def test_dry_run_mode_skips_execution(self):
        """Test that DRY_RUN mode skips execution"""
        enforcer = ModeEnforcer(
            gate_client=self.mock_gate_client,
            key_provider=self.mock_key_provider
        )
        
        action_called = False
        def action_fn():
            nonlocal action_called
            action_called = True
            return "result"
        
        result = enforcer.execute_action(
            action_type=ActionType.POST_LEDGER.value,
            payload={"amount": 1000},
            action_fn=action_fn
        )
        
        assert result.success, "DRY_RUN should return success"
        assert result.suppressed_by_policy, "DRY_RUN should suppress by policy"
        assert not action_called, "Action should not be called in DRY_RUN"

    @patch.dict(os.environ, {
        "GENESIS_MODE": "VALIDATE_ONLY",
        "KRPT_MODE": "LISTEN_ONLY",
        "LICK_MODE": "VALIDATION_ONLY",
        "SENTINEL_GATE_REQUIRED": "false"
    })
    def test_validate_only_mode_skips_execution(self):
        """Test that VALIDATE_ONLY mode skips execution"""
        enforcer = ModeEnforcer(
            gate_client=self.mock_gate_client,
            key_provider=self.mock_key_provider
        )
        
        action_called = False
        def action_fn():
            nonlocal action_called
            action_called = True
            return "result"
        
        result = enforcer.execute_action(
            action_type=ActionType.POST_LEDGER.value,
            payload={"amount": 1000},
            action_fn=action_fn
        )
        
        assert result.success, "VALIDATE_ONLY should return success"
        assert result.suppressed_by_policy, "VALIDATE_ONLY should suppress by policy"
        assert not action_called, "Action should not be called in VALIDATE_ONLY"

    @patch.dict(os.environ, {
        "GENESIS_MODE": "EXECUTE_WITH_HUMAN_GATE",
        "KRPT_MODE": "LISTEN_ONLY",
        "LICK_MODE": "VALIDATION_ONLY",
        "SENTINEL_GATE_REQUIRED": "false"
    })
    def test_krpt_listen_only_suppresses_krpt_fire(self):
        """Test that KRPT LISTEN_ONLY suppresses KRPT_FIRE actions"""
        enforcer = ModeEnforcer(
            gate_client=self.mock_gate_client,
            key_provider=self.mock_key_provider
        )
        
        action_called = False
        def action_fn():
            nonlocal action_called
            action_called = True
            return "result"
        
        result = enforcer.execute_action(
            action_type=ActionType.KRPT_FIRE.value,
            payload={"event": "test"},
            action_fn=action_fn
        )
        
        assert result.success, "KRPT LISTEN_ONLY should return success"
        assert result.suppressed_by_policy, "KRPT LISTEN_ONLY should suppress by policy"
        assert not action_called, "KRPT_FIRE should not be called in LISTEN_ONLY"

    @patch.dict(os.environ, {
        "GENESIS_MODE": "EXECUTE_WITH_HUMAN_GATE",
        "KRPT_MODE": "LISTEN_ONLY",
        "LICK_MODE": "VALIDATION_ONLY",
        "SENTINEL_GATE_REQUIRED": "false"
    })
    def test_lick_validation_only_blocks_destructive(self):
        """Test that LICK VALIDATION_ONLY blocks destructive actions"""
        enforcer = ModeEnforcer(
            gate_client=self.mock_gate_client,
            key_provider=self.mock_key_provider
        )
        
        result = enforcer.execute_action(
            action_type=ActionType.DISSOLVE.value,
            payload={"vault_id": "test"},
            action_fn=lambda: "result"
        )
        
        assert not result.success, "LICK VALIDATION_ONLY should block destructive"
        assert "blocked" in result.error.lower(), "Error should mention blocked"

    @patch.dict(os.environ, {
        "GENESIS_MODE": "EXECUTE_WITH_HUMAN_GATE",
        "KRPT_MODE": "ARMED",
        "LICK_MODE": "FULL",
        "SENTINEL_GATE_REQUIRED": "true",
        "FAIL_CLOSED_ON_KEYVAULT_ERROR": "true"
    })
    def test_execution_disabled_blocks_all_actions(self):
        """Test that EXECUTION_DISABLED blocks all actions"""
        self.mock_key_provider.execution_enabled = False
        
        enforcer = ModeEnforcer(
            gate_client=self.mock_gate_client,
            key_provider=self.mock_key_provider
        )
        
        result = enforcer.execute_action(
            action_type=ActionType.POST_LEDGER.value,
            payload={"amount": 1000},
            action_fn=lambda: "result"
        )
        
        assert not result.success, "EXECUTION_DISABLED should block action"
        assert "disabled" in result.error.lower(), "Error should mention disabled"

    @patch.dict(os.environ, {
        "GENESIS_MODE": "EXECUTE_WITH_HUMAN_GATE",
        "KRPT_MODE": "ARMED",
        "LICK_MODE": "FULL",
        "SENTINEL_GATE_REQUIRED": "true",
        "HUMAN_ACK_REQUIRED": "true"
    })
    def test_tier_a_requires_ack(self):
        """Test that Tier A actions require ACK"""
        self.mock_gate_client.authorize.return_value = GateDecision(
            decision="REQUIRE_ACK",
            tier="A",
            decision_token="test-token",
            expires_at="2026-01-01T00:00:00Z",
            reason="Tier A requires ACK",
            action_id="action-123"
        )
        
        enforcer = ModeEnforcer(
            gate_client=self.mock_gate_client,
            key_provider=self.mock_key_provider
        )
        
        result = enforcer.execute_action(
            action_type=ActionType.DISSOLVE.value,
            payload={"vault_id": "test"},
            action_fn=lambda: "result"
        )
        
        assert result.waiting_for_ack, "Tier A should wait for ACK"
        assert result.action_id == "action-123", "Action ID should be set"

    @patch.dict(os.environ, {
        "GENESIS_MODE": "EXECUTE_WITH_HUMAN_GATE",
        "KRPT_MODE": "ARMED",
        "LICK_MODE": "FULL",
        "SENTINEL_GATE_REQUIRED": "true"
    })
    def test_gate_deny_blocks_action(self):
        """Test that gate DENY blocks action"""
        self.mock_gate_client.authorize.return_value = GateDecision(
            decision="DENY",
            tier="C",
            decision_token="",
            expires_at="2026-01-01T00:00:00Z",
            reason="Policy violation",
            action_id="action-123"
        )
        
        enforcer = ModeEnforcer(
            gate_client=self.mock_gate_client,
            key_provider=self.mock_key_provider
        )
        
        result = enforcer.execute_action(
            action_type=ActionType.POST_LEDGER.value,
            payload={"amount": 1000},
            action_fn=lambda: "result"
        )
        
        assert not result.success, "Gate DENY should block action"
        assert "denied" in result.error.lower(), "Error should mention denied"

    @patch.dict(os.environ, {
        "GENESIS_MODE": "EXECUTE_WITH_HUMAN_GATE",
        "KRPT_MODE": "ARMED",
        "LICK_MODE": "FULL",
        "SENTINEL_GATE_REQUIRED": "true",
        "HUMAN_ACK_REQUIRED": "false"
    })
    def test_gate_allow_executes_action(self):
        """Test that gate ALLOW executes action"""
        self.mock_gate_client.authorize.return_value = GateDecision(
            decision="ALLOW",
            tier="C",
            decision_token="test-token",
            expires_at="2026-01-01T00:00:00Z",
            reason="Allowed",
            action_id="action-123"
        )
        
        enforcer = ModeEnforcer(
            gate_client=self.mock_gate_client,
            key_provider=self.mock_key_provider
        )
        
        action_called = False
        def action_fn():
            nonlocal action_called
            action_called = True
            return "result"
        
        result = enforcer.execute_action(
            action_type=ActionType.POST_LEDGER.value,
            payload={"amount": 1000},
            action_fn=action_fn
        )
        
        assert result.success, "Gate ALLOW should execute action"
        assert action_called, "Action should be called"
        assert result.result == "result", "Result should be returned"


class TestKrptModeEnforcement:
    """Tests for KRPT mode enforcement"""

    def setup_method(self):
        """Set up test fixtures"""
        self.mock_gate_client = Mock()
        self.mock_key_provider = Mock()
        self.mock_key_provider.execution_enabled = True
        self.mock_key_provider.is_key_available = True

    @patch.dict(os.environ, {
        "GENESIS_MODE": "EXECUTE_WITH_HUMAN_GATE",
        "KRPT_MODE": "LISTEN_ONLY",
        "LICK_MODE": "FULL",
        "SENTINEL_GATE_REQUIRED": "false"
    })
    def test_krpt_listen_only_suppresses_release_to_beneficiary(self):
        """Test KRPT LISTEN_ONLY suppresses RELEASE_TO_BENEFICIARY"""
        enforcer = ModeEnforcer(
            gate_client=self.mock_gate_client,
            key_provider=self.mock_key_provider
        )
        
        result = enforcer.execute_action(
            action_type=ActionType.RELEASE_TO_BENEFICIARY.value,
            payload={"amount": 1000},
            action_fn=lambda: "result"
        )
        
        assert result.suppressed_by_policy, "RELEASE_TO_BENEFICIARY should be suppressed"

    @patch.dict(os.environ, {
        "GENESIS_MODE": "EXECUTE_WITH_HUMAN_GATE",
        "KRPT_MODE": "LISTEN_ONLY",
        "LICK_MODE": "FULL",
        "SENTINEL_GATE_REQUIRED": "false"
    })
    def test_krpt_listen_only_suppresses_settle(self):
        """Test KRPT LISTEN_ONLY suppresses SETTLE"""
        enforcer = ModeEnforcer(
            gate_client=self.mock_gate_client,
            key_provider=self.mock_key_provider
        )
        
        result = enforcer.execute_action(
            action_type=ActionType.SETTLE.value,
            payload={"amount": 1000},
            action_fn=lambda: "result"
        )
        
        assert result.suppressed_by_policy, "SETTLE should be suppressed"

    @patch.dict(os.environ, {
        "GENESIS_MODE": "EXECUTE_WITH_HUMAN_GATE",
        "KRPT_MODE": "LISTEN_ONLY",
        "LICK_MODE": "FULL",
        "SENTINEL_GATE_REQUIRED": "false"
    })
    def test_krpt_listen_only_allows_post_ledger(self):
        """Test KRPT LISTEN_ONLY allows non-KRPT-fireable actions"""
        enforcer = ModeEnforcer(
            gate_client=self.mock_gate_client,
            key_provider=self.mock_key_provider
        )
        
        action_called = False
        def action_fn():
            nonlocal action_called
            action_called = True
            return "result"
        
        result = enforcer.execute_action(
            action_type=ActionType.POST_LEDGER.value,
            payload={"amount": 1000},
            action_fn=action_fn
        )
        
        assert result.success, "POST_LEDGER should succeed"
        assert action_called, "POST_LEDGER should be called"


class TestLickModeEnforcement:
    """Tests for LICK mode enforcement"""

    def setup_method(self):
        """Set up test fixtures"""
        self.mock_gate_client = Mock()
        self.mock_key_provider = Mock()
        self.mock_key_provider.execution_enabled = True
        self.mock_key_provider.is_key_available = True

    @patch.dict(os.environ, {
        "GENESIS_MODE": "EXECUTE_WITH_HUMAN_GATE",
        "KRPT_MODE": "ARMED",
        "LICK_MODE": "VALIDATION_ONLY",
        "SENTINEL_GATE_REQUIRED": "false"
    })
    def test_lick_validation_only_blocks_wipe(self):
        """Test LICK VALIDATION_ONLY blocks WIPE"""
        enforcer = ModeEnforcer(
            gate_client=self.mock_gate_client,
            key_provider=self.mock_key_provider
        )
        
        result = enforcer.execute_action(
            action_type=ActionType.WIPE.value,
            payload={"ledger_id": "test"},
            action_fn=lambda: "result"
        )
        
        assert not result.success, "WIPE should be blocked"
        assert "blocked" in result.error.lower()

    @patch.dict(os.environ, {
        "GENESIS_MODE": "EXECUTE_WITH_HUMAN_GATE",
        "KRPT_MODE": "ARMED",
        "LICK_MODE": "VALIDATION_ONLY",
        "SENTINEL_GATE_REQUIRED": "false"
    })
    def test_lick_validation_only_blocks_net(self):
        """Test LICK VALIDATION_ONLY blocks NET"""
        enforcer = ModeEnforcer(
            gate_client=self.mock_gate_client,
            key_provider=self.mock_key_provider
        )
        
        result = enforcer.execute_action(
            action_type=ActionType.NET.value,
            payload={"positions": []},
            action_fn=lambda: "result"
        )
        
        assert not result.success, "NET should be blocked"

    @patch.dict(os.environ, {
        "GENESIS_MODE": "EXECUTE_WITH_HUMAN_GATE",
        "KRPT_MODE": "ARMED",
        "LICK_MODE": "VALIDATION_ONLY",
        "SENTINEL_GATE_REQUIRED": "false"
    })
    def test_lick_validation_only_blocks_rebalance(self):
        """Test LICK VALIDATION_ONLY blocks REBALANCE"""
        enforcer = ModeEnforcer(
            gate_client=self.mock_gate_client,
            key_provider=self.mock_key_provider
        )
        
        result = enforcer.execute_action(
            action_type=ActionType.REBALANCE.value,
            payload={"portfolio": "test"},
            action_fn=lambda: "result"
        )
        
        assert not result.success, "REBALANCE should be blocked"


if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v"])
