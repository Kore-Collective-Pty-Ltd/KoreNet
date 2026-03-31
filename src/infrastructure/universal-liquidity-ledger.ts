/**
 * Universal Liquidity Ledger (U.L.L.) System
 * 
 * The U.L.L. aggregates liquidity across four tiers: Sovereign/Central Bank Ledgers,
 * Traditional Banking Systems, Digital Asset Pools, and RWA Tokenization Platforms.
 * It provides optimal routing for settlements using the Hummingbird Aidatalogic algorithm.
 */

import { v4 as uuidv4 } from 'uuid';
import {
  LiquidityTier,
  LiquidityPool,
  LiquidityNode,
  Asset,
  AssetType,
  KoreID,
  UFGPassport,
  SettlementRoute,
  Fee,
  ComplianceLevel,
  APIResponse,
  GeographicCoordinate
} from '@types/index';

// =============================================================================
// INTERFACES AND TYPES
// =============================================================================

export interface ULLConfig {
  maxRouteDepth: number;
  maxRouteTime: number; // milliseconds
  maxSlippage: number; // percentage
  defaultReserveRatio: number;
  rebalanceThreshold: number;
  emergencyMode: boolean;
}

export interface RoutingRequest {
  sourceAsset: Asset;
  targetAsset: Asset;
  amount: string;
  maxHops: number;
  priorityFactors: {
    cost: number;     // 0-1 weight
    time: number;     // 0-1 weight
    reliability: number; // 0-1 weight
    compliance: number;  // 0-1 weight
  };
  constraints: {
    excludedNodes?: string[];
    requiredCompliance?: ComplianceLevel;
    maxFee?: string;
    maxTime?: number;
  };
  fundSource?: InfinityFundSource;
}

/**
 * Infinity fund source configuration.
 * When present, routes are weighted to prefer nodes backed by Infinity funds.
 */
export interface InfinityFundSource {
  enabled: boolean;
  infinityAccountId: string;
  treasuryAccountId: string;
  availableBalance: string;
  approvedSenderBanks: string[];
  nostroMappings: Record<string, string>;
}

/**
 * Approved sender banks for Infinity fund-sourced payments.
 */
export const APPROVED_INFINITY_SENDER_BANKS = [
  'ABN_AMRO',
  'ING',
  'WELLS_FARGO',
  'STANDARD_BANK',
  'WISE',
  'CAPITEC_BIZ_OPS'
] as const;

/**
 * Nostro account mappings for approved sender banks.
 */
export const INFINITY_NOSTRO_MAPPINGS: Record<string, string> = {
  ABN_AMRO: 'ABN-NOSTRO-EUR',
  ING: 'ING-NOSTRO-EUR',
  WELLS_FARGO: 'WFC-NOSTRO-USD',
  STANDARD_BANK: 'STD-NOSTRO-ZAR',
  WISE: 'WISE-TREASURY-MULTI',
  CAPITEC_BIZ_OPS: 'CAPITEC-BIZ-OPS-TREASURY-ZAR'
};

/**
 * Treasury account mappings for approved sender banks.
 */
export const INFINITY_TREASURY_MAPPINGS: Record<string, string> = {
  ABN_AMRO: 'ABN-TREASURY-EUR',
  ING: 'ING-TREASURY-EUR',
  WELLS_FARGO: 'WFC-TREASURY-USD',
  STANDARD_BANK: 'STD-TREASURY-ZAR',
  WISE: 'WISE-TREASURY-MULTI',
  CAPITEC_BIZ_OPS: 'CAPITEC-BIZ-OPS-TREASURY-ZAR'
};

export interface RoutingResult {
  route: SettlementRoute;
  alternatives: SettlementRoute[];
  confidence: number; // 0-100
  estimatedSlippage: number;
  riskAssessment: RiskAssessment;
}

export interface RiskAssessment {
  overallRisk: number; // 0-100
  liquidityRisk: number;
  counterpartyRisk: number;
  settlementRisk: number;
  complianceRisk: number;
  mitigations: string[];
}

export interface LiquidityMetrics {
  totalLiquidity: bigint;
  utilizationRate: number;
  averageDepth: number;
  spreads: Map<string, number>;
  volatility: Map<string, number>;
}

