# -*- coding: utf-8 -*-
"""Tests for GoDaddy wildcard ingress TLS manifest lint/fix."""

from __future__ import annotations

from pathlib import Path

from korenet_infrastructure.networking.godaddy_ingress_tls import (
    CANONICAL_CLOUD,
    fix_manifest_text,
    lint_manifest,
)


SAMPLE_LEGACY = """
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: test-ingress
  annotations:
    cert-manager.io/cluster-issuer: letsencrypt-prod
spec:
  ingressClassName: nginx
  tls:
    - hosts:
        - demo.korenet.cloud
      secretName: wildcardcloudcert
  rules:
    - host: demo.korenet.cloud
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: demo
                port:
                  number: 8080
"""


def test_lint_flags_legacy_secret_and_cert_manager(tmp_path: Path):
    path = tmp_path / "ingress.yaml"
    path.write_text(SAMPLE_LEGACY, encoding="utf-8")
    issues = lint_manifest(path)
    codes = {i.issue for i in issues}
    assert "cert_manager_on_korenet_cloud" in codes
    assert any(i.issue.startswith("legacy_tls_secret:") for i in issues)


def test_fix_replaces_legacy_secret_and_strips_cert_manager():
    fixed, changed = fix_manifest_text(SAMPLE_LEGACY)
    assert changed == 1
    assert CANONICAL_CLOUD in fixed
    assert "wildcardcloudcert\n" not in fixed.replace(CANONICAL_CLOUD, "")
    assert "cert-manager.io/cluster-issuer" not in fixed


def test_fix_idempotent():
    fixed, _ = fix_manifest_text(SAMPLE_LEGACY)
    again, changed = fix_manifest_text(fixed)
    assert changed == 0
    assert again == fixed


def test_non_utf8_without_ingress_is_clean(tmp_path: Path):
    path = tmp_path / "crlf-secret.yaml"
    path.write_bytes(b"apiVersion: v1\r\nkind: Secret\r\nmetadata:\r\n  name: demo\r\n")
    issues = lint_manifest(path)
    assert issues == []
