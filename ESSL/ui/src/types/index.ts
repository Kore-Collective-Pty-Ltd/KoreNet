export interface Project {
  id: string;
  tenant_id: string;
  name: string;
  description: string | null;
  created_by: string | null;
}

export interface Entity {
  id: string;
  project_id: string;
  type: string;
  name: string;
  region: string | null;
  buffer_capacity: number;
  failure_threshold: number;
  criticality_params: Record<string, unknown>;
  metadata: Record<string, unknown>;
}

export interface Dependency {
  id: string;
  project_id: string;
  source_entity_id: string;
  target_entity_id: string;
  dependency_type: string;
  strength: number;
  lag_time: number;
  substitutability: number;
}

export interface Signal {
  id: string;
  project_id: string;
  entity_id: string | null;
  signal_type: string;
  timestamp: string;
  value: number;
  unit: string | null;
  source: string | null;
  confidence: number;
}

export interface Scenario {
  id: string;
  project_id: string;
  name: string;
  description: string | null;
  params: Record<string, unknown>;
  created_by: string | null;
}

export interface Run {
  id: string;
  scenario_id: string;
  status: string;
  started_at: string | null;
  ended_at: string | null;
  outputs_location: string | null;
  metrics: Record<string, unknown>;
  errors: string | null;
}

export interface Alert {
  id: string;
  project_id: string;
  severity: string;
  title: string;
  body: string | null;
  created_at: string;
  resolved_at: string | null;
  metadata: Record<string, unknown>;
}

export interface CriticalityResult {
  entity_id: string;
  entity_name: string;
  entity_type: string;
  degree_centrality: number;
  betweenness_proxy: number;
  substitutability_mean: number;
  impact_weight: number;
  criticality_score: number;
}

export interface CentralityResult {
  id: string;
  name: string;
  type: string;
  in_degree: number;
  out_degree: number;
  total_degree: number;
}

export interface FragilityResult {
  entity_id: string;
  entity_name: string;
  entity_type: string;
  exposure: number;
  sensitivity: number;
  buffers: number;
  fragility_score: number;
}

export interface GraphStats {
  total_nodes: number;
  total_relationships: number;
  node_types: Record<string, number>;
  relationship_types: Record<string, number>;
}