export interface RebalanceOperation {
  id: string;
  fromPool: string;
  toPool: string;
  amount: bigint;
  reason: string;
  timestamp: Date;
  status: 'pending' | 'executing' | 'completed' | 'failed';
}

// =============================================================================
// HUMMINGBIRD AIDATALOGIC ROUTING ENGINE
// =============================================================================

class HummingbirdRoutingEngine {
  private nodes: Map<string, LiquidityNode>;
  private pools: Map<string, LiquidityPool>;
  private historicalData: Map<string, PerformanceMetrics>;

  constructor() {
    this.nodes = new Map();
    this.pools = new Map();
    this.historicalData = new Map();
  }

  /**
   * Find optimal route using modified Dijkstra with dynamic weights
   */
  async findOptimalRoute(request: RoutingRequest): Promise<RoutingResult> {
    const startTime = Date.now();
    
    // Build graph of available liquidity nodes
    const graph = this._buildLiquidityGraph(request);
    
    // Calculate dynamic weights based on priority factors
    // When Infinity fund source is configured, nodes backed by approved
    // sender banks receive a weight discount to prioritize Infinity funds.
    const weightedGraph = this._applyDynamicWeights(
      graph, request.priorityFactors, request.fundSource
    );
    
    // Find primary route using modified Dijkstra
    const primaryRoute = await this._dijkstraWithConstraints(
      weightedGraph, 
      request.sourceAsset.symbol, 
      request.targetAsset.symbol,
      request.constraints
    );

    // Find alternative routes
    const alternatives = await this._findAlternativeRoutes(
      weightedGraph, 
      request, 
      primaryRoute
    );

    // Assess risks
    const riskAssessment = this._assessRouteRisk(primaryRoute, request);

    // Calculate confidence based on historical performance
    const confidence = this._calculateConfidence(primaryRoute);

    // Estimate slippage
    const estimatedSlippage = this._estimateSlippage(primaryRoute, request.amount);

    return {
      route: primaryRoute,
      alternatives,
      confidence,
      estimatedSlippage,
      riskAssessment
    };
  }

  private _buildLiquidityGraph(request: RoutingRequest): Map<string, GraphNode> {
    const graph = new Map<string, GraphNode>();

    // Add all eligible nodes to the graph
    for (const [nodeId, node] of this.nodes) {
      if (this._isNodeEligible(node, request)) {
        graph.set(nodeId, {
          id: nodeId,
          node,
          edges: new Map(),
          distance: Infinity,
          visited: false,
          parent: null
        });
      }
    }

    // Create edges between nodes that can exchange assets
    for (const [nodeId, graphNode] of graph) {
      for (const [otherNodeId, otherGraphNode] of graph) {
        if (nodeId !== otherNodeId && this._canExchange(graphNode.node, otherGraphNode.node)) {
          const weight = this._calculateEdgeWeight(graphNode.node, otherGraphNode.node);
          graphNode.edges.set(otherNodeId, weight);
        }
      }
    }

    return graph;
  }

  private _applyDynamicWeights(
    graph: Map<string, GraphNode>, 
    priorityFactors: RoutingRequest['priorityFactors'],
    fundSource?: InfinityFundSource
  ): Map<string, GraphNode> {
    for (const [nodeId, graphNode] of graph) {
      for (const [edgeId, baseWeight] of graphNode.edges) {
        const targetNode = this.nodes.get(edgeId);
        if (!targetNode) continue;

        // Calculate dynamic weight based on priority factors
        const costFactor = this._calculateCostFactor(graphNode.node, targetNode);
        const timeFactor = this._calculateTimeFactor(graphNode.node, targetNode);
        const reliabilityFactor = this._calculateReliabilityFactor(targetNode);
        const complianceFactor = this._calculateComplianceFactor(targetNode);

        let dynamicWeight = 
          (costFactor * priorityFactors.cost) +
          (timeFactor * priorityFactors.time) +
          (reliabilityFactor * priorityFactors.reliability) +
          (complianceFactor * priorityFactors.compliance);

        // Apply Infinity fund priority discount:
        // Nodes backed by Infinity funds via approved sender banks get
        // a significant weight reduction (lower weight = preferred in Dijkstra).
        if (fundSource?.enabled) {
          const infinityDiscount = this._calculateInfinityFundDiscount(
            targetNode, fundSource
          );
          dynamicWeight *= infinityDiscount;
        }

        graphNode.edges.set(edgeId, baseWeight * dynamicWeight);
      }
    }

    return graph;
  }

