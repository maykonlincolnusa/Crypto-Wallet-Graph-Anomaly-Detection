from __future__ import annotations

import argparse
import time
from pathlib import Path

from app.config import Settings


def cmd_generate(args: argparse.Namespace) -> int:
    from app.training.synthetic import SyntheticConfig, generate_synthetic_dataset, save_dataset

    cfg = SyntheticConfig(
        num_wallets=args.wallets,
        num_transactions=args.transactions,
        seed=args.seed,
    )
    transactions, labels = generate_synthetic_dataset(cfg)
    save_dataset(transactions, labels, args.output)
    print(f"[generate] saved dataset at {args.output}")
    return 0


def cmd_train(args: argparse.Namespace) -> int:
    from app.training.train import TrainConfig, train_model

    cfg = TrainConfig(
        data_dir=args.data_dir,
        epochs=args.epochs,
        lr=args.lr,
        weight_decay=args.weight_decay,
        hidden_dim=args.hidden_dim,
        checkpoint=args.checkpoint,
        seed=args.seed,
    )
    metrics = train_model(cfg)
    print("[train] completed", metrics)
    return 0


def cmd_realtime(args: argparse.Namespace) -> int:
    from app.realtime.engine import RealtimeDetectionEngine

    engine = RealtimeDetectionEngine(checkpoint=args.checkpoint, rule_only=args.rule_only)
    try:
        engine.run()
    except KeyboardInterrupt:
        print("[realtime] interrupted by user")
    finally:
        engine.close()
    return 0


def cmd_simulate_stream(args: argparse.Namespace) -> int:
    import pandas as pd

    from app.schemas import TransactionEvent
    from app.streaming.kafka_io import TransactionProducer

    settings = Settings()
    transactions = pd.read_csv(args.transactions_csv)
    producer = TransactionProducer(bootstrap_servers=settings.kafka_bootstrap_servers)
    delay_seconds = max(args.delay_ms, 0) / 1000.0
    try:
        for row in transactions.itertuples(index=False):
            event = TransactionEvent.from_dict(
                {
                    "tx_id": row.tx_id,
                    "from_wallet": row.from_wallet,
                    "to_wallet": row.to_wallet,
                    "token": row.token,
                    "amount": row.amount,
                    "timestamp": row.timestamp,
                    "chain": getattr(row, "chain", "ethereum"),
                }
            )
            producer.send_transaction(settings.kafka_input_topic, event)
            if delay_seconds > 0:
                time.sleep(delay_seconds)
    finally:
        producer.close()
    print(f"[stream] sent {len(transactions)} events")
    return 0


def cmd_init_neo4j(_: argparse.Namespace) -> int:
    from app.graph.neo4j_repository import Neo4jRepository

    settings = Settings()
    repo = Neo4jRepository(settings.neo4j_uri, settings.neo4j_user, settings.neo4j_password)
    try:
        repo.ensure_schema()
    finally:
        repo.close()
    print("[neo4j] schema initialized")
    return 0


def cmd_doctor(args: argparse.Namespace) -> int:
    from app.ops.doctor import run_doctor

    return run_doctor(
        check_neo4j=args.check_neo4j,
        check_kafka=args.check_kafka,
        check_model_stack=args.check_model_stack,
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Crypto wallet graph anomaly detection")
    subparsers = parser.add_subparsers(dest="command", required=True)

    generate = subparsers.add_parser("generate", help="Generate synthetic dataset")
    generate.add_argument("--wallets", type=int, default=500_000)
    generate.add_argument("--transactions", type=int, default=2_500_000)
    generate.add_argument("--seed", type=int, default=42)
    generate.add_argument("--output", type=Path, default=Path("data"))
    generate.set_defaults(func=cmd_generate)

    train = subparsers.add_parser("train", help="Train GNN model")
    train.add_argument("--data-dir", type=Path, default=Path("data"))
    train.add_argument("--epochs", type=int, default=12)
    train.add_argument("--lr", type=float, default=0.001)
    train.add_argument("--weight-decay", type=float, default=0.0005)
    train.add_argument("--hidden-dim", type=int, default=64)
    train.add_argument("--seed", type=int, default=42)
    train.add_argument("--checkpoint", type=Path, default=Path("models/gnn_wallet_anomaly.pt"))
    train.set_defaults(func=cmd_train)

    realtime = subparsers.add_parser("realtime", help="Run real-time detector")
    realtime.add_argument("--checkpoint", type=Path, default=Path("models/gnn_wallet_anomaly.pt"))
    realtime.add_argument("--rule-only", action="store_true", help="Run only rule engine without GNN checkpoint")
    realtime.set_defaults(func=cmd_realtime)

    stream = subparsers.add_parser("simulate-stream", help="Stream transactions to Kafka")
    stream.add_argument("--transactions-csv", type=Path, default=Path("data/transactions.csv"))
    stream.add_argument("--delay-ms", type=int, default=0)
    stream.set_defaults(func=cmd_simulate_stream)

    init_neo4j = subparsers.add_parser("init-neo4j", help="Create Neo4j constraints")
    init_neo4j.set_defaults(func=cmd_init_neo4j)

    doctor = subparsers.add_parser("doctor", help="Run environment and connectivity checks")
    doctor.add_argument("--check-neo4j", action="store_true", help="Check Neo4j TCP connectivity")
    doctor.add_argument("--check-kafka", action="store_true", help="Check Kafka broker TCP connectivity")
    doctor.add_argument("--check-model-stack", action="store_true", help="Check torch and torch-geometric imports")
    doctor.set_defaults(func=cmd_doctor)

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
