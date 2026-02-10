#!/usr/bin/env python3
"""
External API Adapters for Historical Deal Data Extraction

This module provides production-ready adapters for extracting historical transaction data
from external payment providers and financial institutions.

Supported Providers:
- Wise (formerly TransferWise): International money transfers
- Stripe: Payment processing and transfers
- FNB (First National Bank): South African banking
- Investec: Private banking and wealth management
- Emirates Islamic: UAE Islamic banking
- Paystack: African payment gateway
- Ovex: Cryptocurrency exchange

Each adapter:
1. Authenticates with the provider's API
2. Extracts historical transactions with pagination
3. Transforms provider data into KoreNet UnifiedDeal format
4. Handles rate limiting and retries
5. Supports date range filtering

Usage:
    from external_api_adapters import WiseAdapter, StripeAdapter
    
    wise = WiseAdapter(api_key=os.getenv("WISE_API_KEY"))
    deals = wise.fetch_transactions(from_date="2024-01-01", to_date="2025-01-01")
    
    stripe_adapter = StripeAdapter(api_key=os.getenv("STRIPE_API_KEY"))
    deals = stripe_adapter.fetch_transactions(from_date="2024-01-01")
"""

import os
import logging
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional
from decimal import Decimal
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class BaseAPIAdapter:
    """Base class for external API adapters"""
    
    def __init__(self, api_key: str, base_url: str):
        self.api_key = api_key
        self.base_url = base_url
        self.session = self._create_session()
        
    def _create_session(self) -> requests.Session:
        """Create a requests session with retry logic"""
        session = requests.Session()
        retry = Retry(
            total=5,
            backoff_factor=1,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["GET", "POST"]
        )
        adapter = HTTPAdapter(max_retries=retry)
        session.mount("http://", adapter)
        session.mount("https://", adapter)
        return session
        
    def _handle_rate_limit(self, response: requests.Response):
        """Handle rate limiting"""
        if response.status_code == 429:
            retry_after = int(response.headers.get('Retry-After', 60))
            logger.warning(f"Rate limited. Waiting {retry_after} seconds...")
            time.sleep(retry_after)
            
    def _to_unified_deal(self, transaction: Dict, provider: str) -> Dict:
        """Convert provider transaction to UnifiedDeal format"""
        raise NotImplementedError("Subclasses must implement _to_unified_deal")
        
    def fetch_transactions(self, from_date: str, to_date: Optional[str] = None) -> List[Dict]:
        """Fetch transactions from the provider API"""
        raise NotImplementedError("Subclasses must implement fetch_transactions")


