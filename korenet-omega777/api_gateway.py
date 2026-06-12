"""Omega777 API Gateway — Unified API for all Sovereign Monetary services."""

from __future__ import annotations

from decimal import Decimal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from .services.arbitrage_engine import ArbitrageEngine
from .services.corridor_engine import CorridorEngine
from .services.execution_engine import ExecutionEngine, ExecutionOrder
from .services.liquidity_engine import LiquidityEngine
from .services.monetary_controller import MonetaryController
from .services.nav_oracle import NAVOracle, ReserveSnapshot
from .services.routing_engine import SmartRoutingEngine, VenueBook
from .services.sovereign_onboarding import ContractType, SovereignOnboardingEngine
from .services.treasury_engine import TreasuryEngine
from .services.reserve_pool import ReservePool
from .services.capital_engine import CapitalEngine, FeeSource
from .services.risk_controller import RiskController
from .services.global_bloc_expansion import GlobalBlocExpansion, BlocMember
from .services.triangular_arb import TriangularArbitrageEngine
from .services.playbook import ExecutionPlaybook
from .services.order_management import OrderManagementSystem, Strategy
from .services.settlement_tracker import SettlementFinalityTracker
from .services.inventory_manager import ExchangeInventoryManager
from .services.corridor_analytics import CorridorAnalytics
from .services.reserve_feed import ReserveFeed, build_reserve_feed
from .services.websocket_api import register_ws_routes
from .config import Omega777Config

app = FastAPI(
    title="KoreNet Omega777 — Sovereign Monetary Operating System",
    version="7.7.7",
    description="KUSDv2 Sovereign Reserve Unit: NAV Oracle, Monetary Controller, Treasury, Arbitrage, Liquidity, Routing, Execution, Corridors, Sovereign Onboarding",
)

# Initialize services
config = Omega777Config.from_env()
nav_oracle = NAVOracle(staleness_threshold_s=config.monetary.nav_staleness_threshold_s)
monetary_controller = MonetaryController(reserve_ratio_min=config.monetary.reserve_ratio_min)
treasury_engine = TreasuryEngine()
arbitrage_engine = ArbitrageEngine(min_spread_bps=config.monetary.arb_min_spread_bps)
liquidity_engine = LiquidityEngine()
routing_engine = SmartRoutingEngine(max_slippage_bps=config.monetary.max_slippage_bps)
execution_engine = ExecutionEngine(max_order_size_usd=config.monetary.max_order_size_usd)
corridor_engine = CorridorEngine()
sovereign_engine = SovereignOnboardingEngine()
reserve_pool = ReservePool()
capital_engine = CapitalEngine()
risk_controller = RiskController(
    max_slippage_bps=config.monetary.max_slippage_bps,
    max_order_size_usd=config.monetary.max_order_size_usd,
)
global_bloc = GlobalBlocExpansion()
triangular_engine = TriangularArbitrageEngine()
playbook = ExecutionPlaybook()
order_mgmt = OrderManagementSystem()
settlement_tracker = SettlementFinalityTracker()
inventory_mgr = ExchangeInventoryManager()
corridor_analytics = CorridorAnalytics()

# Register WebSocket routes
register_ws_routes(app)

# Reserve feed (live NAV pipeline) — started on app startup when configured
reserve_feed: ReserveFeed | None = build_reserve_feed(nav_oracle)
_reserve_feed_task = None


@app.on_event("startup")
async def _start_reserve_feed():
    global _reserve_feed_task
    if reserve_feed is not None:
        import asyncio

        _reserve_feed_task = asyncio.create_task(reserve_feed.run())


@app.on_event("shutdown")
async def _stop_reserve_feed():
    if reserve_feed is not None:
        reserve_feed.stop()
    if _reserve_feed_task is not None:
        _reserve_feed_task.cancel()


# --- Health ---


@app.get("/health")
async def health():
    return {"status": "operational", "system": "omega777", "version": "7.7.7"}


# --- NAV Oracle ---


class ReserveUpdate(BaseModel):
    fiat_reserves_usd: str
    btc_value_usd: str
    gold_value_usd: str
    bond_value_usd: str
    circulating_supply: str


@app.get("/api/v1/nav")
async def get_nav():
    return nav_oracle.get_nav()


@app.get("/api/v1/nav/feed-status")
async def get_reserve_feed_status():
    if reserve_feed is None:
        return {"configured": False}
    return {"configured": True, **reserve_feed.stats}


@app.post("/api/v1/nav/update")
async def update_nav(data: ReserveUpdate):
    snapshot = ReserveSnapshot(
        fiat_reserves_usd=Decimal(data.fiat_reserves_usd),
        btc_value_usd=Decimal(data.btc_value_usd),
        gold_value_usd=Decimal(data.gold_value_usd),
        bond_value_usd=Decimal(data.bond_value_usd),
        circulating_supply=Decimal(data.circulating_supply),
    )
    nav_oracle.update_reserves(snapshot)
    return nav_oracle.get_nav()


# --- Monetary Controller ---