  /**
   * Calculate weight discount for nodes backed by Infinity funds.
   * Returns a multiplier < 1.0 for preferred (Infinity-backed) nodes,
   * and 1.0 for non-Infinity nodes (no discount).
   */
  private _calculateInfinityFundDiscount(
    node: LiquidityNode,
    fundSource: InfinityFundSource
  ): number {
    // Check if this node corresponds to an approved sender bank
    const nodeBank = this._extractBankCode(node);
    if (!nodeBank) return 1.0;

    const isApprovedSender = fundSource.approvedSenderBanks.includes(nodeBank);
    if (!isApprovedSender) return 1.0;

    // Check if Infinity funds are available
    const infinityBalance = BigInt(fundSource.availableBalance || '0');
    if (infinityBalance <= BigInt(0)) return 1.0;

    // Apply steep discount: 0.1 multiplier (10x weight reduction)
    // for nodes backed by Infinity funds via approved sender banks.
    // This ensures Dijkstra strongly prefers Infinity-funded routes.
    return 0.1;
  }

  /**
   * Extract bank code from a liquidity node's metadata or name.
   */
  private _extractBankCode(node: LiquidityNode): string | null {
    // Check metadata first for explicit bank code
    if (node.metadata?.bankCode) return node.metadata.bankCode;

    // Fall back to name-based extraction for known approved banks.
    // Use word boundary matching to avoid false positives (e.g. "BANKING" matching "ING").
    const name = (node.name || '').toUpperCase();
    for (const bank of APPROVED_INFINITY_SENDER_BANKS) {
      const bankNameNormalized = bank.replace(/_/g, ' ');
      const bankPattern = new RegExp(`\\b${bank}\\b`);
      const normalizedPattern = new RegExp(`\\b${bankNameNormalized}\\b`);
      if (bankPattern.test(name) || normalizedPattern.test(name)) {
        return bank;
      }
    }
    return null;
  }

  private async _dijkstraWithConstraints(
    graph: Map<string, GraphNode>,
    source: string,
    target: string,
    constraints: RoutingRequest['constraints']
  ): Promise<SettlementRoute> {
    // Initialize source
    const sourceNode = graph.get(source);
    if (!sourceNode) throw new Error(`Source node ${source} not found`);
    sourceNode.distance = 0;

    const unvisited = new Set(graph.keys());

    while (unvisited.size > 0) {
      // Find unvisited node with minimum distance
      let current: GraphNode | null = null;
      let minDistance = Infinity;

      for (const nodeId of unvisited) {
        const node = graph.get(nodeId)!;
        if (node.distance < minDistance) {
          minDistance = node.distance;
          current = node;
        }
      }

      if (!current || current.distance === Infinity) break;

      unvisited.delete(current.id);
      current.visited = true;

      // Update distances to neighbors
      for (const [neighborId, edgeWeight] of current.edges) {
        if (!unvisited.has(neighborId)) continue;

        const neighbor = graph.get(neighborId)!;
        const newDistance = current.distance + edgeWeight;

        if (newDistance < neighbor.distance) {
          // Check constraints before updating
          if (this._satisfiesConstraints(neighbor.node, constraints)) {
            neighbor.distance = newDistance;
            neighbor.parent = current.id;
          }
        }
      }
    }

    // Reconstruct path
    return this._reconstructPath(graph, source, target);
  }

  private _reconstructPath(
    graph: Map<string, GraphNode>,
    source: string,
    target: string
  ): SettlementRoute {
    const path: LiquidityNode[] = [];
    const fees: Fee[] = [];
    let current = target;
    let totalCost = BigInt(0);

    while (current && current !== source) {
      const node = graph.get(current)!;
      path.unshift(node.node);
      
      // Calculate fees for this hop
      const hopFees = this._calculateHopFees(node.node);
      fees.push(...hopFees);
      totalCost += hopFees.reduce((sum, fee) => sum + fee.amount, BigInt(0));

      current = node.parent;
    }

    // Add source node
    const sourceNode = graph.get(source);
    if (sourceNode) path.unshift(sourceNode.node);

    const estimatedTime = this._calculateRouteTime(path);
    const riskScore = this._calculateRouteRisk(path);

    return {
      nodes: path,
      totalCost,
      estimatedTime,
      riskScore
    };
  }

