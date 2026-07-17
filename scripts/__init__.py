"""Utility scripts for KoreNet KIP workflow reporting.

This package exposes CLI entrypoints without importing optional rail dependencies
at package import time.
"""

__all__ = ["prepare_mt199", "validate_tx", "sign_payload"]


def prepare_mt199(*args, **kwargs):
    from .mt199_sender import prepare_mt199 as _prepare_mt199

    return _prepare_mt199(*args, **kwargs)


def validate_tx(*args, **kwargs):
    from .mt199_sender import validate_tx as _validate_tx

    return _validate_tx(*args, **kwargs)


def sign_payload(*args, **kwargs):
    from .mt199_sender import sign_payload as _sign_payload

    return _sign_payload(*args, **kwargs)