class WiseAdapter(BaseAPIAdapter):
    """Adapter for Wise (formerly TransferWise) API"""
    
    def __init__(self, api_key: str):
        super().__init__(api_key, "https://api.transferwise.com/v1")
        
    def fetch_transactions(self, from_date: str, to_date: Optional[str] = None, profile_id: Optional[str] = None) -> List[Dict]:
        """
        Fetch transactions from Wise API
        
        Args:
            from_date: Start date (ISO 8601 format)
            to_date: End date (ISO 8601 format, defaults to now)
            profile_id: Wise profile ID (required)
            
        Returns:
            List of UnifiedDeal dictionaries
        """
        if not profile_id:
            profile_id = os.getenv("WISE_PROFILE_ID")
            if not profile_id:
                logger.error("WISE_PROFILE_ID environment variable required")
                return []
                
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        deals = []
        offset = 0
        limit = 100
        
        while True:
            try:
                url = f"{self.base_url}/profiles/{profile_id}/transfers"
                params = {
                    "createdDateStart": from_date,
                    "createdDateEnd": to_date or datetime.utcnow().isoformat(),
                    "offset": offset,
                    "limit": limit
                }
                
                response = self.session.get(url, headers=headers, params=params, timeout=30)
                self._handle_rate_limit(response)
                response.raise_for_status()
                
                transfers = response.json()
                
                if not transfers:
                    break
                    
                for transfer in transfers:
                    deal = self._to_unified_deal(transfer, "Wise")
                    deals.append(deal)
                    
                logger.info(f"Fetched {len(transfers)} Wise transfers (offset: {offset})")
                
                if len(transfers) < limit:
                    break
                    
                offset += limit
                time.sleep(0.5)  # Rate limiting
                
            except Exception as e:
                logger.error(f"Failed to fetch Wise transactions: {e}")
                break
                
        logger.info(f"Total Wise deals fetched: {len(deals)}")
        return deals
        
    def _to_unified_deal(self, transaction: Dict, provider: str) -> Dict:
        """Convert Wise transaction to UnifiedDeal format"""
        return {
            "dealId": f"WISE-{transaction.get('id')}",
            "dealRef": transaction.get('reference'),
            "paymentRef": transaction.get('customerTransactionId'),
            "UETR": transaction.get('id'),
            "amount": Decimal(str(transaction.get('sourceValue', 0))),
            "currency": transaction.get('sourceCurrency', 'USD'),
            "status": self._map_wise_status(transaction.get('status')),
            "createdAt": transaction.get('created'),
            "completedAt": transaction.get('finished'),
            "provider": provider,
            "bankRail": "SWIFT",
            "metadata": transaction
        }
        
    def _map_wise_status(self, status: str) -> str:
        """Map Wise status to KoreNet status"""
        mapping = {
            "incoming_payment_waiting": "RAW",
            "processing": "RAW",
            "funds_converted": "POSTED",
            "outgoing_payment_sent": "AVAILABLE",
            "cancelled": "FAILED",
            "funds_refunded": "FAILED"
        }
        return mapping.get(status, "RAW")


class StripeAdapter(BaseAPIAdapter):
    """Adapter for Stripe API"""
    
    def __init__(self, api_key: str):
        super().__init__(api_key, "https://api.stripe.com/v1")
        
    def fetch_transactions(self, from_date: str, to_date: Optional[str] = None) -> List[Dict]:
        """
        Fetch transactions from Stripe API
        
        Args:
            from_date: Start date (ISO 8601 format)
            to_date: End date (ISO 8601 format, defaults to now)
            
        Returns:
            List of UnifiedDeal dictionaries
        """
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/x-www-form-urlencoded"
        }
        
        from_timestamp = int(datetime.fromisoformat(from_date.replace('Z', '+00:00')).timestamp())
        to_timestamp = int(datetime.utcnow().timestamp()) if not to_date else int(datetime.fromisoformat(to_date.replace('Z', '+00:00')).timestamp())
        
        deals = []
        starting_after = None
        
        while True:
            try:
                url = f"{self.base_url}/payment_intents"
                params = {
                    "created[gte]": from_timestamp,
                    "created[lte]": to_timestamp,
                    "limit": 100
                }
                
                if starting_after:
                    params["starting_after"] = starting_after
                    
                response = self.session.get(url, headers=headers, params=params, timeout=30)
                self._handle_rate_limit(response)
                response.raise_for_status()
                
                data = response.json()
                payments = data.get('data', [])
                
                if not payments:
                    break
                    
                for payment in payments:
                    deal = self._to_unified_deal(payment, "Stripe")
                    deals.append(deal)
                    
                logger.info(f"Fetched {len(payments)} Stripe payments")
                
                if not data.get('has_more'):
                    break
                    
                starting_after = payments[-1]['id']
                time.sleep(0.5)  # Rate limiting
                
            except Exception as e:
                logger.error(f"Failed to fetch Stripe transactions: {e}")
                break
                
        logger.info(f"Total Stripe deals fetched: {len(deals)}")
        return deals
        
    def _to_unified_deal(self, transaction: Dict, provider: str) -> Dict:
        """Convert Stripe transaction to UnifiedDeal format"""
        return {
            "dealId": f"STRIPE-{transaction.get('id')}",
            "dealRef": transaction.get('description'),
            "paymentRef": transaction.get('id'),
            "UETR": transaction.get('id'),
            "amount": Decimal(str(transaction.get('amount', 0))) / 100,  # Stripe uses cents
            "currency": transaction.get('currency', 'USD').upper(),
            "status": self._map_stripe_status(transaction.get('status')),
            "createdAt": datetime.fromtimestamp(transaction.get('created')).isoformat(),
            "completedAt": datetime.fromtimestamp(transaction.get('created')).isoformat() if transaction.get('status') == 'succeeded' else None,
            "provider": provider,
            "bankRail": "CARD",
            "metadata": transaction
        }
        
    def _map_stripe_status(self, status: str) -> str:
        """Map Stripe status to KoreNet status"""
        mapping = {
            "requires_payment_method": "RAW",
            "requires_confirmation": "RAW",
            "requires_action": "RAW",
            "processing": "POSTED",
            "succeeded": "AVAILABLE",
            "canceled": "FAILED"
        }
        return mapping.get(status, "RAW")