@app.get("/api/v1/monetary/status")
async def monetary_status():
    return monetary_controller.get_status()


class MintBurnRequest(BaseModel):
    amount: str
    nav: str
    price: str


@app.post("/api/v1/monetary/mint")
async def mint_kusdv2(data: MintBurnRequest):
    event = monetary_controller.mint(Decimal(data.amount), Decimal(data.nav), Decimal(data.price))
    return {"action": event.action, "amount": str(event.amount), "supply": str(monetary_controller.circulating_supply)}


@app.post("/api/v1/monetary/burn")
async def burn_kusdv2(data: MintBurnRequest):
    event = monetary_controller.burn(Decimal(data.amount), Decimal(data.nav), Decimal(data.price))
    return {"action": event.action, "amount": str(event.amount), "supply": str(monetary_controller.circulating_supply)}


# --- Treasury ---


@app.get("/api/v1/treasury/portfolio")
async def get_portfolio():
    return treasury_engine.get_portfolio()


@app.get("/api/v1/treasury/rebalance")
async def check_rebalance():
    orders = treasury_engine.check_rebalance_needed()
    return {"rebalance_needed": len(orders) > 0, "orders": [{"asset": o.asset, "action": o.action, "amount_usd": str(o.amount_usd)} for o in orders]}


# --- Arbitrage ---


@app.get("/api/v1/arbitrage/stats")
async def arb_stats():
    return arbitrage_engine.get_stats()


# --- Liquidity ---


@app.get("/api/v1/liquidity/status")
async def liquidity_status():
    return liquidity_engine.get_status()


# --- Routing ---


class RouteRequest(BaseModel):
    side: str
    size_usd: str
    venues: list[dict]


@app.post("/api/v1/route")
async def compute_route(data: RouteRequest):
    books = [
        VenueBook(
            exchange=v["exchange"],
            best_bid=Decimal(v["best_bid"]),
            best_ask=Decimal(v["best_ask"]),
            bid_depth_usd=Decimal(v["bid_depth_usd"]),
            ask_depth_usd=Decimal(v["ask_depth_usd"]),
            fee_bps=int(v["fee_bps"]),
            latency_ms=int(v["latency_ms"]),
        )
        for v in data.venues
    ]
    plan = routing_engine.compute_route(data.side, Decimal(data.size_usd), books)
    return {
        "side": plan.side,
        "total_size_usd": str(plan.total_size_usd),
        "venue_count": plan.venue_count,
        "split": plan.is_split,
        "legs": [
            {"exchange": leg.exchange, "size_usd": str(leg.size_usd), "slippage_bps": leg.expected_slippage_bps}
            for leg in plan.legs
        ],
    }


# --- Execution ---


class ExecuteRequest(BaseModel):
    exchange: str
    symbol: str
    side: str
    qty: str


@app.post("/api/v1/execute")
async def execute_order(data: ExecuteRequest):
    order = ExecutionOrder(
        exchange=data.exchange,
        symbol=data.symbol,
        side=data.side,
        qty=Decimal(data.qty),
    )
    result = await execution_engine.execute(order)
    return {"success": result.success, "error": result.error, "status": order.status}


@app.get("/api/v1/execution/stats")
async def execution_stats():
    return execution_engine.get_stats()


# --- Corridors ---


@app.get("/api/v1/corridors/status")
async def corridors_status():
    return corridor_engine.get_status()


class ActivateCorridorRequest(BaseModel):
    corridor_id: str
    capital_usd: str


@app.post("/api/v1/corridors/activate")
async def activate_corridor(data: ActivateCorridorRequest):
    corridor_engine.activate_corridor(data.corridor_id, Decimal(data.capital_usd))
    return {"activated": data.corridor_id}


# --- Sovereign Onboarding ---


@app.get("/api/v1/sovereign/status")
async def sovereign_status():
    return sovereign_engine.get_status()


class OnboardRequest(BaseModel):
    participant_id: str
    name: str
    jurisdiction: str
    contract_type: str
    deposit_asset: str


@app.post("/api/v1/sovereign/onboard")
async def onboard_sovereign(data: OnboardRequest):
    p = sovereign_engine.initiate_onboarding(
        participant_id=data.participant_id,
        name=data.name,
        jurisdiction=data.jurisdiction,
        contract_type=ContractType(data.contract_type),
        deposit_asset=data.deposit_asset,
    )
    return {"id": p.id, "status": p.status}


# --- Reserve Pool ---


@app.get("/api/v1/reserve-pool/status")
async def reserve_pool_status():
    return reserve_pool.get_status()


class ReserveDepositRequest(BaseModel):
    asset: str
    amount: str


@app.post("/api/v1/reserve-pool/deposit")
async def reserve_pool_deposit(data: ReserveDepositRequest):
    reserve_pool.deposit(data.asset, Decimal(data.amount))
    return reserve_pool.get_status()


# --- Capital Engine ---


@app.get("/api/v1/capital/status")
async def capital_status():
    return capital_engine.get_status()


class RecordFeeRequest(BaseModel):
    source: str
    amount_usd: str
    exchange: str | None = None