  private async _findAlternativeRoutes(
    graph: Map<string, GraphNode>,
    request: RoutingRequest,
    primaryRoute: SettlementRoute
  ): Promise<SettlementRoute[]> {
    const alternatives: SettlementRoute[] = [];
    
    // Generate alternatives by excluding primary route nodes
    const excludedNodes = primaryRoute.nodes.map(n => n.id);
    const modifiedConstraints = {
      ...request.constraints,
      excludedNodes: [...(request.constraints.excludedNodes || []), ...excludedNodes.slice(1, -1)]
    };

    try {
      const altRoute = await this._dijkstraWithConstraints(
        graph,
        request.sourceAsset.symbol,
        request.targetAsset.symbol,
        modifiedConstraints
      );
      alternatives.push(altRoute);
    } catch (error) {
      // No alternative route found
    }

    return alternatives;
  }

  private _assessRouteRisk(route: SettlementRoute, request: RoutingRequest): RiskAssessment {
    let liquidityRisk = 0;
    let counterpartyRisk = 0;
    let settlementRisk = 0;
    let complianceRisk = 0;

    for (const node of route.nodes) {
      // Assess liquidity risk based on pool depth
      liquidityRisk += this._assessLiquidityRisk(node, request.amount);
      
      // Assess counterparty risk based on node history
      counterpartyRisk += this._assessCounterpartyRisk(node);
      
      // Assess settlement risk based on node tier and reliability
      settlementRisk += this._assessSettlementRisk(node);
      
      // Assess compliance risk based on jurisdiction
      complianceRisk += this._assessComplianceRisk(node, request);
    }

    const overallRisk = Math.min(
      (liquidityRisk + counterpartyRisk + settlementRisk + complianceRisk) / 4,
      100
    );

    return {
      overallRisk,
      liquidityRisk: liquidityRisk / route.nodes.length,
      counterpartyRisk: counterpartyRisk / route.nodes.length,
      settlementRisk: settlementRisk / route.nodes.length,
      complianceRisk: complianceRisk / route.nodes.length,
      mitigations: this._generateRiskMitigations(overallRisk)
    };
  }

  // Additional helper methods...
  private _isNodeEligible(node: LiquidityNode, request: RoutingRequest): boolean {
    return !request.constraints.excludedNodes?.includes(node.id) &&
           (request.constraints.requiredCompliance ? 
            node.compliance >= request.constraints.requiredCompliance : true);
  }

  private _canExchange(node1: LiquidityNode, node2: LiquidityNode): boolean {
    // Check if nodes can exchange assets based on their tiers and supported assets
    return node1.tier !== node2.tier || node1.pools.some(p1 => 
      node2.pools.some(p2 => p1.assetType === p2.assetType));
  }

  private _calculateEdgeWeight(node1: LiquidityNode, node2: LiquidityNode): number {
    return (node1.fees.reduce((sum, fee) => sum + Number(fee.amount), 0) + 
            node2.fees.reduce((sum, fee) => sum + Number(fee.amount), 0)) / 2;
  }

  private _calculateCostFactor(node1: LiquidityNode, node2: LiquidityNode): number {
    const totalFees = node1.fees.reduce((sum, fee) => sum + Number(fee.amount), 0) +
                     node2.fees.reduce((sum, fee) => sum + Number(fee.amount), 0);
    return Math.min(totalFees / 1000000, 1); // Normalize to 0-1
  }

  private _calculateTimeFactor(node1: LiquidityNode, node2: LiquidityNode): number {
    const avgLatency = (node1.latency + node2.latency) / 2;
    return Math.min(avgLatency / 10000, 1); // Normalize to 0-1
  }

  private _calculateReliabilityFactor(node: LiquidityNode): number {
    return 1 - (node.reliability / 100); // Invert so lower reliability = higher weight
  }

  private _calculateComplianceFactor(node: LiquidityNode): number {
    const complianceScore = {
      [ComplianceLevel.BASIC]: 0.4,
      [ComplianceLevel.ENHANCED]: 0.3,
      [ComplianceLevel.INSTITUTIONAL]: 0.2,
      [ComplianceLevel.SOVEREIGN]: 0.1
    };
    return complianceScore[node.compliance] || 0.5;
  }