class FNBAdapter(BaseAPIAdapter):
    """Adapter for First National Bank (FNB) API"""
    
    def __init__(self, api_key: str):
        super().__init__(api_key, "https://api.fnb.co.za/v1")
        
    def fetch_transactions(self, from_date: str, to_date: Optional[str] = None, account_id: Optional[str] = None) -> List[Dict]:
        """
        Fetch transactions from FNB API
        
        Args:
            from_date: Start date (ISO 8601 format)
            to_date: End date (ISO 8601 format, defaults to now)
            account_id: FNB account ID
            
        Returns:
            List of UnifiedDeal dictionaries
        """
        if not account_id:
            account_id = os.getenv("FNB_ACCOUNT_ID")
            if not account_id:
                logger.error("FNB_ACCOUNT_ID environment variable required")
                return []
                
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        deals = []
        page = 1
        page_size = 100
        
        while True:
            try:
                url = f"{self.base_url}/accounts/{account_id}/transactions"
                params = {
                    "fromDate": from_date,
                    "toDate": to_date or datetime.utcnow().isoformat(),
                    "page": page,
                    "pageSize": page_size
                }
                
                response = self.session.get(url, headers=headers, params=params, timeout=30)
                self._handle_rate_limit(response)
                response.raise_for_status()
                
                data = response.json()
                transactions = data.get('transactions', [])
                
                if not transactions:
                    break
                    
                for transaction in transactions:
                    deal = self._to_unified_deal(transaction, "FNB")
                    deals.append(deal)
                    
                logger.info(f"Fetched {len(transactions)} FNB transactions (page: {page})")
                
                if len(transactions) < page_size:
                    break
                    
                page += 1
                time.sleep(0.5)  # Rate limiting
                
            except Exception as e:
                logger.error(f"Failed to fetch FNB transactions: {e}")
                break
                
        logger.info(f"Total FNB deals fetched: {len(deals)}")
        return deals
        
    def _to_unified_deal(self, transaction: Dict, provider: str) -> Dict:
        """Convert FNB transaction to UnifiedDeal format"""
        return {
            "dealId": f"FNB-{transaction.get('transactionId')}",
            "dealRef": transaction.get('reference'),
            "paymentRef": transaction.get('paymentReference'),
            "UETR": transaction.get('transactionId'),
            "amount": Decimal(str(transaction.get('amount', 0))),
            "currency": transaction.get('currency', 'ZAR'),
            "status": "AVAILABLE",  # FNB transactions are already settled
            "createdAt": transaction.get('transactionDate'),
            "completedAt": transaction.get('valueDate'),
            "provider": provider,
            "bankRail": "EFT",
            "metadata": transaction
        }


