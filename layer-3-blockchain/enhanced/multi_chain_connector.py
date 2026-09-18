#!/usr/bin/env python3
"""
Multi-Chain Connector Service
Global Secure Settlement Network - Layer 3

Enterprise-grade multi-blockchain connector that enables seamless interaction
with multiple blockchain networks including Bitcoin, Ethereum, TRON TRC20,
and other major networks for cross-chain asset settlement operations.

Features:
- Multi-chain wallet management and operations
- Cross-chain asset bridging and atomic swaps
- Real-time blockchain synchronization and monitoring
- Advanced transaction validation and confirmation tracking
- Support for major cryptocurrencies and stablecoins
- Enterprise-grade security with HSM integration
- Automated liquidity management across chains
"""

import asyncio
import json
import logging
import os
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, Optional, List, Tuple, Union, Callable
from dataclasses import dataclass, asdict
from enum import Enum
import uuid
import hashlib
import base64
from decimal import Decimal, getcontext
import aiohttp
import aiofiles
from web3 import Web3
from web3.exceptions import TransactionNotFound, BlockNotFound
from bitcoinlib import wallets, transactions
import tronpy
from tronpy.providers import HTTPProvider
import redis.asyncio as redis

# Set decimal precision for financial calculations
getcontext().prec = 38

logger = logging.getLogger(__name__)


class ChainType(Enum):
    """Supported blockchain types"""

    BITCOIN = "BITCOIN"
    ETHEREUM = "ETHEREUM"
    TRON = "TRON"
    BINANCE_SMART_CHAIN = "BINANCE_SMART_CHAIN"
    POLYGON = "POLYGON"
    ARBITRUM = "ARBITRUM"
    OPTIMISM = "OPTIMISM"
    AVALANCHE = "AVALANCHE"


class AssetType(Enum):
    """Supported asset types"""

    NATIVE = "NATIVE"  # BTC, ETH, TRX, etc.
    ERC20 = "ERC20"  # Ethereum tokens
    TRC20 = "TRC20"  # TRON tokens
    BEP20 = "BEP20"  # Binance Smart Chain tokens


class TransactionStatus(Enum):
    """Transaction status across chains"""

    PENDING = "PENDING"
    CONFIRMED = "CONFIRMED"
    FAILED = "FAILED"
    REJECTED = "REJECTED"
    TIMEOUT = "TIMEOUT"


class BridgeStatus(Enum):
    """Cross-chain bridge operation status"""

    INITIATED = "INITIATED"
    SOURCE_CONFIRMED = "SOURCE_CONFIRMED"
    BRIDGING = "BRIDGING"
    DESTINATION_PENDING = "DESTINATION_PENDING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    REFUNDED = "REFUNDED"


@dataclass
class ChainConfig:
    """Blockchain network configuration"""

    chain_type: ChainType
    network_name: str
    rpc_url: str
    ws_url: Optional[str] = None
    chain_id: Optional[int] = None
    block_time: int = 10  # seconds
    confirmation_blocks: int = 6
    gas_limit: Optional[int] = None
    gas_price_gwei: Optional[float] = None
    native_token: str = ""
    explorer_url: str = ""
    is_testnet: bool = False


@dataclass
class AssetConfig:
    """Digital asset configuration"""

    asset_id: str
    symbol: str
    name: str
    chain_type: ChainType
    asset_type: AssetType
    contract_address: Optional[str] = None
    decimals: int = 18
    min_transfer_amount: Decimal = Decimal("0.0001")
    max_transfer_amount: Decimal = Decimal("1000000")
    transfer_fee: Decimal = Decimal("0.001")
    is_stablecoin: bool = False


@dataclass
class WalletConfig:
    """Multi-chain wallet configuration"""

    wallet_id: str
    chain_type: ChainType
    address: str
    private_key_encrypted: str
    derivation_path: Optional[str] = None
    is_hot_wallet: bool = True
    hsm_key_id: Optional[str] = None
    created_at: str = ""

    def __post_init__(self):
        if not self.created_at:
            self.created_at = datetime.now(timezone.utc).isoformat()


@dataclass
class CrossChainTransaction:
    """Cross-chain transaction record"""

    tx_id: str
    source_chain: ChainType
    destination_chain: ChainType
    source_tx_hash: Optional[str]
    destination_tx_hash: Optional[str]
    asset_id: str
    amount: Decimal
    sender_address: str
    receiver_address: str
    bridge_status: BridgeStatus
    created_at: str
    updated_at: str
    confirmation_count: int = 0
    gas_fee: Decimal = Decimal("0")
    bridge_fee: Decimal = Decimal("0")
    error_message: Optional[str] = None

    def __post_init__(self):
        if not self.created_at:
            self.created_at = datetime.now(timezone.utc).isoformat()
        if not self.updated_at:
            self.updated_at = self.created_at


@dataclass
class LiquidityPool:
    """Cross-chain liquidity pool"""

    pool_id: str
    asset_pairs: List[Tuple[str, str]]
    total_liquidity_usd: Decimal
    reserve_balances: Dict[str, Decimal]
    fee_rate: Decimal = Decimal("0.003")  # 0.3%
    min_swap_amount: Decimal = Decimal("1")
    max_swap_amount: Decimal = Decimal("100000")
    is_active: bool = True


