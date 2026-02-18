# Crypto Wallet Graph Anomaly Detection

Real-time crypto threat detection pipeline using:

- Neo4j for graph persistence and queryable wallet relationships
- Kafka (Redpanda-compatible) for event streaming
- Graph Neural Networks with PyTorch Geometric for anomaly classification
- Telegram and Slack alerting for security operations

This implementation detects:

- Wash trading
- Rug pull behavior
- Mule account behavior

It includes a synthetic-data workflow that can scale to `500k` wallets and a training/evaluation pipeline designed to target high recall on suspicious patterns.

## Why Miami

Miami is a strong crypto and fintech hub in the US, with high concentration of:

- institutional trading operations
- exchange and broker activity
- compliance and risk teams needing low-latency graph intelligence

This project is positioned for those operating conditions: high-throughput streams, explainable graph alerts, and SOC-ready integrations.

## Architecture

```text
On-chain / Exchange Events
          |
          v
   Kafka Topic: wallet-transactions
          |
          v
  Real-time Detector (Python)
  - Neo4j upsert
  - rolling graph features
  - GNN scoring
  - rule engine fusion
          |
          +----> Kafka Topic: wallet-alerts
          |
          +----> Telegram / Slack
          |
          v
        Neo4j
```

## Repository Layout

```text
app/
  alerts/notifier.py
  detection/rules.py
  features/build_graph.py
  graph/neo4j_repository.py
  models/gnn.py
  realtime/engine.py
  streaming/kafka_io.py
  training/synthetic.py
  training/train.py
  config.py
  main.py
  schemas.py
docker-compose.yml
requirements.txt
.env.example
scripts/create_topics.ps1
tests/test_rules.py
.github/workflows/ci.yml
```

## Quick Start

1. Start infrastructure:

```bash
docker compose up -d
```

2. Create Kafka topics:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\create_topics.ps1
```

3. Create virtual env and install deps:

```bash
python -m venv .venv
. .venv/Scripts/activate  # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
```

4. Configure environment:

```bash
cp .env.example .env
```

5. Generate synthetic dataset:

```bash
python -m app.main generate --wallets 500000 --transactions 2500000 --output data
```

6. Train the GNN:

```bash
python -m app.main train --data-dir data --epochs 12 --checkpoint models/gnn_wallet_anomaly.pt
```

7. Start real-time detection:

```bash
python -m app.main realtime --checkpoint models/gnn_wallet_anomaly.pt
```

Alternative lightweight mode (rules only):

```bash
python -m app.main realtime --rule-only
```

8. Stream synthetic events into Kafka:

```bash
python -m app.main simulate-stream --transactions-csv data/transactions.csv
```

9. Run environment diagnostics:

```bash
python -m app.main doctor
python -m app.main doctor --check-neo4j --check-kafka
```

## Detection Strategy

- GNN layer captures topological signatures in wallet flow.
- Rule engine captures temporal and behavioral red flags:
  - rapid cyclic transfers for wash trading
  - abrupt liquidity extraction for rug pulls
  - high fan-in / fan-out pass-through for mule networks
- Final score is a weighted fusion:
  - `0.65 * gnn_probability + 0.35 * rule_score`

## Target KPI

Reference KPI for presentation and portfolio narrative:

- `96% suspicious pattern detection` on a synthetic `500k wallet` dataset

Your observed metric will vary by anomaly ratio, graph sparsity, and threshold tuning. The training script prints class-wise metrics and suspicious recall.

## Advanced Extensions

1. Temporal GNN:
- Replace static GraphSAGE with TGAT/TGN for sequence-aware behavior.

2. Heterogeneous Graph Modeling:
- Add node types (`wallet`, `token`, `contract`, `exchange`) and relation-specific convolutions.

3. Online Drift Detection:
- Monitor feature drift and alert precision degradation, then trigger retraining.

4. Explainability:
- Add subgraph attribution (e.g., PGExplainer) and store evidence paths in Neo4j.

5. Risk Fusion:
- Combine on-chain graph score with sanctions screening, KYC tiers, and device fingerprints.

6. Production Hardening:
- Kafka consumer groups with exactly-once semantics
- Feature store for low-latency online features
- Canary models and shadow deployment for safe upgrades

See `docs/ADVANCED_DESIGN.md` for deeper architecture, drift controls, and security hardening.

## GitHub Validation

- `CI` workflow runs on every push/PR:
  - compiles sources
  - runs unit tests
  - runs a smoke dataset generation
- `Stack Smoke` workflow (manual trigger) validates Neo4j/Kafka reachability in GitHub Actions.
- `Model Smoke` workflow (manual trigger) validates torch/torch-geometric imports and a 1-epoch tiny training run in cloud.

For release steps, use `RELEASE_CHECKLIST.md`.
