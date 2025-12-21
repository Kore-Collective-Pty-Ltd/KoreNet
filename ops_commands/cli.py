#!/usr/bin/env python3
"""
CLI wrapper for retro-ops-runall command.

This module provides the command-line interface entry point for the
retro-ops-runall command, allowing it to be installed as a system command.

Usage:
    python -m ops_commands.cli
    retro-ops-runall (if installed via setup.py)
"""

from .retro_ops_runall import main

if __name__ == "__main__":
    main()