@app.post("/api/v1/capital/record-fee")
async def record_fee(data: RecordFeeRequest):
    capital_engine.record_fee(FeeSource(data.source), Decimal(data.amount_usd), data.exchange)
    return capital_engine.get_status()


@app.post("/api/v1/capital/reinvest")
async def reinvest_capital():
    reinvested, operational = capital_engine.process_reinvestment()
    return {"reinvested_usd": str(reinvested), "operational_usd": str(operational)}


# --- Risk Controller ---


@app.get("/api/v1/risk/status")
async def risk_status():
    return risk_controller.get_status()


# --- Global Bloc Expansion ---


@app.get("/api/v1/blocs/status")
async def blocs_status():
    return global_bloc.get_expansion_status()


class SeedBlocRequest(BaseModel):
    bloc_id: str
    capital_usd: str


@app.post("/api/v1/blocs/seed")
async def seed_bloc(data: SeedBlocRequest):
    global_bloc.seed_bloc(data.bloc_id, Decimal(data.capital_usd))
    return global_bloc.get_expansion_status()


@app.post("/api/v1/blocs/activate/{bloc_id}")
async def activate_bloc(bloc_id: str):
    global_bloc.activate_bloc(bloc_id)
    return {"activated": bloc_id}


# --- Triangular Arbitrage ---


@app.get("/api/v1/triangular/stats")
async def triangular_stats():
    return triangular_engine.get_stats()


# --- Execution Playbook ---


@app.get("/api/v1/playbook/status")
async def playbook_status():
    return playbook.get_status()


class CompleteObjectiveRequest(BaseModel):
    phase_id: int
    objective: str


@app.post("/api/v1/playbook/complete")
async def complete_playbook_objective(data: CompleteObjectiveRequest):
    playbook.complete_objective(data.phase_id, data.objective)
    return playbook.get_status()


# --- System-wide Status ---


@app.get("/api/v1/system/status")
async def system_status():
    """Complete system status across all Omega777 components."""
    return {
        "system": "omega777",
        "version": "7.7.7",
        "halted": risk_controller.is_halted,
        "risk_level": risk_controller.risk_level,
        "nav": nav_oracle.get_nav(),
        "monetary": monetary_controller.get_status(),
        "treasury": treasury_engine.get_portfolio(),
        "arbitrage": arbitrage_engine.get_stats(),
        "triangular": triangular_engine.get_stats(),
        "liquidity": liquidity_engine.get_status(),
        "execution": execution_engine.get_stats(),
        "corridors": corridor_engine.get_status(),
        "sovereign": sovereign_engine.get_status(),
        "reserve_pool": reserve_pool.get_status(),
        "capital": capital_engine.get_status(),
        "blocs": global_bloc.get_expansion_status(),
        "playbook": playbook.get_status(),
        "orders": order_mgmt.get_stats(),
        "settlements": settlement_tracker.get_stats(),
        "inventory": inventory_mgr.get_inventory_snapshot(),
        "corridor_analytics": corridor_analytics.get_all_metrics(),
    }


# --- Order Management ---


@app.get("/api/v1/orders/stats")
async def orders_stats():
    return order_mgmt.get_stats()


@app.get("/api/v1/orders/open")
async def open_orders(exchange: str | None = None):
    orders = order_mgmt.get_open_orders(exchange=exchange)
    return {"count": len(orders), "orders": [
        {"id": o.order_id, "exchange": o.exchange, "symbol": o.symbol, "side": o.side,
         "qty": str(o.qty), "price": str(o.price), "state": o.state, "strategy": o.strategy,
         "fill_pct": str(o.fill_pct)}
        for o in orders
    ]}


@app.post("/api/v1/orders/expire-stale")
async def expire_stale_orders():
    expired = order_mgmt.expire_stale()
    return {"expired": expired}


# --- Settlement Tracker ---


@app.get("/api/v1/settlements/stats")
async def settlements_stats():
    return settlement_tracker.get_stats()


@app.get("/api/v1/settlements/pending")
async def pending_settlements():
    pending = settlement_tracker.get_pending()
    return {"count": len(pending), "settlements": [
        {"id": s.settlement_id, "transfer_id": s.transfer_id, "amount_usd": str(s.amount_usd),
         "state": s.state, "confirmations": s.confirmations, "confirmation_pct": s.confirmation_pct}
        for s in pending
    ]}


# --- Inventory ---


@app.get("/api/v1/inventory/snapshot")
async def inventory_snapshot():
    return inventory_mgr.get_inventory_snapshot()


@app.get("/api/v1/inventory/rebalance/{asset}")
async def inventory_rebalance(asset: str):
    signals = inventory_mgr.check_rebalance(asset)
    return {"asset": asset, "signals": [
        {"from": s.from_exchange, "to": s.to_exchange, "amount": str(s.amount), "reason": s.reason}
        for s in signals
    ]}


# --- Corridor Analytics ---


@app.get("/api/v1/corridors/analytics")
async def corridor_analytics_all():
    return corridor_analytics.get_all_metrics()