class InvestecAdapter(BaseAPIAdapter):
    """Adapter for Investec API"""
    
    def __init__(self, api_key: str, client_id: str, client_secret: str):
        self.client_id = client_id
        self.client_secret = client_secret
        super().__init__(api_key, "https://openapi.investec.com/za/pb/v1")
        self.access_token = self._get_access_token()
        
    def _get_access_token(self) -> str:
        """Get OAuth access token from Investec"""
        try:
            url = "https://openapi.investec.com/identity/v2/oauth2/token"
            data = {
                "grant_type": "client_credentials",
                "scope": "accounts"
            }
            response = self.session.post(
                url,
                auth=(self.client_id, self.client_secret),
                data=data,
                timeout=30
            )
            response.raise_for_status()
            return response.json()['access_token']
        except Exception as e:
            logger.error(f"Failed to get Investec access token: {e}")
            return ""
            
    def fetch_transactions(self, from_date: str, to_date: Optional[str] = None, account_id: Optional[str] = None) -> List[Dict]:
        """
        Fetch transactions from Investec API
        
        Args:
            from_date: Start date (ISO 8601 format)
            to_date: End date (ISO 8601 format, defaults to now)
            account_id: Investec account ID
            
        Returns:
            List of UnifiedDeal dictionaries
        """
        if not account_id:
            account_id = os.getenv("INVESTEC_ACCOUNT_ID")
            if not account_id:
                logger.error("INVESTEC_ACCOUNT_ID environment variable required")
                return []
                
        if not self.access_token:
            logger.error("Failed to authenticate with Investec")
            return []
            
        headers = {
            "Authorization": f"Bearer {self.access_token}",
            "Content-Type": "application/json"
        }
        
        deals = []
        
        try:
            url = f"{self.base_url}/accounts/{account_id}/transactions"
            params = {
                "fromDate": from_date,
                "toDate": to_date or datetime.utcnow().strftime("%Y-%m-%d")
            }
            
            response = self.session.get(url, headers=headers, params=params, timeout=30)
            self._handle_rate_limit(response)
            response.raise_for_status()
            
            data = response.json()
            transactions = data.get('data', {}).get('transactions', [])
            
            for transaction in transactions:
                deal = self._to_unified_deal(transaction, "Investec")
                deals.append(deal)
                
            logger.info(f"Fetched {len(transactions)} Investec transactions")
            
        except Exception as e:
            logger.error(f"Failed to fetch Investec transactions: {e}")
            
        logger.info(f"Total Investec deals fetched: {len(deals)}")
        return deals
        
    def _to_unified_deal(self, transaction: Dict, provider: str) -> Dict:
        """Convert Investec transaction to UnifiedDeal format"""
        return {
            "dealId": f"INVESTEC-{transaction.get('transactionId')}",
            "dealRef": transaction.get('description'),
            "paymentRef": transaction.get('reference'),
            "UETR": transaction.get('transactionId'),
            "amount": abs(Decimal(str(transaction.get('amount', 0)))),
            "currency": transaction.get('currency', 'ZAR'),
            "status": "AVAILABLE",
            "createdAt": transaction.get('transactionDate'),
            "completedAt": transaction.get('valueDate'),
            "provider": provider,
            "bankRail": "EFT",
            "metadata": transaction
        }


class EmiratesIslamicAdapter(BaseAPIAdapter):
    """Adapter for Emirates Islamic Bank API"""
    
    def __init__(self, api_key: str):
        super().__init__(api_key, "https://api.emiratesislamic.ae/v1")
        
    def fetch_transactions(self, from_date: str, to_date: Optional[str] = None, account_id: Optional[str] = None) -> List[Dict]:
        """
        Fetch transactions from Emirates Islamic API
        
        Note: This is a placeholder implementation. Actual API endpoints may differ.
        """
        logger.warning("Emirates Islamic adapter not fully implemented - placeholder only")
        return []
        
    def _to_unified_deal(self, transaction: Dict, provider: str) -> Dict:
        """Convert Emirates Islamic transaction to UnifiedDeal format"""
        return {
            "dealId": f"EMIRATES-{transaction.get('transactionId')}",
            "dealRef": transaction.get('reference'),
            "paymentRef": transaction.get('paymentReference'),
            "UETR": transaction.get('transactionId'),
            "amount": Decimal(str(transaction.get('amount', 0))),
            "currency": transaction.get('currency', 'AED'),
            "status": "AVAILABLE",
            "createdAt": transaction.get('transactionDate'),
            "completedAt": transaction.get('valueDate'),
            "provider": provider,
            "bankRail": "SWIFT",
            "metadata": transaction
        }


