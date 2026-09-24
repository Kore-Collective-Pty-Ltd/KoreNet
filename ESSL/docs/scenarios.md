# ESSL Scenarios Guide

## Scenario Structure

A scenario defines initial stress conditions and simulation parameters:

```json
{
  "name": "Scenario Name",
  "description": "What this scenario tests",
  "params": {
    "initial_shocks": {
      "<entity_id>": 0.95
    },
    "shock_ranges": {
      "<entity_id>": [0.7, 1.0]
    },
    "max_steps": 30,
    "monte_carlo_iterations": 200
  }
}
```

### Parameters

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| initial_shocks | dict[str, float] | {} | Entity ID -> shock magnitude (0-2.0) |
| shock_ranges | dict[str, list[float]] | {} | Entity ID -> [min, max] for Monte Carlo randomization |
| max_steps | int | 50 | Maximum cascade propagation steps |
| monte_carlo_iterations | int | 200 | Number of Monte Carlo iterations |

## Built-in Scenario Templates

### 1. Severe Drought Cascade

**Domain**: Cross-domain (Environmental -> Financial -> Enterprise)

**Narrative**: A severe drought triggers water shortage, leading to crop failure, food price spikes, FX stress, bank liquidity crisis, and corporate defaults.

```json
{
  "name": "Severe Drought Cascade",
  "params": {
    "initial_shocks": {
      "<reservoir_id>": 0.95,
      "<grid_id>": 0.6
    },
    "shock_ranges": {
      "<reservoir_id>": [0.7, 1.0],
      "<grid_id>": [0.3, 0.8]
    },
    "max_steps": 30,
    "monte_carlo_iterations": 200
  }
}
```

### 2. Mild Market Stress

**Domain**: Financial

**Narrative**: A moderate market downturn affects exchanges and banks.

```json
{
  "name": "Mild Market Stress",
  "params": {
    "initial_shocks": {
      "<exchange_id>": 0.6
    },
    "shock_ranges": {
      "<exchange_id>": [0.3, 0.7]
    },
    "max_steps": 20,
    "monte_carlo_iterations": 100
  }
}
```

### 3. Power Grid Failure

**Domain**: Environmental -> Enterprise

**Narrative**: Major power grid failure cascading to data centers, hospitals, and corporations.

```json
{
  "name": "Power Grid Failure",
  "params": {
    "initial_shocks": {
      "<grid_id>": 1.0
    },
    "shock_ranges": {
      "<grid_id>": [0.8, 1.0]
    },
    "max_steps": 20,
    "monte_carlo_iterations": 300
  }
}
```

### 4. Supply Chain Disruption

**Domain**: Enterprise -> Financial

**Narrative**: Major supplier failure cascading through supply chain to financial sector.

```json
{
  "name": "Supply Chain Disruption",
  "params": {
    "initial_shocks": {
      "<supplier_id>": 0.9,
      "<port_id>": 0.7
    },
    "max_steps": 25,
    "monte_carlo_iterations": 200
  }
}
```

## Understanding Results

### Cascade Results
- **failure_timeline**: Step-by-step record of which entities failed and why
- **cascade_speed**: Rate of failure propagation (failures/step)
- **failure_rate**: Proportion of total entities that failed
- **top_paths**: Most common failure propagation paths

### Monte Carlo Results
- **p50/p95/p99_failures**: Percentile statistics for failure counts
- **confidence_interval_95**: 95% confidence interval for mean failures
- **most_vulnerable**: Entities that fail most frequently across iterations
- **failure_distribution**: Histogram of failure counts across iterations

## Creating Custom Scenarios

1. Define your ecosystem entities and dependencies
2. Identify initial shock points (most exposed entities)
3. Set shock magnitudes:
   - 0.0 - 0.3: Mild stress
   - 0.3 - 0.6: Moderate stress
   - 0.6 - 0.9: Severe stress
   - 0.9 - 1.0+: Extreme/failure-level stress
4. Set shock ranges for Monte Carlo uncertainty
5. Run and analyze results
6. Iterate on parameters based on findings
