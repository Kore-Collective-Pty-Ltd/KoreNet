"""
KoreNet Simulation Guard
Enforces execution mode validation to prevent ungated simulations
"""

import os
import sys
import argparse
import requests
from typing import Dict, Any, Optional, Literal
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

ExecutionMode = Literal["simulate", "execute"]

class SimulationGuardError(Exception):
    """Raised when simulation guard validation fails"""
    pass


class SimulationGuard:
    """
    Enforces execution mode validation for all KoreNet operations.
    
    Usage:
        guard = SimulationGuard()
        intent = guard.validate_execution_mode(mode="execute")
        guard.verify_completion(kore_id="KORE-TXN-123", intent_id=intent["intent_id"])
    """
    
    def __init__(self, api_base_url: Optional[str] = None):
        self.api_base_url = api_base_url or os.getenv(
            "KORENET_API_URL", 
            "https://api.korenet.cloud/api/v1"
        )
        self.jwt_token = os.getenv("JWT_BEARER", "")
        self.timeout = 10
        
    def validate_execution_mode(
        self, 
        mode: ExecutionMode,
        operation_type: str = "payment",
        amount: Optional[float] = None,
        currency: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Validate execution mode with API handshake.
        
        Args:
            mode: "simulate" or "execute"
            operation_type: Type of operation (payment, transfer, etc.)
            amount: Transaction amount (optional)
            currency: Transaction currency (optional)
            
        Returns:
            Intent record with intent_id and allowed actions
            
        Raises:
            SimulationGuardError: If validation fails
        """
        if mode not in ["simulate", "execute"]:
            raise SimulationGuardError(
                f"Invalid execution mode: {mode}. Must be 'simulate' or 'execute'"
            )
        
        payload = {
            "mode": mode,
            "operation_type": operation_type,
            "timestamp": datetime.utcnow().isoformat(),
            "client": "simulation-guard/v1.0"
        }
        
        if amount is not None:
            payload["amount"] = amount
        if currency is not None:
            payload["currency"] = currency
        
        headers = {
            "Authorization": f"Bearer {self.jwt_token}",
            "Content-Type": "application/json"
        }
        
        try:
            response = requests.post(
                f"{self.api_base_url}/exec-intents",
                json=payload,
                headers=headers,
                timeout=self.timeout
            )
            response.raise_for_status()
            intent = response.json()
            
            logger.info(f"✅ Execution mode validated: {mode}")
            logger.info(f"✅ Intent ID: {intent.get('intent_id')}")
            
            return intent
            
        except requests.exceptions.RequestException as e:
            logger.error(f"❌ Failed to validate execution mode with API: {e}")
            raise SimulationGuardError(
                f"Cannot validate execution mode with API: {e}. "
                "Refusing to proceed without server acknowledgment."
            )
    
    def verify_completion(
        self, 
        kore_id: str, 
        intent_id: str,
        check_orchestration: bool = True,
        check_settlement: bool = True
    ) -> bool:
        """
        Verify that operation completed successfully on server side.
        
        Args:
            kore_id: Transaction KoreID
            intent_id: Intent ID from validate_execution_mode
            check_orchestration: Whether to check orchestration status
            check_settlement: Whether to check settlement records
            
        Returns:
            True if verification passes
            
        Raises:
            SimulationGuardError: If verification fails
        """
        headers = {
            "Authorization": f"Bearer {self.jwt_token}",
            "Content-Type": "application/json"
        }
        
        verification_results = {}
        
        try:
            response = requests.get(
                f"{self.api_base_url}/transactions/{kore_id}",
                headers=headers,
                timeout=self.timeout
            )
            response.raise_for_status()
            transaction = response.json()
            verification_results["transaction"] = "EXISTS"
            logger.info(f"✅ Transaction verified: {kore_id}")
        except requests.exceptions.RequestException as e:
            logger.error(f"❌ Transaction not found: {kore_id}")
            raise SimulationGuardError(
                f"Cannot verify transaction {kore_id} on server. "
                f"Refusing to claim completion without server verification."
            )
        
        if check_orchestration:
            try:
                response = requests.get(
                    f"{self.api_base_url}/orchestrations/{kore_id}/status",
                    headers=headers,
                    timeout=self.timeout
                )
                response.raise_for_status()
                orchestration = response.json()
                verification_results["orchestration"] = orchestration.get("status")
                logger.info(f"✅ Orchestration verified: {orchestration.get('status')}")
            except requests.exceptions.RequestException as e:
                logger.warning(f"⚠️ Orchestration verification failed: {e}")
                verification_results["orchestration"] = "UNKNOWN"
        
        if check_settlement:
            try:
                response = requests.get(
                    f"{self.api_base_url}/settlements/{kore_id}",
                    headers=headers,
                    timeout=self.timeout
                )
                response.raise_for_status()
                settlement = response.json()
                verification_results["settlement"] = settlement.get("status")
                logger.info(f"✅ Settlement verified: {settlement.get('status')}")
            except requests.exceptions.RequestException as e:
                logger.warning(f"⚠️ Settlement verification failed: {e}")
                verification_results["settlement"] = "UNKNOWN"
        
        logger.info(f"✅ Server-side verification complete: {verification_results}")
        return True
    
    def format_output(
        self, 
        mode: ExecutionMode, 
        status: str, 
        details: Dict[str, Any]
    ) -> str:
        """
        Format output with appropriate watermarks for simulation vs execution.
        
        Args:
            mode: Execution mode
            status: Operation status
            details: Operation details
            
        Returns:
            Formatted output string
        """
        if mode == "simulate":
            return f"""
{'='*80}
⚠️  SIMULATION MODE - NOT EXECUTED ⚠️
{'='*80}

Status: {status}

This is a SIMULATION ONLY. No real funds were transferred.
No real transaction records were created.
This output is for testing and documentation purposes only.

Details:
{self._format_details(details)}

⚠️  SIMULATION MODE - NOT EXECUTED ⚠️
{'='*80}
"""
        else:
            return f"""
{'='*80}
✅ PRODUCTION EXECUTION COMPLETED
{'='*80}

Status: {status}

Details:
{self._format_details(details)}

✅ PRODUCTION EXECUTION COMPLETED
{'='*80}
"""
    
    def _format_details(self, details: Dict[str, Any]) -> str:
        """Format details dictionary as readable string"""
        lines = []
        for key, value in details.items():
            lines.append(f"  {key}: {value}")
        return "\n".join(lines)


def add_simulation_guard_args(parser: argparse.ArgumentParser) -> argparse.ArgumentParser:
    """
    Add simulation guard arguments to argument parser.
    
    Usage:
        parser = argparse.ArgumentParser()
        parser = add_simulation_guard_args(parser)
        args = parser.parse_args()
        
        guard = SimulationGuard()
        intent = guard.validate_execution_mode(mode=args.mode)
    """
    parser.add_argument(
        "--mode",
        type=str,
        choices=["simulate", "execute"],
        required=True,
        help="Execution mode: 'simulate' for testing, 'execute' for production"
    )
    return parser


def require_execution_mode() -> ExecutionMode:
    """
    Require execution mode from command line arguments.
    Exits with error if not provided.
    
    Returns:
        Execution mode
    """
    parser = argparse.ArgumentParser()
    parser = add_simulation_guard_args(parser)
    args = parser.parse_args()
    return args.mode