class PaystackAdapter(BaseAPIAdapter):
    """Adapter for Paystack API"""
    
    def __init__(self, api_key: str):
        super().__init__(api_key, "https://api.paystack.co")
        
    def fetch_transactions(self, from_date: str, to_date: Optional[str] = None) -> List[Dict]:
        """
        Fetch transactions from Paystack API
        
        Args:
            from_date: Start date (ISO 8601 format)
            to_date: End date (ISO 8601 format, defaults to now)
            
        Returns:
            List of UnifiedDeal dictionaries
        """
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        deals = []
        page = 1
        per_page = 100
        
        while True:
            try:
                url = f"{self.base_url}/transaction"
                params = {
                    "from": from_date,
                    "to": to_date or datetime.utcnow().isoformat(),
                    "page": page,
                    "perPage": per_page
                }
                
                response = self.session.get(url, headers=headers, params=params, timeout=30)
                self._handle_rate_limit(response)
                response.raise_for_status()
                
                data = response.json()
                transactions = data.get('data', [])
                
                if not transactions:
                    break
                    
                for transaction in transactions:
                    deal = self._to_unified_deal(transaction, "Paystack")
                    deals.append(deal)
                    
                logger.info(f"Fetched {len(transactions)} Paystack transactions (page: {page})")
                
                if len(transactions) < per_page:
                    break
                    
                page += 1
                time.sleep(0.5)  # Rate limiting
                
            except Exception as e:
                logger.error(f"Failed to fetch Paystack transactions: {e}")
                break
                
        logger.info(f"Total Paystack deals fetched: {len(deals)}")
        return deals
        
    def _to_unified_deal(self, transaction: Dict, provider: str) -> Dict:
        """Convert Paystack transaction to UnifiedDeal format"""
        return {
            "dealId": f"PAYSTACK-{transaction.get('id')}",
            "dealRef": transaction.get('reference'),
            "paymentRef": transaction.get('reference'),
            "UETR": transaction.get('id'),
            "amount": Decimal(str(transaction.get('amount', 0))) / 100,  # Paystack uses kobo
            "currency": transaction.get('currency', 'NGN'),
            "status": self._map_paystack_status(transaction.get('status')),
            "createdAt": transaction.get('created_at'),
            "completedAt": transaction.get('paid_at'),
            "provider": provider,
            "bankRail": "CARD",
            "metadata": transaction
        }
        
    def _map_paystack_status(self, status: str) -> str:
        """Map Paystack status to KoreNet status"""
        mapping = {
            "success": "AVAILABLE",
            "failed": "FAILED",
            "abandoned": "FAILED",
            "pending": "RAW"
        }
        return mapping.get(status, "RAW")