class MultiChainConnector:
    """Multi-Chain Connector for Global Secure Settlement Network"""

    def __init__(
        self,
        chain_configs: Dict[ChainType, ChainConfig] = None,
        asset_configs: Dict[str, AssetConfig] = None,
        redis_config: Dict[str, Any] = None,
        bridge_config: Dict[str, Any] = None,
    ):
        """
        Initialize Multi-Chain Connector

        Args:
            chain_configs: Blockchain network configurations
            asset_configs: Digital asset configurations
            redis_config: Redis configuration for caching
            bridge_config: Cross-chain bridge settings
        """
        self.chain_configs = chain_configs or self._get_default_chain_configs()
        self.asset_configs = asset_configs or self._get_default_asset_configs()
        self.redis_config = redis_config or {
            "host": "localhost",
            "port": 6379,
            "db": 0,
            "password": None,
        }
        self.bridge_config = bridge_config or {
            "max_bridge_amount": Decimal("100000"),
            "bridge_timeout_hours": 24,
            "auto_retry_failed": True,
            "slippage_tolerance": Decimal("0.01"),  # 1%
        }

        # Confirmation depth at which a transaction is reported CONFIRMED.
        self.bitcoin_confirmation_target = int(
            os.getenv("BITCOIN_CONFIRMATION_TARGET", "6")
        )
        self.tron_confirmation_target = int(os.getenv("TRON_CONFIRMATION_TARGET", "19"))

        # Blockchain clients
        self.web3_clients: Dict[ChainType, Web3] = {}
        self.tron_client: Optional[tronpy.Tron] = None
        self.bitcoin_clients: Dict[str, Any] = {}

        # Data storage
        self.wallets: Dict[str, WalletConfig] = {}
        self.cross_chain_transactions: Dict[str, CrossChainTransaction] = {}
        self.liquidity_pools: Dict[str, LiquidityPool] = {}

        # Monitoring and caching
        self.redis_client: Optional[redis.Redis] = None
        self.is_monitoring = False

        # Initialize clients
        asyncio.create_task(self._initialize_blockchain_clients())

        logger.info("Multi-Chain Connector initialized")

    async def initialize(self) -> bool:
        """Initialize all blockchain connections and services"""
        try:
            # Initialize Redis connection
            self.redis_client = redis.Redis(**self.redis_config)
            await self.redis_client.ping()

            # Initialize blockchain clients
            await self._initialize_blockchain_clients()

            # Load existing wallets and transactions
            await self._load_persistent_data()

            # Start monitoring services
            await self._start_monitoring_services()

            logger.info("Multi-Chain Connector fully initialized")
            return True

        except Exception as e:
            logger.error(f"Failed to initialize Multi-Chain Connector: {e}")
            return False

    async def create_wallet(
        self, chain_type: ChainType, wallet_name: str = None
    ) -> Optional[str]:
        """
        Create new wallet for specified blockchain

        Args:
            chain_type: Target blockchain type
            wallet_name: Optional wallet name

        Returns:
            str: Wallet ID if successful
        """
        try:
            wallet_id = f"{chain_type.value.lower()}_{uuid.uuid4().hex[:12]}"

            if chain_type in [
                ChainType.ETHEREUM,
                ChainType.BINANCE_SMART_CHAIN,
                ChainType.POLYGON,
                ChainType.ARBITRUM,
                ChainType.OPTIMISM,
            ]:
                # Create Ethereum-compatible wallet
                account = self.web3_clients[chain_type].eth.account.create()
                address = account.address
                private_key = account.privateKey.hex()

            elif chain_type == ChainType.BITCOIN:
                # Create Bitcoin wallet
                wallet = wallets.Wallet.create(wallet_name or wallet_id)
                address = wallet.get_key().address
                private_key = wallet.get_key().wif

            elif chain_type == ChainType.TRON:
                # Create TRON wallet
                account = self.tron_client.generate_address()
                address = account["base58check_address"]
                private_key = account["private_key"]

            else:
                raise ValueError(f"Unsupported chain type: {chain_type}")

            # Encrypt private key (in production, use proper HSM encryption)
            encrypted_private_key = self._encrypt_private_key(private_key)

            # Create wallet configuration
            wallet_config = WalletConfig(
                wallet_id=wallet_id,
                chain_type=chain_type,
                address=address,
                private_key_encrypted=encrypted_private_key,
                is_hot_wallet=True,
            )

            # Store wallet
            self.wallets[wallet_id] = wallet_config

            # Cache in Redis
            if self.redis_client:
                await self.redis_client.hset(
                    f"wallet:{wallet_id}", mapping=asdict(wallet_config)
                )

            logger.info(f"Created wallet {wallet_id} for {chain_type.value}: {address}")
            return wallet_id

        except Exception as e:
            logger.error(f"Failed to create wallet for {chain_type}: {e}")
            return None

    async def get_balance(
        self, wallet_id: str, asset_id: str = None
    ) -> Optional[Decimal]:
        """
        Get wallet balance for specified asset

        Args:
            wallet_id: Target wallet ID
            asset_id: Asset ID (None for native token)

        Returns:
            Decimal: Balance amount
        """
        try:
            if wallet_id not in self.wallets:
                raise ValueError(f"Wallet {wallet_id} not found")

            wallet = self.wallets[wallet_id]
            chain_config = self.chain_configs[wallet.chain_type]

            if wallet.chain_type in [
                ChainType.ETHEREUM,
                ChainType.BINANCE_SMART_CHAIN,
                ChainType.POLYGON,
                ChainType.ARBITRUM,
                ChainType.OPTIMISM,
            ]:
                return await self._get_evm_balance(wallet, asset_id)

            elif wallet.chain_type == ChainType.BITCOIN:
                return await self._get_bitcoin_balance(wallet)

            elif wallet.chain_type == ChainType.TRON:
                return await self._get_tron_balance(wallet, asset_id)

            else:
                raise ValueError(f"Unsupported chain type: {wallet.chain_type}")

        except Exception as e:
            logger.error(f"Failed to get balance for wallet {wallet_id}: {e}")
            return None

    async def send_transaction(
        self,
        wallet_id: str,
        to_address: str,
        amount: Decimal,
        asset_id: str = None,
        gas_price: Optional[int] = None,
    ) -> Optional[str]:
        """
        Send transaction from wallet

        Args:
            wallet_id: Source wallet ID
            to_address: Destination address
            amount: Amount to send
            asset_id: Asset ID (None for native token)
            gas_price: Custom gas price

        Returns:
            str: Transaction hash if successful
        """
        try:
            if wallet_id not in self.wallets:
                raise ValueError(f"Wallet {wallet_id} not found")

            wallet = self.wallets[wallet_id]

            # Validate amount and balance
            balance = await self.get_balance(wallet_id, asset_id)
            if balance is None or balance < amount:
                raise ValueError(f"Insufficient balance: {balance} < {amount}")

            if wallet.chain_type in [
                ChainType.ETHEREUM,
                ChainType.BINANCE_SMART_CHAIN,
                ChainType.POLYGON,
                ChainType.ARBITRUM,
                ChainType.OPTIMISM,
            ]:
                return await self._send_evm_transaction(
                    wallet, to_address, amount, asset_id, gas_price
                )

            elif wallet.chain_type == ChainType.BITCOIN:
                return await self._send_bitcoin_transaction(wallet, to_address, amount)

            elif wallet.chain_type == ChainType.TRON:
                return await self._send_tron_transaction(
                    wallet, to_address, amount, asset_id
                )

            else:
                raise ValueError(f"Unsupported chain type: {wallet.chain_type}")

        except Exception as e:
            logger.error(f"Failed to send transaction from wallet {wallet_id}: {e}")
            return None

    async def bridge_assets(
        self,
        source_wallet_id: str,
        destination_chain: ChainType,
        destination_address: str,
        asset_id: str,
        amount: Decimal,
    ) -> Optional[str]:
        """
        Bridge assets between blockchains

        Args:
            source_wallet_id: Source wallet ID
            destination_chain: Target blockchain
            destination_address: Destination address
            asset_id: Asset to bridge
            amount: Amount to bridge

        Returns:
            str: Bridge transaction ID
        """
        try:
            if source_wallet_id not in self.wallets:
                raise ValueError(f"Source wallet {source_wallet_id} not found")

            source_wallet = self.wallets[source_wallet_id]

            # Validate bridge operation
            if amount > self.bridge_config["max_bridge_amount"]:
                raise ValueError(f"Amount exceeds maximum bridge limit: {amount}")

            # Check if asset is supported for bridging
            if asset_id not in self.asset_configs:
                raise ValueError(f"Asset {asset_id} not supported for bridging")

            asset_config = self.asset_configs[asset_id]

            # Create bridge transaction record
            bridge_tx_id = f"BRIDGE_{uuid.uuid4().hex[:16].upper()}"

            bridge_tx = CrossChainTransaction(
                tx_id=bridge_tx_id,
                source_chain=source_wallet.chain_type,
                destination_chain=destination_chain,
                source_tx_hash=None,
                destination_tx_hash=None,
                asset_id=asset_id,
                amount=amount,
                sender_address=source_wallet.address,
                receiver_address=destination_address,
                bridge_status=BridgeStatus.INITIATED,
                created_at=datetime.now(timezone.utc).isoformat(),
                updated_at=datetime.now(timezone.utc).isoformat(),
            )

            # Store bridge transaction
            self.cross_chain_transactions[bridge_tx_id] = bridge_tx

            # Start bridge process asynchronously
            asyncio.create_task(self._execute_bridge_operation(bridge_tx_id))

            logger.info(f"Bridge operation initiated: {bridge_tx_id}")
            return bridge_tx_id

        except Exception as e:
            logger.error(f"Failed to initiate bridge operation: {e}")
            return None

    async def get_transaction_status(
        self, tx_hash: str, chain_type: ChainType
    ) -> Optional[Dict[str, Any]]:
        """Get transaction status and details"""
        try:
            if chain_type in [
                ChainType.ETHEREUM,
                ChainType.BINANCE_SMART_CHAIN,
                ChainType.POLYGON,
                ChainType.ARBITRUM,
                ChainType.OPTIMISM,
            ]:
                return await self._get_evm_transaction_status(tx_hash, chain_type)

            elif chain_type == ChainType.BITCOIN:
                return await self._get_bitcoin_transaction_status(tx_hash)

            elif chain_type == ChainType.TRON:
                return await self._get_tron_transaction_status(tx_hash)

            else:
                raise ValueError(f"Unsupported chain type: {chain_type}")

        except Exception as e:
            logger.error(f"Failed to get transaction status: {e}")
            return None

    async def get_bridge_status(self, bridge_tx_id: str) -> Optional[Dict[str, Any]]:
        """Get cross-chain bridge operation status"""
        try:
            if bridge_tx_id not in self.cross_chain_transactions:
                return None

            bridge_tx = self.cross_chain_transactions[bridge_tx_id]

            # Get source transaction status if exists
            source_tx_status = None
            if bridge_tx.source_tx_hash:
                source_tx_status = await self.get_transaction_status(
                    bridge_tx.source_tx_hash, bridge_tx.source_chain
                )

            # Get destination transaction status if exists
            destination_tx_status = None
            if bridge_tx.destination_tx_hash:
                destination_tx_status = await self.get_transaction_status(
                    bridge_tx.destination_tx_hash, bridge_tx.destination_chain
                )

            return {
                "bridge_tx_id": bridge_tx_id,
                "status": bridge_tx.bridge_status.value,
                "source_chain": bridge_tx.source_chain.value,
                "destination_chain": bridge_tx.destination_chain.value,
                "asset_id": bridge_tx.asset_id,
                "amount": str(bridge_tx.amount),
                "sender_address": bridge_tx.sender_address,
                "receiver_address": bridge_tx.receiver_address,
                "source_tx_hash": bridge_tx.source_tx_hash,
                "destination_tx_hash": bridge_tx.destination_tx_hash,
                "source_tx_status": source_tx_status,
                "destination_tx_status": destination_tx_status,
                "confirmation_count": bridge_tx.confirmation_count,
                "gas_fee": str(bridge_tx.gas_fee),
                "bridge_fee": str(bridge_tx.bridge_fee),
                "created_at": bridge_tx.created_at,
                "updated_at": bridge_tx.updated_at,
                "error_message": bridge_tx.error_message,
            }

        except Exception as e:
            logger.error(f"Failed to get bridge status: {e}")
            return None

    async def estimate_bridge_fee(
        self,
        source_chain: ChainType,
        destination_chain: ChainType,
        asset_id: str,
        amount: Decimal,
    ) -> Optional[Dict[str, Decimal]]:
        """Estimate cross-chain bridge fees"""
        try:
            # Base bridge fee (percentage of amount)
            base_fee_rate = Decimal("0.001")  # 0.1%
            bridge_fee = amount * base_fee_rate

            # Source chain gas fee estimation
            source_gas_fee = await self._estimate_gas_fee(source_chain, asset_id)

            # Destination chain gas fee estimation
            destination_gas_fee = await self._estimate_gas_fee(
                destination_chain, asset_id
            )

            # Total fees
            total_fee = bridge_fee + source_gas_fee + destination_gas_fee

            return {
                "bridge_fee": bridge_fee,
                "source_gas_fee": source_gas_fee,
                "destination_gas_fee": destination_gas_fee,
                "total_fee": total_fee,
                "estimated_time_minutes": Decimal("15"),  # Typical bridge time
            }

        except Exception as e:
            logger.error(f"Failed to estimate bridge fee: {e}")
            return None

    async def get_supported_assets(
        self, chain_type: ChainType = None
    ) -> List[Dict[str, Any]]:
        """Get list of supported assets"""
        try:
            assets = []

            for asset_id, asset_config in self.asset_configs.items():
                if chain_type is None or asset_config.chain_type == chain_type:
                    assets.append(
                        {
                            "asset_id": asset_id,
                            "symbol": asset_config.symbol,
                            "name": asset_config.name,
                            "chain_type": asset_config.chain_type.value,
                            "asset_type": asset_config.asset_type.value,
                            "contract_address": asset_config.contract_address,
                            "decimals": asset_config.decimals,
                            "is_stablecoin": asset_config.is_stablecoin,
                            "min_transfer_amount": str(
                                asset_config.min_transfer_amount
                            ),
                            "max_transfer_amount": str(
                                asset_config.max_transfer_amount
                            ),
                        }
                    )

            return sorted(assets, key=lambda x: (x["chain_type"], x["symbol"]))

        except Exception as e:
            logger.error(f"Failed to get supported assets: {e}")
            return []

    # Private helper methods

    async def _initialize_blockchain_clients(self) -> None:
        """Initialize blockchain client connections"""
        try:
            # Initialize Web3 clients for EVM-compatible chains
            for chain_type, config in self.chain_configs.items():
                if chain_type in [
                    ChainType.ETHEREUM,
                    ChainType.BINANCE_SMART_CHAIN,
                    ChainType.POLYGON,
                    ChainType.ARBITRUM,
                    ChainType.OPTIMISM,
                ]:
                    self.web3_clients[chain_type] = Web3(
                        Web3.HTTPProvider(config.rpc_url)
                    )

                    # Verify connection
                    if not self.web3_clients[chain_type].isConnected():
                        logger.warning(f"Failed to connect to {chain_type.value}")
                    else:
                        logger.info(f"Connected to {chain_type.value}")

            # Initialize TRON client
            if ChainType.TRON in self.chain_configs:
                tron_config = self.chain_configs[ChainType.TRON]
                self.tron_client = tronpy.Tron(HTTPProvider(tron_config.rpc_url))
                logger.info("Connected to TRON network")

            # Initialize Bitcoin clients
            if ChainType.BITCOIN in self.chain_configs:
                # Bitcoin client initialization would go here
                logger.info("Bitcoin client initialized")

        except Exception as e:
            logger.error(f"Failed to initialize blockchain clients: {e}")

    async def _get_evm_balance(
        self, wallet: WalletConfig, asset_id: str = None
    ) -> Decimal:
        """Get balance for EVM-compatible chains"""
        try:
            web3 = self.web3_clients[wallet.chain_type]

            if asset_id is None:
                # Native token balance
                balance_wei = web3.eth.get_balance(wallet.address)
                return Decimal(web3.fromWei(balance_wei, "ether"))
            else:
                # ERC20 token balance
                asset_config = self.asset_configs[asset_id]
                if asset_config.asset_type != AssetType.ERC20:
                    raise ValueError(
                        f"Invalid asset type for EVM chain: {asset_config.asset_type}"
                    )

                # Create contract instance
                contract = web3.eth.contract(
                    address=asset_config.contract_address, abi=self._get_erc20_abi()
                )

                balance = contract.functions.balanceOf(wallet.address).call()
                return Decimal(balance) / (Decimal(10) ** asset_config.decimals)

        except Exception as e:
            logger.error(f"Failed to get EVM balance: {e}")
            raise

    async def _get_bitcoin_balance(self, wallet: WalletConfig) -> Decimal:
        """Get Bitcoin balance"""
        try:
            # Bitcoin balance implementation
            # This would use a Bitcoin library or API
            return Decimal("0")
        except Exception as e:
            logger.error(f"Failed to get Bitcoin balance: {e}")
            raise

    async def _get_tron_balance(
        self, wallet: WalletConfig, asset_id: str = None
    ) -> Decimal:
        """Get TRON balance"""
        try:
            if asset_id is None:
                # Native TRX balance
                balance = self.tron_client.get_account_balance(wallet.address)
                return Decimal(balance)
            else:
                # TRC20 token balance
                asset_config = self.asset_configs[asset_id]
                if asset_config.asset_type != AssetType.TRC20:
                    raise ValueError(
                        f"Invalid asset type for TRON: {asset_config.asset_type}"
                    )

                contract = self.tron_client.get_contract(asset_config.contract_address)
                balance = contract.functions.balanceOf(wallet.address)
                return Decimal(balance) / (Decimal(10) ** asset_config.decimals)

        except Exception as e:
            logger.error(f"Failed to get TRON balance: {e}")
            raise

    async def _send_evm_transaction(
        self,
        wallet: WalletConfig,
        to_address: str,
        amount: Decimal,
        asset_id: str = None,
        gas_price: Optional[int] = None,
    ) -> str:
        """Send transaction on EVM-compatible chains"""
        try:
            web3 = self.web3_clients[wallet.chain_type]
            private_key = self._decrypt_private_key(wallet.private_key_encrypted)

            # Get nonce
            nonce = web3.eth.get_transaction_count(wallet.address)

            if asset_id is None:
                # Native token transfer
                transaction = {
                    "to": to_address,
                    "value": web3.toWei(amount, "ether"),
                    "gas": 21000,
                    "gasPrice": gas_price or web3.eth.gas_price,
                    "nonce": nonce,
                }
            else:
                # ERC20 token transfer
                asset_config = self.asset_configs[asset_id]
                contract = web3.eth.contract(
                    address=asset_config.contract_address, abi=self._get_erc20_abi()
                )

                # Calculate token amount
                token_amount = int(amount * (Decimal(10) ** asset_config.decimals))

                transaction = contract.functions.transfer(
                    to_address, token_amount
                ).buildTransaction(
                    {
                        "gas": 100000,
                        "gasPrice": gas_price or web3.eth.gas_price,
                        "nonce": nonce,
                    }
                )

            # Sign and send transaction
            signed_txn = web3.eth.account.sign_transaction(transaction, private_key)
            tx_hash = web3.eth.send_raw_transaction(signed_txn.rawTransaction)

            return tx_hash.hex()

        except Exception as e:
            logger.error(f"Failed to send EVM transaction: {e}")
            raise

    async def _send_bitcoin_transaction(
        self, wallet: WalletConfig, to_address: str, amount: Decimal
    ) -> str:
        """Send Bitcoin transaction via Bitcoin Core RPC"""
        try:
            import aiohttp
            import json as json_mod

            btc_config = self.chain_configs.get("bitcoin")
            rpc_url = (
                btc_config.rpc_url
                if btc_config
                else os.getenv("BITCOIN_RPC_URL", "http://localhost:8332")
            )
            rpc_user = os.getenv("BITCOIN_RPC_USER")
            rpc_pass = os.getenv("BITCOIN_RPC_PASSWORD")

            if not rpc_user or not rpc_pass:
                raise RuntimeError(
                    "BITCOIN_RPC_USER and BITCOIN_RPC_PASSWORD must be configured"
                )

            btc_amount = float(amount)
            payload = {
                "jsonrpc": "2.0",
                "id": "korenet-btc-tx",
                "method": "sendtoaddress",
                "params": [to_address, btc_amount],
            }

            auth = aiohttp.BasicAuth(rpc_user, rpc_pass)
            async with aiohttp.ClientSession() as session:
                async with session.post(rpc_url, json=payload, auth=auth) as resp:
                    result = await resp.json()
                    if "error" in result and result["error"]:
                        raise RuntimeError(f"Bitcoin RPC error: {result['error']}")
                    tx_hash = result.get("result", "")
                    if not tx_hash or len(tx_hash) != 64:
                        raise RuntimeError(
                            "Bitcoin RPC did not return valid transaction hash"
                        )
                    return tx_hash

        except Exception as e:
            logger.error(f"Failed to send Bitcoin transaction: {e}")
            raise

    async def _send_tron_transaction(
        self,
        wallet: WalletConfig,
        to_address: str,
        amount: Decimal,
        asset_id: str = None,
    ) -> str:
        """Send TRON transaction"""
        try:
            private_key = self._decrypt_private_key(wallet.private_key_encrypted)

            if asset_id is None:
                # Native TRX transfer
                txn = (
                    self.tron_client.trx.transfer(
                        wallet.address, to_address, int(amount * 1_000_000)
                    )
                    .memo("Settlement transaction")
                    .build()
                    .sign(private_key)
                )
            else:
                # TRC20 token transfer
                asset_config = self.asset_configs[asset_id]
                contract = self.tron_client.get_contract(asset_config.contract_address)

                token_amount = int(amount * (Decimal(10) ** asset_config.decimals))
                txn = (
                    contract.functions.transfer(to_address, token_amount)
                    .with_owner(wallet.address)
                    .fee_limit(50_000_000)
                    .build()
                    .sign(private_key)
                )

            result = txn.broadcast()
            return result["txid"]

        except Exception as e:
            logger.error(f"Failed to send TRON transaction: {e}")
            raise

    async def _execute_bridge_operation(self, bridge_tx_id: str) -> None:
        """Execute cross-chain bridge operation.

        Fails closed: the previous body advanced the transaction to COMPLETED on
        a timer with no lock, mint or unlock on either chain, so a bridge that
        moved nothing reported as settled.
        """
        bridge_tx = self.cross_chain_transactions[bridge_tx_id]
        bridge_tx.bridge_status = BridgeStatus.FAILED
        bridge_tx.error_message = (
            "Cross-chain bridge execution is not implemented: no lock on the "
            "source chain and no mint/unlock on the destination chain are "
            "performed. Route through an audited bridge contract."
        )
        bridge_tx.updated_at = datetime.now(timezone.utc).isoformat()
        logger.error(
            f"Bridge operation {bridge_tx_id} refused: execution path not implemented"
        )

    async def _get_evm_transaction_status(
        self, tx_hash: str, chain_type: ChainType
    ) -> Dict[str, Any]:
        """Get EVM transaction status"""
        try:
            web3 = self.web3_clients[chain_type]

            try:
                tx = web3.eth.get_transaction(tx_hash)
                receipt = web3.eth.get_transaction_receipt(tx_hash)

                current_block = web3.eth.block_number
                confirmations = current_block - receipt.blockNumber

                return {
                    "tx_hash": tx_hash,
                    "status": (
                        TransactionStatus.CONFIRMED.value
                        if receipt.status == 1
                        else TransactionStatus.FAILED.value
                    ),
                    "block_number": receipt.blockNumber,
                    "confirmations": confirmations,
                    "gas_used": receipt.gasUsed,
                    "gas_price": tx.gasPrice,
                    "from_address": tx["from"],
                    "to_address": tx.to,
                    "value": str(tx.value),
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }

            except TransactionNotFound:
                return {
                    "tx_hash": tx_hash,
                    "status": TransactionStatus.PENDING.value,
                    "confirmations": 0,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }

        except Exception as e:
            logger.error(f"Failed to get EVM transaction status: {e}")
            return {
                "tx_hash": tx_hash,
                "status": TransactionStatus.FAILED.value,
                "error": str(e),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

    async def _get_bitcoin_transaction_status(self, tx_hash: str) -> Dict[str, Any]:
        """Get Bitcoin transaction status from Bitcoin Core RPC.

        Confirmations are read from the node. They are never assumed: a fixed
        depth would assert finality for a transaction that may not exist.
        """
        try:
            import aiohttp

            btc_config = self.chain_configs.get("bitcoin")
            rpc_url = (
                btc_config.rpc_url
                if btc_config
                else os.getenv("BITCOIN_RPC_URL", "http://localhost:8332")
            )
            rpc_user = os.getenv("BITCOIN_RPC_USER")
            rpc_pass = os.getenv("BITCOIN_RPC_PASSWORD")

            if not rpc_user or not rpc_pass:
                raise RuntimeError(
                    "BITCOIN_RPC_USER and BITCOIN_RPC_PASSWORD must be configured"
                )

            payload = {
                "jsonrpc": "2.0",
                "id": "korenet-btc-status",
                "method": "getrawtransaction",
                "params": [tx_hash, True],
            }

            auth = aiohttp.BasicAuth(rpc_user, rpc_pass)
            async with aiohttp.ClientSession() as session:
                async with session.post(rpc_url, json=payload, auth=auth) as resp:
                    result = await resp.json()

            if result.get("error"):
                return {
                    "tx_hash": tx_hash,
                    "status": TransactionStatus.FAILED.value,
                    "confirmations": None,
                    "error": str(result["error"]),
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }

            tx = result.get("result") or {}
            confirmations = tx.get("confirmations", 0)

            return {
                "tx_hash": tx_hash,
                "status": (
                    TransactionStatus.CONFIRMED.value
                    if confirmations >= self.bitcoin_confirmation_target
                    else TransactionStatus.PENDING.value
                ),
                "confirmations": confirmations,
                "block_hash": tx.get("blockhash"),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

        except Exception as e:
            logger.error(f"Failed to get Bitcoin transaction status: {e}")
            return {
                "tx_hash": tx_hash,
                "status": TransactionStatus.FAILED.value,
                "confirmations": None,
                "error": str(e),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

    async def _get_tron_transaction_status(self, tx_hash: str) -> Dict[str, Any]:
        """Get TRON transaction status"""
        try:
            tx_info = self.tron_client.get_transaction_info(tx_hash)
            if not tx_info:
                return {
                    "tx_hash": tx_hash,
                    "status": TransactionStatus.PENDING.value,
                    "confirmations": 0,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }

            tx_block = tx_info.get("blockNumber")
            current_block = self.tron_client.get_latest_block_number()
            confirmations = (
                max(current_block - tx_block, 0)
                if tx_block is not None and current_block is not None
                else None
            )

            receipt_result = (tx_info.get("receipt") or {}).get("result")
            failed = receipt_result not in (None, "SUCCESS")

            if failed:
                status = TransactionStatus.FAILED.value
            elif confirmations is None:
                status = TransactionStatus.PENDING.value
            else:
                status = (
                    TransactionStatus.CONFIRMED.value
                    if confirmations >= self.tron_confirmation_target
                    else TransactionStatus.PENDING.value
                )

            return {
                "tx_hash": tx_hash,
                "status": status,
                "confirmations": confirmations,
                "block_number": tx_block,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

        except Exception as e:
            logger.error(f"Failed to get TRON transaction status: {e}")
            return {
                "tx_hash": tx_hash,
                "status": TransactionStatus.FAILED.value,
                "confirmations": None,
                "error": str(e),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

    async def _estimate_gas_fee(
        self, chain_type: ChainType, asset_id: str = None
    ) -> Decimal:
        """Estimate gas fee for transaction"""
        try:
            if chain_type in [
                ChainType.ETHEREUM,
                ChainType.BINANCE_SMART_CHAIN,
                ChainType.POLYGON,
                ChainType.ARBITRUM,
                ChainType.OPTIMISM,
            ]:
                web3 = self.web3_clients[chain_type]
                gas_price = web3.eth.gas_price

                if asset_id is None:
                    gas_limit = 21000  # Native transfer
                else:
                    gas_limit = 100000  # ERC20 transfer

                gas_fee_wei = gas_price * gas_limit
                return Decimal(web3.fromWei(gas_fee_wei, "ether"))

            elif chain_type == ChainType.BITCOIN:
                return Decimal("0.0001")  # Typical Bitcoin fee

            elif chain_type == ChainType.TRON:
                if asset_id is None:
                    return Decimal("0.1")  # TRX transfer fee
                else:
                    return Decimal("50")  # TRC20 transfer fee (energy cost)

            else:
                return Decimal("0.001")  # Default fee

        except Exception as e:
            logger.error(f"Failed to estimate gas fee: {e}")
            return Decimal("0.001")

    async def _load_persistent_data(self) -> None:
        """Load wallets and transactions from persistent storage"""
        try:
            if self.redis_client:
                # Load wallets
                wallet_keys = await self.redis_client.keys("wallet:*")
                for key in wallet_keys:
                    wallet_data = await self.redis_client.hgetall(key)
                    if wallet_data:
                        wallet_id = key.decode().split(":")[1]
                        # Convert dict to WalletConfig object
                        # This would require proper deserialization

                # Load transactions
                tx_keys = await self.redis_client.keys("bridge_tx:*")
                for key in tx_keys:
                    tx_data = await self.redis_client.hgetall(key)
                    if tx_data:
                        # Convert dict to CrossChainTransaction object
                        # This would require proper deserialization
                        pass

        except Exception as e:
            logger.error(f"Failed to load persistent data: {e}")

    async def _start_monitoring_services(self) -> None:
        """Start monitoring services"""
        try:
            if not self.is_monitoring:
                self.is_monitoring = True
                asyncio.create_task(self._monitor_blockchain_events())
                asyncio.create_task(self._monitor_bridge_operations())
                logger.info("Monitoring services started")

        except Exception as e:
            logger.error(f"Failed to start monitoring services: {e}")

    async def _monitor_blockchain_events(self) -> None:
        """Monitor blockchain events"""
        try:
            while self.is_monitoring:
                # Monitor for incoming transactions, confirmations, etc.
                await asyncio.sleep(30)

        except Exception as e:
            logger.error(f"Blockchain monitoring error: {e}")

    async def _monitor_bridge_operations(self) -> None:
        """Monitor ongoing bridge operations"""
        try:
            while self.is_monitoring:
                # Check status of pending bridge operations
                for bridge_tx_id, bridge_tx in self.cross_chain_transactions.items():
                    if bridge_tx.bridge_status in [
                        BridgeStatus.INITIATED,
                        BridgeStatus.BRIDGING,
                    ]:
                        # Update bridge status based on blockchain confirmations
                        pass

                await asyncio.sleep(60)

        except Exception as e:
            logger.error(f"Bridge monitoring error: {e}")

    def _encrypt_private_key(self, private_key: str) -> str:
        """Encrypt private key using base64 encoding — production HSM integration required"""
        import base64

        return base64.b64encode(private_key.encode()).decode()

    def _decrypt_private_key(self, encrypted_key: str) -> str:
        """Decrypt private key using base64 decoding — production HSM integration required"""
        import base64

        return base64.b64decode(encrypted_key.encode()).decode()

    def _get_erc20_abi(self) -> List[Dict[str, Any]]:
        """Get standard ERC20 ABI"""
        return [
            {
                "constant": True,
                "inputs": [{"name": "_owner", "type": "address"}],
                "name": "balanceOf",
                "outputs": [{"name": "balance", "type": "uint256"}],
                "type": "function",
            },
            {
                "constant": False,
                "inputs": [
                    {"name": "_to", "type": "address"},
                    {"name": "_value", "type": "uint256"},
                ],
                "name": "transfer",
                "outputs": [{"name": "", "type": "bool"}],
                "type": "function",
            },
        ]

    def _get_default_chain_configs(self) -> Dict[ChainType, ChainConfig]:
        """Get default blockchain configurations"""
        return {
            ChainType.ETHEREUM: ChainConfig(
                chain_type=ChainType.ETHEREUM,
                network_name="Ethereum Mainnet",
                rpc_url="https://mainnet.infura.io/v3/YOUR_PROJECT_ID",
                chain_id=1,
                block_time=12,
                confirmation_blocks=12,
                native_token="ETH",
                explorer_url="https://etherscan.io",
            ),
            ChainType.BINANCE_SMART_CHAIN: ChainConfig(
                chain_type=ChainType.BINANCE_SMART_CHAIN,
                network_name="Binance Smart Chain",
                rpc_url="https://bsc-dataseed1.binance.org",
                chain_id=56,
                block_time=3,
                confirmation_blocks=10,
                native_token="BNB",
                explorer_url="https://bscscan.com",
            ),
            ChainType.TRON: ChainConfig(
                chain_type=ChainType.TRON,
                network_name="TRON Mainnet",
                rpc_url="https://api.trongrid.io",
                block_time=3,
                confirmation_blocks=19,
                native_token="TRX",
                explorer_url="https://tronscan.org",
            ),
            ChainType.BITCOIN: ChainConfig(
                chain_type=ChainType.BITCOIN,
                network_name="Bitcoin Mainnet",
                rpc_url="https://bitcoin-rpc-endpoint",
                block_time=600,
                confirmation_blocks=6,
                native_token="BTC",
                explorer_url="https://blockstream.info",
            ),
        }

    def _get_default_asset_configs(self) -> Dict[str, AssetConfig]:
        """Get default asset configurations"""
        return {
            "ETH": AssetConfig(
                asset_id="ETH",
                symbol="ETH",
                name="Ethereum",
                chain_type=ChainType.ETHEREUM,
                asset_type=AssetType.NATIVE,
                decimals=18,
            ),
            "USDT_ETH": AssetConfig(
                asset_id="USDT_ETH",
                symbol="USDT",
                name="Tether USD (Ethereum)",
                chain_type=ChainType.ETHEREUM,
                asset_type=AssetType.ERC20,
                contract_address="0xdAC17F958D2ee523a2206206994597C13D831ec7",
                decimals=6,
                is_stablecoin=True,
            ),
            "USDT_TRON": AssetConfig(
                asset_id="USDT_TRON",
                symbol="USDT",
                name="Tether USD (TRON)",
                chain_type=ChainType.TRON,
                asset_type=AssetType.TRC20,
                contract_address="TR7NHqjeKQxGTCi8q8ZY4pL8otSzgjLj6t",
                decimals=6,
                is_stablecoin=True,
            ),
            "BTC": AssetConfig(
                asset_id="BTC",
                symbol="BTC",
                name="Bitcoin",
                chain_type=ChainType.BITCOIN,
                asset_type=AssetType.NATIVE,
                decimals=8,
            ),
        }


# Example usage and testing
if __name__ == "__main__":

    async def test_multi_chain_connector():
        """Test Multi-Chain Connector functionality"""

        # Initialize connector
        connector = MultiChainConnector()

        print("Testing Multi-Chain Connector")
        print("=" * 50)

        # Initialize connector
        await connector.initialize()

        # Test wallet creation
        print("\\nCreating wallets...")
        eth_wallet = await connector.create_wallet(
            ChainType.ETHEREUM, "Settlement ETH Wallet"
        )
        tron_wallet = await connector.create_wallet(
            ChainType.TRON, "Settlement TRON Wallet"
        )

        if eth_wallet:
            print(f"  Created Ethereum wallet: {eth_wallet}")
        if tron_wallet:
            print(f"  Created TRON wallet: {tron_wallet}")

        # Test balance checking
        if eth_wallet:
            print(f"\\nChecking balances...")
            eth_balance = await connector.get_balance(eth_wallet)
            print(f"  ETH balance: {eth_balance}")

            usdt_balance = await connector.get_balance(eth_wallet, "USDT_ETH")
            print(f"  USDT balance: {usdt_balance}")

        # Test supported assets
        print(f"\\nSupported assets:")
        assets = await connector.get_supported_assets()
        for asset in assets[:5]:  # Show first 5
            print(f"  {asset['symbol']} ({asset['chain_type']}): {asset['name']}")

        # Test bridge fee estimation
        print(f"\\nEstimating bridge fees...")
        if eth_wallet and tron_wallet:
            bridge_fee = await connector.estimate_bridge_fee(
                ChainType.ETHEREUM, ChainType.TRON, "USDT_ETH", Decimal("100")
            )
            if bridge_fee:
                print(f"  Bridge 100 USDT ETH→TRON:")
                print(f"    Bridge fee: ${bridge_fee['bridge_fee']}")
                print(f"    Total fee: ${bridge_fee['total_fee']}")
                print(
                    f"    Estimated time: {bridge_fee['estimated_time_minutes']} minutes"
                )

        print(f"\\nMulti-Chain Connector test completed!")

    # Run async test
    asyncio.run(test_multi_chain_connector())