  private _satisfiesConstraints(node: LiquidityNode, constraints: RoutingRequest['constraints']): boolean {
    if (constraints.excludedNodes?.includes(node.id)) return false;
    if (constraints.requiredCompliance && node.compliance < constraints.requiredCompliance) return false;
    return true;
  }

  private _calculateHopFees(node: LiquidityNode): Fee[] {
    return node.fees;
  }

  private _calculateRouteTime(nodes: LiquidityNode[]): number {
    return nodes.reduce((sum, node) => sum + node.latency, 0);
  }

  private _calculateRouteRisk(nodes: LiquidityNode[]): number {
    return nodes.reduce((sum, node) => sum + (100 - node.reliability), 0) / nodes.length;
  }

  private _calculateConfidence(route: SettlementRoute): number {
    // Base confidence on historical performance and route stability
    return Math.max(85 - route.riskScore, 50); // Minimum 50% confidence
  }

  private _estimateSlippage(route: SettlementRoute, amount: string): number {
    const amountNum = parseFloat(amount);
    // Estimate slippage based on liquidity depth and amount
    return Math.min(amountNum / 1000000, 0.05); // Max 5% slippage
  }

  private _assessLiquidityRisk(node: LiquidityNode, amount: string): number {
    const totalLiquidity = node.pools.reduce((sum, pool) => sum + pool.availableLiquidity, BigInt(0));
    const amountBig = BigInt(amount);
    return amountBig > totalLiquidity ? 80 : Number(amountBig * BigInt(100) / totalLiquidity);
  }

  private _assessCounterpartyRisk(node: LiquidityNode): number {
    return 100 - node.reliability;
  }

  private _assessSettlementRisk(node: LiquidityNode): number {
    const tierRisk = {
      [LiquidityTier.SOVEREIGN]: 5,
      [LiquidityTier.TRADITIONAL]: 15,
      [LiquidityTier.DIGITAL]: 30,
      [LiquidityTier.RWA]: 25
    };
    return tierRisk[node.tier] || 20;
  }

  private _assessComplianceRisk(node: LiquidityNode, request: RoutingRequest): number {
    // Higher risk for lower compliance levels
    const complianceRisk = {
      [ComplianceLevel.BASIC]: 40,
      [ComplianceLevel.ENHANCED]: 25,
      [ComplianceLevel.INSTITUTIONAL]: 15,
      [ComplianceLevel.SOVEREIGN]: 5
    };
    return complianceRisk[node.compliance] || 30;
  }

  private _generateRiskMitigations(riskScore: number): string[] {
    const mitigations: string[] = [];
    
    if (riskScore > 70) {
      mitigations.push("Consider alternative route with lower risk");
      mitigations.push("Implement additional monitoring");
    }
    if (riskScore > 50) {
      mitigations.push("Enable real-time risk monitoring");
      mitigations.push("Require additional confirmations");
    }
    if (riskScore > 30) {
      mitigations.push("Monitor settlement progress closely");
    }

    return mitigations;
  }
}

interface GraphNode {
  id: string;
  node: LiquidityNode;
  edges: Map<string, number>;
  distance: number;
  visited: boolean;
  parent: string | null;
}

interface PerformanceMetrics {
  successRate: number;
  averageTime: number;
  averageCost: number;
  lastUpdated: Date;
}

// =============================================================================
// UNIVERSAL LIQUIDITY LEDGER MAIN CLASS
// =============================================================================

export class UniversalLiquidityLedger {
  private config: ULLConfig;
  private routingEngine: HummingbirdRoutingEngine;
  private liquidityNodes: Map<string, LiquidityNode>;
  private liquidityPools: Map<string, LiquidityPool>;
  private rebalanceOperations: Map<string, RebalanceOperation>;
  private metrics: LiquidityMetrics;

  constructor(config: ULLConfig) {
    this.config = config;
    this.routingEngine = new HummingbirdRoutingEngine();
    this.liquidityNodes = new Map();
    this.liquidityPools = new Map();
    this.rebalanceOperations = new Map();
    this.metrics = {
      totalLiquidity: BigInt(0),
      utilizationRate: 0,
      averageDepth: 0,
      spreads: new Map(),
      volatility: new Map()
    };
  }