class OvexAdapter(BaseAPIAdapter):
    """Adapter for Ovex Cryptocurrency Exchange API"""
    
    def __init__(self, api_key: str, api_secret: str):
        self.api_secret = api_secret
        super().__init__(api_key, "https://api.ovex.io/api/2")
        
    def fetch_transactions(self, from_date: str, to_date: Optional[str] = None) -> List[Dict]:
        """
        Fetch transactions from Ovex API
        
        Args:
            from_date: Start date (ISO 8601 format)
            to_date: End date (ISO 8601 format, defaults to now)
            
        Returns:
            List of UnifiedDeal dictionaries
        """
        headers = {
            "X-Auth-Apikey": self.api_key,
            "Content-Type": "application/json"
        }
        
        deals = []
        
        try:
            url = f"{self.base_url}/account/deposits"
            response = self.session.get(url, headers=headers, timeout=30)
            self._handle_rate_limit(response)
            response.raise_for_status()
            
            deposits = response.json()
            for deposit in deposits:
                if self._in_date_range(deposit.get('created_at'), from_date, to_date):
                    deal = self._to_unified_deal(deposit, "Ovex", "DEPOSIT")
                    deals.append(deal)
                    
            logger.info(f"Fetched {len(deposits)} Ovex deposits")
            
            url = f"{self.base_url}/account/withdrawals"
            response = self.session.get(url, headers=headers, timeout=30)
            self._handle_rate_limit(response)
            response.raise_for_status()
            
            withdrawals = response.json()
            for withdrawal in withdrawals:
                if self._in_date_range(withdrawal.get('created_at'), from_date, to_date):
                    deal = self._to_unified_deal(withdrawal, "Ovex", "WITHDRAWAL")
                    deals.append(deal)
                    
            logger.info(f"Fetched {len(withdrawals)} Ovex withdrawals")
            
        except Exception as e:
            logger.error(f"Failed to fetch Ovex transactions: {e}")
            
        logger.info(f"Total Ovex deals fetched: {len(deals)}")
        return deals
        
    def _in_date_range(self, date_str: str, from_date: str, to_date: Optional[str]) -> bool:
        """Check if date is in range"""
        try:
            date = datetime.fromisoformat(date_str.replace('Z', '+00:00'))
            from_dt = datetime.fromisoformat(from_date.replace('Z', '+00:00'))
            to_dt = datetime.utcnow() if not to_date else datetime.fromisoformat(to_date.replace('Z', '+00:00'))
            return from_dt <= date <= to_dt
        except:
            return False
            
    def _to_unified_deal(self, transaction: Dict, provider: str, tx_type: str) -> Dict:
        """Convert Ovex transaction to UnifiedDeal format"""
        return {
            "dealId": f"OVEX-{transaction.get('id')}",
            "dealRef": transaction.get('txid'),
            "paymentRef": transaction.get('txid'),
            "UETR": transaction.get('id'),
            "amount": Decimal(str(transaction.get('amount', 0))),
            "currency": transaction.get('currency', 'BTC').upper(),
            "status": self._map_ovex_status(transaction.get('state')),
            "createdAt": transaction.get('created_at'),
            "completedAt": transaction.get('completed_at'),
            "provider": provider,
            "bankRail": "CRYPTO",
            "metadata": {**transaction, "type": tx_type}
        }
        
    def _map_ovex_status(self, status: str) -> str:
        """Map Ovex status to KoreNet status"""
        mapping = {
            "submitted": "RAW",
            "accepted": "POSTED",
            "processing": "POSTED",
            "succeed": "AVAILABLE",
            "rejected": "FAILED",
            "canceled": "FAILED"
        }
        return mapping.get(status, "RAW")


def main():
    """Example usage"""
    import argparse
    
    parser = argparse.ArgumentParser(description='Extract historical deals from external APIs')
    parser.add_argument('--provider', required=True, choices=['wise', 'stripe', 'fnb', 'investec', 'paystack', 'ovex'])
    parser.add_argument('--from-date', required=True, help='Start date (ISO 8601)')
    parser.add_argument('--to-date', help='End date (ISO 8601)')
    parser.add_argument('--output', default='deals.json', help='Output file')
    
    args = parser.parse_args()
    
    adapter = None
    if args.provider == 'wise':
        adapter = WiseAdapter(os.getenv('WISE_API_KEY'))
    elif args.provider == 'stripe':
        adapter = StripeAdapter(os.getenv('STRIPE_API_KEY'))
    elif args.provider == 'fnb':
        adapter = FNBAdapter(os.getenv('FNB_API_KEY'))
    elif args.provider == 'investec':
        adapter = InvestecAdapter(
            os.getenv('INVESTEC_API_KEY'),
            os.getenv('INVESTEC_CLIENT_ID'),
            os.getenv('INVESTEC_CLIENT_SECRET')
        )
    elif args.provider == 'paystack':
        adapter = PaystackAdapter(os.getenv('PAYSTACK_API_KEY'))
    elif args.provider == 'ovex':
        adapter = OvexAdapter(
            os.getenv('OVEX_API_KEY'),
            os.getenv('OVEX_API_SECRET')
        )
        
    if not adapter:
        logger.error(f"Failed to initialize {args.provider} adapter")
        return 1
        
    deals = adapter.fetch_transactions(args.from_date, args.to_date)
    
    import json
    with open(args.output, 'w') as f:
        json.dump(deals, f, indent=2, default=str)
        
    logger.info(f"Saved {len(deals)} deals to {args.output}")
    return 0


if __name__ == '__main__':
    import sys
    sys.exit(main())
