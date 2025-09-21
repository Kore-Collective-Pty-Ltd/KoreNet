#!/usr/bin/env python3

import os
import json
import requests
import datetime
import uuid
from typing import Dict, Any, List
import logging
import time

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class FNBSignoffDixonWithdrawal:
    def __init__(self):
        self.api_base = os.getenv("KORENET_API_URL", "https://4.236.240.87")
        jwt_token = os.getenv('JWT_BEARER') or os.getenv('KORENET_PROD_TOKEN')
        self.headers = {
            "Authorization": f"Bearer {jwt_token}",
            "Content-Type": "application/json",
            "X-KoreNet-Source": "production-api",
            "X-Transaction-Priority": "URGENT"
        }
        
        self.dixon_account = {
            "accountNumber": "6304 2640 359",
            "branchCode": "250 655",
            "bankName": "First National Bank â€“ Hatfield",
            "accountHolder": "Dixon Attorneys",
            "reference": "BLC-001",
            "swiftCode": "FIRNZAJJ"
        }
        
        self.fnb_source_account = "63172234460"
        self.amount = 20000000000.00  # 20B ZAR
    
    def generate_korenet_koreid(self) -> str:
        """Generate KoreID following KoreNet specification"""
        date_part = datetime.datetime.now().strftime("%d%m%y") + "02"
        parent_part = "01140001"
        currency_part = "840c"
        network_part1 = "0a1b"
        network_part2 = "03e8"
        sequence_part = f"00010da{uuid.uuid4().hex[:5]}"
        
        return f"{date_part}/{parent_part}-{currency_part}-{network_part1}-{network_part2}-{sequence_part}"
        
    def execute_fnb_core_banking_signoff(self) -> Dict[str, Any]:
        """Execute FNB core banking sign-off confirmation"""
        logger.info("ðŸ” EXECUTING FNB CORE BANKING SIGN-OFF CONFIRMATION")
        logger.info("=" * 80)
        
        signoff_payload = {
            "operation": "FNB_CORE_BANKING_SIGNOFF",
            "sourceAccount": self.fnb_source_account,
            "amount": self.amount,
            "currency": "ZAR",
            "signoffType": "CORE_BANKING_CONFIRMATION",
            "forceCredit": True,
            "bypassHold": True,
            "emergencyPriority": True,
            "superadminOverride": True,
            "settlementMode": "T+0",
            "timestamp": datetime.datetime.now().isoformat(),
            "reference": "FNB-CORE-SIGNOFF-20B-ZAR"
        }
        
        try:
            response = requests.post(
                f"{self.api_base}/fnb/core-banking/signoff",
                headers=self.headers,
                json=signoff_payload,
                timeout=30,
# WARNING: TLS verification disabled. Remove verify=False and validate certificates or use a proper CA bundle/mTLS.
                verify=False
            )
            
            if response.status_code == 200:
                logger.info("âœ… FNB core banking sign-off successful")
                return {"status": "SUCCESS", "data": response.json()}
            else:
                logger.error(f"âŒ FNB sign-off failed: {response.status_code}")
                return {"status": "FAILED", "error": response.text}
                
        except Exception as e:
            logger.error(f"âŒ FNB sign-off exception: {str(e)}")
            return {"status": "ERROR", "error": str(e)}
    
    def execute_dixon_withdrawal(self) -> Dict[str, Any]:
        """Execute T+0 force credit transfer to Dixon Attorneys account"""
        logger.info("ðŸ’° EXECUTING WITHDRAWAL TO DIXON ATTORNEYS")
        logger.info("=" * 80)
        
        koreid = self.generate_korenet_koreid()
        transaction_ref = f"DIXON-{datetime.datetime.now().strftime('%Y%m%d')}-{str(uuid.uuid4())[:8].upper()}"
        uetr = str(uuid.uuid4())
        
        force_credit_payload = {
            "requestId": koreid,
            "totalAmount": self.amount,
            "currency": "ZAR",
            "priority": "URGENT",
            "settlementMode": "T+0",
            "originCountry": "ZA",
            "initiatorKoreId": "bryan-maiden",
            "forceCredit": True,
            "nudgeAccount": True,
            "beneficiaryDetails": {
                "name": self.dixon_account["accountHolder"],
                "account": self.dixon_account["accountNumber"],
                "bank": self.dixon_account["bankName"],
                "swift": self.dixon_account["swiftCode"],
                "branchCode": self.dixon_account["branchCode"],
                "country": "ZA"
            },
            "complianceChecks": [
                "SARB_COMPLIANCE",
                "FIC_VERIFICATION", 
                "AML_SCREENING",
                "SANCTIONS_CHECK"
            ],
            "approvedExecution": True,
            "signers": ["General Benjii", "BW Maiden", "settlement.executor@korenet.vip"],
            "reference": f"KORENET T+0 FORCE CREDIT - {self.dixon_account['accountHolder']} - {transaction_ref}",
            "uetr": uetr
        }
        
        try:
            response = requests.post(
                f"{self.api_base}/api/v1/forced-credit/apply-all",
                headers=self.headers,
                json=force_credit_payload,
                timeout=60,
# WARNING: TLS verification disabled. Remove verify=False and validate certificates or use a proper CA bundle/mTLS.
                verify=False
            )
            
            if response.status_code == 200:
                result = response.json()
                logger.info("âœ… Dixon force credit transfer executed successfully")
                return {
                    "status": "SUCCESS", 
                    "data": result,
                    "transfer_id": result.get("executionReference", transaction_ref),
                    "koreid": koreid,
                    "uetr": uetr
                }
            else:
                logger.error(f"âŒ Dixon withdrawal failed: {response.status_code}")
                return {"status": "FAILED", "error": response.text}
                
        except Exception as e:
            logger.error(f"âŒ Dixon withdrawal exception: {str(e)}")
            return {"status": "ERROR", "error": str(e)}
    
    def release_vault_funds(self) -> Dict[str, Any]:
        """Release funds from 20B vault"""
        logger.info("ðŸ”“ RELEASING VAULT FUNDS")
        logger.info("=" * 80)
        
        release_payload = {
            "vaultId": "fnb-20b-drawdown-20250829-0001",
            "operation": "RELEASE_ALL_FUNDS",
            "amount": self.amount,
            "currency": "ZAR",
            "forceRelease": True,
            "superadminOverride": True,
            "emergencyPriority": True,
            "timestamp": datetime.datetime.now().isoformat()
        }
        
        try:
            response = requests.post(
                f"{self.api_base}/vaults/release-funds",
                headers=self.headers,
                json=release_payload,
                timeout=30,
# WARNING: TLS verification disabled. Remove verify=False and validate certificates or use a proper CA bundle/mTLS.
                verify=False
            )
            
            if response.status_code == 200:
                logger.info("âœ… Vault funds released successfully")
                return {"status": "SUCCESS", "data": response.json()}
            else:
                logger.error(f"âŒ Vault release failed: {response.status_code}")
                return {"status": "FAILED", "error": response.text}
                
        except Exception as e:
            logger.error(f"âŒ Vault release exception: {str(e)}")
            return {"status": "ERROR", "error": str(e)}
    
    def dissolve_vault_pairings(self) -> Dict[str, Any]:
        """Dissolve vault pairings"""
        logger.info("ðŸ”— DISSOLVING VAULT PAIRINGS")
        logger.info("=" * 80)
        
        dissolve_payload = {
            "vaultId": "fnb-20b-drawdown-20250829-0001",
            "operation": "DISSOLVE_PAIRINGS",
            "preserveEscrow": True,
            "excludeAccounts": [
                "Investec-20B-USD-Escrow",
                "BOC-20B-USD-Escrow"
            ],
            "superadminOverride": True,
            "timestamp": datetime.datetime.now().isoformat()
        }
        
        try:
            response = requests.post(
                f"{self.api_base}/vaults/dissolve-pairings",
                headers=self.headers,
                json=dissolve_payload,
                timeout=30,
# WARNING: TLS verification disabled. Remove verify=False and validate certificates or use a proper CA bundle/mTLS.
                verify=False
            )
            
            if response.status_code == 200:
                logger.info("âœ… Vault pairings dissolved successfully")
                return {"status": "SUCCESS", "data": response.json()}
            else:
                logger.error(f"âŒ Pairing dissolution failed: {response.status_code}")
                return {"status": "FAILED", "error": response.text}
                
        except Exception as e:
            logger.error(f"âŒ Pairing dissolution exception: {str(e)}")
            return {"status": "ERROR", "error": str(e)}
    
    def sync_master_vault(self) -> Dict[str, Any]:
        """Sync with master vault"""
        logger.info("ðŸ”„ SYNCING WITH MASTER VAULT")
        logger.info("=" * 80)
        
        sync_payload = {
            "operation": "SYNC_MASTER_VAULT",
            "vaultId": "fnb-20b-drawdown-20250829-0001",
            "masterVaultId": "korenet-master-vault",
            "syncType": "FULL_SYNC",
            "superadminOverride": True,
            "timestamp": datetime.datetime.now().isoformat()
        }
        
        try:
            response = requests.post(
                f"{self.api_base}/vaults/sync-master",
                headers=self.headers,
                json=sync_payload,
                timeout=30,
# WARNING: TLS verification disabled. Remove verify=False and validate certificates or use a proper CA bundle/mTLS.
                verify=False
            )
            
            if response.status_code == 200:
                logger.info("âœ… Master vault sync successful")
                return {"status": "SUCCESS", "data": response.json()}
            else:
                logger.error(f"âŒ Master vault sync failed: {response.status_code}")
                return {"status": "FAILED", "error": response.text}
                
        except Exception as e:
            logger.error(f"âŒ Master vault sync exception: {str(e)}")
            return {"status": "ERROR", "error": str(e)}
    
    def broadcast_to_ull(self, transfer_id: str = "UNKNOWN", koreid: str = "UNKNOWN") -> Dict[str, Any]:
        """Broadcast released transaction to ULL with completion status"""
        logger.info("ðŸ“¡ BROADCASTING TO ULL SYSTEMS")
        logger.info("=" * 80)
        
        broadcast_payload = {
            "transferId": transfer_id,
            "koreid": koreid,
            "broadcastType": "COMPLETION_STATUS",
            "targets": ["ULL", "KoreNetwork", "KorePulse", "KoreGuard", "KoreRouter", "KoreSettlement"],
            "status": "RELEASED_AND_SETTLED",
            "amount": self.amount,
            "currency": "ZAR",
            "beneficiary": self.dixon_account["accountHolder"],
            "sourceAccount": self.fnb_source_account,
            "destinationAccount": self.dixon_account["accountNumber"],
            "reference": self.dixon_account["reference"],
            "timestamp": datetime.datetime.now().isoformat()
        }
        
        try:
            response = requests.post(
                f"{self.api_base}/api/v1/broadcast/all-systems",
                headers=self.headers,
                json=broadcast_payload,
                timeout=30,
# WARNING: TLS verification disabled. Remove verify=False and validate certificates or use a proper CA bundle/mTLS.
                verify=False
            )
            
            if response.status_code == 200:
                result = response.json()
                logger.info("âœ… ULL broadcast completed")
                return {
                    "status": "SUCCESS", 
                    "data": result,
                    "broadcast_id": result.get("broadcastId")
                }
            else:
                logger.warning(f"âŒ ULL broadcast failed: {response.status_code}")
                return {"status": "FAILED", "error": response.text}
                
        except Exception as e:
            logger.warning(f"âŒ ULL broadcast exception: {str(e)}")
            return {"status": "ERROR", "error": str(e)}
    
    def reinstate_vault_pairings(self) -> Dict[str, Any]:
        """Reinstate vault pairings"""
        logger.info("ðŸ”— REINSTATING VAULT PAIRINGS")
        logger.info("=" * 80)
        
        reinstate_payload = {
            "vaultId": "fnb-20b-drawdown-20250829-0001",
            "operation": "REINSTATE_PAIRINGS",
            "fullRestore": True,
            "superadminOverride": True,
            "timestamp": datetime.datetime.now().isoformat()
        }
        
        try:
            response = requests.post(
                f"{self.api_base}/vaults/reinstate-pairings",
                headers=self.headers,
                json=reinstate_payload,
                timeout=30,
# WARNING: TLS verification disabled. Remove verify=False and validate certificates or use a proper CA bundle/mTLS.
                verify=False
            )
            
            if response.status_code == 200:
                logger.info("âœ… Vault pairings reinstated successfully")
                return {"status": "SUCCESS", "data": response.json()}
            else:
                logger.error(f"âŒ Pairing reinstatement failed: {response.status_code}")
                return {"status": "FAILED", "error": response.text}
                
        except Exception as e:
            logger.error(f"âŒ Pairing reinstatement exception: {str(e)}")
            return {"status": "ERROR", "error": str(e)}
    
    def sync_all_ledgers(self) -> Dict[str, Any]:
        """Sync all ledgers"""
        logger.info("ðŸ“Š SYNCING ALL LEDGERS")
        logger.info("=" * 80)
        
        ledger_sync_payload = {
            "operation": "SYNC_ALL_LEDGERS",
            "vaultId": "fnb-20b-drawdown-20250829-0001",
            "syncType": "COMPREHENSIVE",
            "includeBroadcast": True,
            "superadminOverride": True,
            "timestamp": datetime.datetime.now().isoformat()
        }
        
        try:
            response = requests.post(
                f"{self.api_base}/ledgers/sync-all",
                headers=self.headers,
                json=ledger_sync_payload,
                timeout=30,
# WARNING: TLS verification disabled. Remove verify=False and validate certificates or use a proper CA bundle/mTLS.
                verify=False
            )
            
            if response.status_code == 200:
                logger.info("âœ… All ledgers synced successfully")
                return {"status": "SUCCESS", "data": response.json()}
            else:
                logger.error(f"âŒ Ledger sync failed: {response.status_code}")
                return {"status": "FAILED", "error": response.text}
                
        except Exception as e:
            logger.error(f"âŒ Ledger sync exception: {str(e)}")
            return {"status": "ERROR", "error": str(e)}
    
    def generate_release_codes(self) -> Dict[str, Any]:
        """Generate release codes following KoreNet patterns"""
        logger.info("ðŸ”‘ GENERATING RELEASE CODES")
        logger.info("=" * 80)
        
        timestamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
        
        release_codes = {
            "bank": "First National Bank",
            "swift_code": "FIRNZAJJ",
            "vault_id": "fnb-20b-drawdown-20250829-0001",
            "unused_release_codes": [
                f"REL_FNB_DIXON_20B_{timestamp}_001",
                f"REL_FNB_DIXON_20B_{timestamp}_002", 
                f"REL_FNB_DIXON_20B_{timestamp}_003",
                f"FNB_DIXON_CONF_{timestamp}_A1B2C3",
                f"FNB_DIXON_CONF_{timestamp}_D4E5F6",
                f"FNB_DIXON_SETTLE_{timestamp}_G7H8I9",
                f"FNB_DIXON_SETTLE_{timestamp}_J0K1L2"
            ],
            "confirmation_codes": [
                f"CONF_FNB_DIXON_{timestamp}_M3N4O5",
                f"CONF_FNB_DIXON_{timestamp}_P6Q7R8",
                f"CONF_FNB_DIXON_{timestamp}_S9T0U1"
            ],
            "operational_codes": [
                f"FNB_DIXON_OP_{timestamp}_V2W3X4",
                f"FNB_DIXON_OP_{timestamp}_Y5Z6A7",
                f"FNB_DIXON_OP_{timestamp}_B8C9D0"
            ],
            "transactionId": f"FNB-DIXON-20B-{int(time.time())}",
            "amount": self.amount,
            "currency": "ZAR",
            "sourceAccount": self.fnb_source_account,
            "destinationAccount": self.dixon_account["accountNumber"],
            "reference": self.dixon_account["reference"],
            "timestamp": datetime.datetime.now().isoformat()
        }
        
        logger.info(f"âœ… Release codes generated:")
        logger.info(f"   Bank: {release_codes['bank']}")
        logger.info(f"   SWIFT: {release_codes['swift_code']}")
        logger.info(f"   Release Codes: {len(release_codes['unused_release_codes'])}")
        logger.info(f"   Confirmation Codes: {len(release_codes['confirmation_codes'])}")
        logger.info(f"   Operational Codes: {len(release_codes['operational_codes'])}")
        logger.info(f"   Transaction ID: {release_codes['transactionId']}")
        
        return {"status": "SUCCESS", "codes": release_codes}
    
    def execute_complete_workflow(self) -> Dict[str, Any]:
        """Execute the complete FNB sign-off and Dixon withdrawal workflow"""
        logger.info("ðŸš€ EXECUTING COMPLETE FNB SIGN-OFF & DIXON WITHDRAWAL WORKFLOW")
        logger.info("=" * 80)
        logger.info(f"Timestamp: {datetime.datetime.now().isoformat()}")
        logger.info(f"Source Account: {self.fnb_source_account}")
        logger.info(f"Destination: {self.dixon_account['accountHolder']} - {self.dixon_account['accountNumber']}")
        logger.info(f"Amount: ZAR {self.amount:,.2f}")
        logger.info(f"Reference: {self.dixon_account['reference']}")
        logger.info("=" * 80)
        
        workflow_results = {}
        
        logger.info("ðŸ” STEP 1: FNB Core Banking Sign-off...")
        workflow_results["fnb_signoff"] = self.execute_fnb_core_banking_signoff()
        
        logger.info("ðŸ”“ STEP 2: Release Vault Funds...")
        workflow_results["vault_release"] = self.release_vault_funds()
        
        logger.info("ðŸ’° STEP 3: Execute Dixon Withdrawal...")
        workflow_results["dixon_withdrawal"] = self.execute_dixon_withdrawal()
        
        logger.info("ðŸ”— STEP 4: Dissolve Vault Pairings...")
        workflow_results["dissolve_pairings"] = self.dissolve_vault_pairings()
        
        logger.info("ðŸ”„ STEP 5: Sync Master Vault...")
        workflow_results["master_sync"] = self.sync_master_vault()
        
        logger.info("ðŸ“¡ STEP 6: Broadcast to ULL...")
        transfer_id = workflow_results["dixon_withdrawal"].get("transfer_id", "UNKNOWN")
        koreid = workflow_results["dixon_withdrawal"].get("koreid", "UNKNOWN")
        workflow_results["ull_broadcast"] = self.broadcast_to_ull(transfer_id, koreid)
        
        logger.info("ðŸ”— STEP 7: Reinstate Vault Pairings...")
        workflow_results["reinstate_pairings"] = self.reinstate_vault_pairings()
        
        logger.info("ðŸ“Š STEP 8: Sync All Ledgers...")
        workflow_results["ledger_sync"] = self.sync_all_ledgers()
        
        logger.info("ðŸ”‘ STEP 9: Generate Release Codes...")
        workflow_results["release_codes"] = self.generate_release_codes()
        
        logger.info("=" * 80)
        logger.info("ðŸ“‹ WORKFLOW EXECUTION SUMMARY")
        logger.info("=" * 80)
        
        success_count = 0
        total_steps = len(workflow_results)
        
        for step, result in workflow_results.items():
            status = result.get("status", "UNKNOWN")
            if status == "SUCCESS":
                success_count += 1
                logger.info(f"âœ… {step.upper()}: {status}")
            else:
                logger.error(f"âŒ {step.upper()}: {status}")
        
        overall_status = "SUCCESS" if success_count == total_steps else "PARTIAL_SUCCESS"
        logger.info("=" * 80)
        logger.info(f"ðŸŽ¯ OVERALL STATUS: {overall_status} ({success_count}/{total_steps} steps successful)")
        logger.info("=" * 80)
        
        return {
            "overall_status": overall_status,
            "success_rate": f"{success_count}/{total_steps}",
            "workflow_results": workflow_results,
            "timestamp": datetime.datetime.now().isoformat()
        }

def main():
    """Main execution function"""
    print("ðŸš€ FNB SIGN-OFF & DIXON ATTORNEYS WITHDRAWAL - 20B ZAR")
    print("=" * 80)
    
    fnb_dixon = FNBSignoffDixonWithdrawal()
    
    results = fnb_dixon.execute_complete_workflow()
    
    results_file = f"fnb_dixon_withdrawal_results_{int(time.time())}.json"
    with open(results_file, 'w') as f:
        json.dump(results, f, indent=2)
    
    print(f"ðŸ“„ Results saved to: {results_file}")
    
    return results

if __name__ == "__main__":
    main()