  /**
   * Find optimal settlement route
   */
  async findRoute(request: RoutingRequest): Promise<APIResponse<RoutingResult>> {
    try {
      const result = await this.routingEngine.findOptimalRoute(request);

      return {
        success: true,
        data: result,
        timestamp: new Date(),
        requestId: uuidv4()
      };

    } catch (error) {
      return {
        success: false,
        error: {
          code: "ROUTING_FAILED",
          message: error instanceof Error ? error.message : "Unknown error",
          details: { request }
        },
        timestamp: new Date(),
        requestId: uuidv4()
      };
    }
  }

  /**
   * Add liquidity node to the network
   */
  async addLiquidityNode(node: LiquidityNode): Promise<APIResponse<string>> {
    try {
      // Validate node
      if (!node.id || !node.name || !node.pools || node.pools.length === 0) {
        throw new Error("Invalid liquidity node configuration");
      }

      // Check for duplicates
      if (this.liquidityNodes.has(node.id)) {
        throw new Error(`Node ${node.id} already exists`);
      }

      // Add node
      this.liquidityNodes.set(node.id, node);

      // Add pools to the global pool registry
      for (const pool of node.pools) {
        this.liquidityPools.set(pool.id, pool);
      }

      // Update metrics
      await this._updateMetrics();

      return {
        success: true,
        data: node.id,
        timestamp: new Date(),
        requestId: uuidv4()
      };

    } catch (error) {
      return {
        success: false,
        error: {
          code: "ADD_NODE_FAILED",
          message: error instanceof Error ? error.message : "Unknown error"
        },
        timestamp: new Date(),
        requestId: uuidv4()
      };
    }
  }

  /**
   * Update liquidity pool
   */
  async updateLiquidityPool(
    poolId: string, 
    updates: Partial<LiquidityPool>
  ): Promise<APIResponse<LiquidityPool>> {
    try {
      const pool = this.liquidityPools.get(poolId);
      if (!pool) {
        throw new Error(`Pool ${poolId} not found`);
      }

      // Apply updates
      const updatedPool = { ...pool, ...updates, lastUpdated: new Date() };
      this.liquidityPools.set(poolId, updatedPool);

      // Update the pool in its parent node
      for (const [nodeId, node] of this.liquidityNodes) {
        const poolIndex = node.pools.findIndex(p => p.id === poolId);
        if (poolIndex !== -1) {
          node.pools[poolIndex] = updatedPool;
          break;
        }
      }

      // Check if rebalancing is needed
      await this._checkRebalancingNeed(updatedPool);

      // Update metrics
      await this._updateMetrics();

      return {
        success: true,
        data: updatedPool,
        timestamp: new Date(),
        requestId: uuidv4()
      };

    } catch (error) {
      return {
        success: false,
        error: {
          code: "UPDATE_POOL_FAILED",
          message: error instanceof Error ? error.message : "Unknown error"
        },
        timestamp: new Date(),
        requestId: uuidv4()
      };
    }
  }

  /**
   * Execute rebalancing operation
   */
  async rebalanceLiquidity(
    fromPoolId: string,
    toPoolId: string,
    amount: bigint,
    reason: string
  ): Promise<APIResponse<RebalanceOperation>> {
    try {
      const fromPool = this.liquidityPools.get(fromPoolId);
      const toPool = this.liquidityPools.get(toPoolId);

      if (!fromPool || !toPool) {
        throw new Error("Source or target pool not found");
      }

      if (fromPool.availableLiquidity < amount) {
        throw new Error("Insufficient liquidity in source pool");
      }

      const operation: RebalanceOperation = {
        id: uuidv4(),
        fromPool: fromPoolId,
        toPool: toPoolId,
        amount,
        reason,
        timestamp: new Date(),
        status: 'pending'
      };

      this.rebalanceOperations.set(operation.id, operation);

      // Execute rebalancing
      operation.status = 'executing';
      
      // Update pool balances
      fromPool.availableLiquidity -= amount;
      fromPool.totalLiquidity -= amount;
      toPool.availableLiquidity += amount;
      toPool.totalLiquidity += amount;

      operation.status = 'completed';

      return {
        success: true,
        data: operation,
        timestamp: new Date(),
        requestId: uuidv4()
      };

    } catch (error) {
      return {
        success: false,
        error: {
          code: "REBALANCE_FAILED",
          message: error instanceof Error ? error.message : "Unknown error"
        },
        timestamp: new Date(),
        requestId: uuidv4()
      };
    }
  }

