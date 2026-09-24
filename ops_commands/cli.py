#!/usr/bin/env python3
"""
CLI wrapper for ops_commands module.

This module provides the command-line interface entry points for:
- retro-ops-runall: Retroactive ops reconciliation command
- historical-ops-tiered: Historical ops tiered treasury orchestrator

Usage:
    python -m ops_commands.cli [command]
    retro-ops-runall (if installed via setup.py)
    historical-ops-tiered (if installed via setup.py)
"""

import sys


def main():
    """Main CLI entry point with command routing."""
    if len(sys.argv) > 1:
        command = sys.argv[1]
        if command == "historical-ops-tiered":
            from .historical_ops_tiered_orchestrator import main as historical_main
            sys.argv = sys.argv[1:]  # Remove the command from argv
            historical_main()
            return
        elif command == "retro-ops-runall":
            from .retro_ops_runall import main as retro_main
            sys.argv = sys.argv[1:]
            retro_main()
            return
    
    # Default to retro-ops-runall for backward compatibility
    from .retro_ops_runall import main as retro_main
    retro_main()


def historical_ops_tiered_main():
    """Entry point for historical-ops-tiered command."""
    from .historical_ops_tiered_orchestrator import main as historical_main
    historical_main()


def retro_ops_runall_main():
    """Entry point for retro-ops-runall command."""
    from .retro_ops_runall import main as retro_main
    retro_main()


if __name__ == "__main__":
    main()
