"""Tests for global sovereign stack override authority."""

from korenet_infrastructure.sovereign.sovereign_stack_override import (
    evaluate_sovereign_stack_override,
    is_sovereign_stack_override_armed,
)


def test_override_inactive_by_default():
    env = {"KORENET_SOVEREIGN_STACK_OVERRIDE": "", "KORENET_QUANTUM_SOVEREIGN_OVERRIDE": ""}
    assert is_sovereign_stack_override_armed(env) is False
    status = evaluate_sovereign_stack_override(env)
    assert status.active is False


def test_override_active_when_env_armed():
    env = {"KORENET_SOVEREIGN_STACK_OVERRIDE": "1"}
    status = evaluate_sovereign_stack_override(env, mtls_superadmin_hint=True)
    assert status.active is True
    assert "mTLS superadmin" in status.reason


def test_override_disabled_flag():
    env = {
        "KORENET_SOVEREIGN_STACK_OVERRIDE": "1",
        "KORENET_SOVEREIGN_STACK_OVERRIDE_DISABLED": "true",
    }
    assert is_sovereign_stack_override_armed(env) is False