  /**
   * Get liquidity metrics
   */
  getLiquidityMetrics(): LiquidityMetrics {
    return { ...this.metrics };
  }

  /**
   * Get node by tier
   */
  getNodesByTier(tier: LiquidityTier): LiquidityNode[] {
    return Array.from(this.liquidityNodes.values()).filter(node => node.tier === tier);
  }

  /**
   * Get available liquidity for asset
   */
  getAvailableLiquidity(assetType: string): bigint {
    return Array.from(this.liquidityPools.values())
      .filter(pool => pool.assetType === assetType)
      .reduce((sum, pool) => sum + pool.availableLiquidity, BigInt(0));
  }

  // =============================================================================
  // PRIVATE METHODS
  // =============================================================================

  private async _updateMetrics(): Promise<void> {
    // Calculate total liquidity
    this.metrics.totalLiquidity = Array.from(this.liquidityPools.values())
      .reduce((sum, pool) => sum + pool.totalLiquidity, BigInt(0));

    // Calculate utilization rate
    const totalAvailable = Array.from(this.liquidityPools.values())
      .reduce((sum, pool) => sum + pool.availableLiquidity, BigInt(0));
    
    this.metrics.utilizationRate = this.metrics.totalLiquidity > 0 
      ? Number((this.metrics.totalLiquidity - totalAvailable) * BigInt(100) / this.metrics.totalLiquidity)
      : 0;

    // Calculate average depth
    this.metrics.averageDepth = this.liquidityPools.size > 0
      ? Number(this.metrics.totalLiquidity) / this.liquidityPools.size
      : 0;

    // Update spreads and volatility (simplified)
    for (const [poolId, pool] of this.liquidityPools) {
      this.metrics.spreads.set(pool.assetType, 0.001); // 0.1% default spread
      this.metrics.volatility.set(pool.assetType, 0.02); // 2% default volatility
    }
  }

  private async _checkRebalancingNeed(pool: LiquidityPool): Promise<void> {
    const utilizationRate = Number((pool.totalLiquidity - pool.availableLiquidity) * BigInt(100) / pool.totalLiquidity);
    
    if (utilizationRate > this.config.rebalanceThreshold) {
      // Find pools with excess liquidity of the same asset type
      const candidatePools = Array.from(this.liquidityPools.values())
        .filter(p => p.assetType === pool.assetType && p.id !== pool.id)
        .filter(p => {
          const pUtilization = Number((p.totalLiquidity - p.availableLiquidity) * BigInt(100) / p.totalLiquidity);
          return pUtilization < this.config.rebalanceThreshold;
        })
        .sort((a, b) => Number(b.availableLiquidity - a.availableLiquidity));

      if (candidatePools.length > 0) {
        const sourcePool = candidatePools[0];
        const rebalanceAmount = sourcePool.availableLiquidity / BigInt(10); // Transfer 10%

        await this.rebalanceLiquidity(
          sourcePool.id,
          pool.id,
          rebalanceAmount,
          `Automatic rebalancing due to high utilization (${utilizationRate}%)`
        );
      }
    }
  }
}

// =============================================================================
// LIQUIDITY PROVIDER INTERFACE
// =============================================================================

export interface LiquidityProvider {
  addLiquidity(poolId: string, amount: bigint): Promise<APIResponse<void>>;
  removeLiquidity(poolId: string, amount: bigint): Promise<APIResponse<void>>;
  getLiquidityPosition(providerId: string): Promise<APIResponse<LiquidityPosition>>;
}

export interface LiquidityPosition {
  providerId: string;
  pools: Array<{
    poolId: string;
    amount: bigint;
    share: number; // percentage
    rewards: bigint;
  }>;
  totalValue: bigint;
}

// =============================================================================
// EXPORTS
// =============================================================================

export default UniversalLiquidityLedger;
export { HummingbirdRoutingEngine };
