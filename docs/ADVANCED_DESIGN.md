# Advanced Design Notes

## 1. Multi-Layer Risk Stack

- Layer 1 (stream heuristics): instant deterministic flags.
- Layer 2 (GNN): topology-aware anomaly scoring.
- Layer 3 (context fusion): sanctions lists, KYC tier, jurisdiction risk.
- Layer 4 (decision policy): thresholding by risk appetite and false-positive budget.

## 2. Suggested Threat Scoring Formula

Use calibrated probabilities and dynamic weights:

```text
risk_score =
  w_gnn * P(anomaly | graph_t) +
  w_rules * rule_score_t +
  w_context * context_risk_t +
  w_velocity * velocity_zscore_t
```

Recommended:

- calibrate `P(anomaly)` with temperature scaling
- optimize weights via Bayesian search on validation windows
- apply threshold by class (`wash`, `rug`, `mule`) instead of one global cutoff

## 3. Temporal and Heterogeneous Graph Upgrades

- Temporal GNN (TGN/TGAT) for transfer sequences and burst detection.
- Heterogeneous graph schema:
  - nodes: wallet, token, pool, exchange, bridge
  - edges: transfer, swap, mint, burn, bridge-hop
- Relation-aware convolution improves cross-protocol generalization.

## 4. Explainability for Compliance

- Persist "evidence subgraphs" in Neo4j:
  - suspicious cycle path
  - fan-in / fan-out burst
  - liquidity drain route
- Add an explanation object in every alert:
  - top contributing features
  - suspicious neighbors
  - first-seen and time-to-alert

## 5. Drift and Online Learning

- Monitor:
  - PSI/KL drift on node feature distributions
  - precision@k and alert acceptance rate
- Trigger retraining when drift + quality thresholds are breached.
- Use shadow deployment before promoting a new model.

## 6. Security and Resilience Controls

- Kafka:
  - TLS, SASL auth, ACL per topic
  - idempotent producer + transactional writes
- Neo4j:
  - role-based access, encrypted transport, query allowlist
- Alerts:
  - signed payloads and immutable audit trail
- Runtime:
  - rate limits, replay protection, dead-letter queue, circuit breakers

## 7. Evaluation Beyond Accuracy

- Per-class recall and precision.
- Time-to-detect (TTD) for each attack pattern.
- Analyst workload metrics:
  - alerts/day
  - true-positive ratio
  - mean investigation time
- Business risk metric:
  - prevented suspicious volume estimate.
