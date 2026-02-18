from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import torch
from torch_geometric.data import Data

from app.alerts.notifier import AlertNotifier
from app.config import Settings
from app.detection.rules import RuleEngine
from app.graph.neo4j_repository import Neo4jRepository
from app.models.gnn import GraphAnomalyGNN
from app.schemas import TransactionEvent
from app.streaming.kafka_io import TransactionConsumer, TransactionProducer


@dataclass
class RollingNodeStats:
    in_count: int = 0
    out_count: int = 0
    in_volume: float = 0.0
    out_volume: float = 0.0
    in_neighbor_counts: dict[str, int] = field(default_factory=dict)
    out_neighbor_counts: dict[str, int] = field(default_factory=dict)


class RollingGraphState:
    def __init__(self, window_minutes: int) -> None:
        self.window = timedelta(minutes=window_minutes)
        self.edges: deque[TransactionEvent] = deque()
        self.node_stats: dict[str, RollingNodeStats] = defaultdict(RollingNodeStats)

    def ingest(self, event: TransactionEvent) -> None:
        self.edges.append(event)
        src_stats = self.node_stats[event.from_wallet]
        dst_stats = self.node_stats[event.to_wallet]
        src_stats.out_count += 1
        src_stats.out_volume += event.amount
        src_stats.out_neighbor_counts[event.to_wallet] = src_stats.out_neighbor_counts.get(event.to_wallet, 0) + 1
        dst_stats.in_count += 1
        dst_stats.in_volume += event.amount
        dst_stats.in_neighbor_counts[event.from_wallet] = dst_stats.in_neighbor_counts.get(event.from_wallet, 0) + 1
        self._prune(event.timestamp)

    def _prune(self, now: datetime) -> None:
        cutoff = now - self.window
        while self.edges and self.edges[0].timestamp < cutoff:
            old = self.edges.popleft()
            src = self.node_stats[old.from_wallet]
            dst = self.node_stats[old.to_wallet]
            src.out_count = max(0, src.out_count - 1)
            src.out_volume = max(0.0, src.out_volume - old.amount)
            dst.in_count = max(0, dst.in_count - 1)
            dst.in_volume = max(0.0, dst.in_volume - old.amount)
            src_remaining = src.out_neighbor_counts.get(old.to_wallet, 0) - 1
            if src_remaining <= 0:
                src.out_neighbor_counts.pop(old.to_wallet, None)
            else:
                src.out_neighbor_counts[old.to_wallet] = src_remaining
            dst_remaining = dst.in_neighbor_counts.get(old.from_wallet, 0) - 1
            if dst_remaining <= 0:
                dst.in_neighbor_counts.pop(old.from_wallet, None)
            else:
                dst.in_neighbor_counts[old.from_wallet] = dst_remaining

    def build_wallet_ego_data(self, wallet: str, max_edges: int = 1200) -> tuple[Data, int] | None:
        relevant = []
        for edge in reversed(self.edges):
            if edge.from_wallet == wallet or edge.to_wallet == wallet:
                relevant.append(edge)
            if len(relevant) >= max_edges:
                break
        if len(relevant) < 8:
            return None

        nodes = sorted({event.from_wallet for event in relevant} | {event.to_wallet for event in relevant})
        wallet_to_idx = {value: idx for idx, value in enumerate(nodes)}
        if wallet not in wallet_to_idx:
            return None

        x_rows = []
        for node in nodes:
            stats = self.node_stats[node]
            x_rows.append(
                [
                    float(stats.in_count),
                    float(stats.out_count),
                    float(stats.in_volume),
                    float(stats.out_volume),
                    float(len(stats.in_neighbor_counts)),
                    float(len(stats.out_neighbor_counts)),
                    float(stats.in_volume - stats.out_volume),
                ]
            )
        x = torch.tensor(x_rows, dtype=torch.float32)

        edge_index_rows = [
            [wallet_to_idx[event.from_wallet], wallet_to_idx[event.to_wallet]] for event in relevant
        ]
        edge_index = torch.tensor(edge_index_rows, dtype=torch.long).T.contiguous()
        data = Data(x=x, edge_index=edge_index)
        return data, wallet_to_idx[wallet]


class RealtimeDetectionEngine:
    id_to_label = {0: "normal", 1: "wash_trade", 2: "rug_pull", 3: "mule_account"}

    def __init__(self, checkpoint: str | None, settings: Settings | None = None, rule_only: bool = False) -> None:
        self.settings = settings or Settings()
        self.consumer = TransactionConsumer(
            bootstrap_servers=self.settings.kafka_bootstrap_servers,
            topic=self.settings.kafka_input_topic,
            group_id=self.settings.kafka_consumer_group,
        )
        self.producer = TransactionProducer(bootstrap_servers=self.settings.kafka_bootstrap_servers)
        self.neo4j = Neo4jRepository(
            uri=self.settings.neo4j_uri,
            user=self.settings.neo4j_user,
            password=self.settings.neo4j_password,
        )
        self.rule_engine = RuleEngine(window_minutes=self.settings.rolling_window_minutes)
        self.notifier = AlertNotifier(self.settings)
        self.rolling_state = RollingGraphState(window_minutes=self.settings.rolling_window_minutes)
        self.model = None if rule_only else self._load_model(checkpoint)

    def _load_model(self, checkpoint: str | None) -> GraphAnomalyGNN:
        if not checkpoint:
            raise ValueError("Checkpoint path is required unless running in --rule-only mode.")
        checkpoint_path = Path(checkpoint)
        if not checkpoint_path.exists():
            raise FileNotFoundError(f"Checkpoint not found: {checkpoint}")
        payload = torch.load(checkpoint_path, map_location="cpu")
        model = GraphAnomalyGNN(
            in_channels=int(payload["in_channels"]),
            hidden_channels=int(payload["hidden_dim"]),
            num_classes=int(payload["num_classes"]),
        )
        model.load_state_dict(payload["model_state_dict"])
        model.eval()
        return model

    def run(self) -> None:
        self.neo4j.ensure_schema()
        for event in self.consumer.iterate_events():
            self.process_event(event)

    def process_event(self, event: TransactionEvent) -> None:
        self.neo4j.upsert_transaction(event)
        self.rolling_state.ingest(event)

        rule_scores = self.rule_engine.ingest_and_score(event)
        model_score, model_label = self._score_event_graph(event)
        final_score = self.settings.model_weight * model_score + self.settings.rule_weight * float(
            rule_scores["max_rule_score"]
        )

        if final_score >= self.settings.alert_threshold:
            payload = self._build_alert_payload(event, final_score, model_label, str(rule_scores["dominant_rule_label"]))
            self.notifier.notify(payload)
            self.producer.send_alert(self.settings.kafka_alert_topic, payload)

    def _score_event_graph(self, event: TransactionEvent) -> tuple[float, str]:
        if self.model is None:
            return 0.0, "normal"
        candidates = []
        for wallet in (event.from_wallet, event.to_wallet):
            result = self.rolling_state.build_wallet_ego_data(wallet)
            if result is None:
                continue
            data, wallet_idx = result
            with torch.no_grad():
                logits = self.model(data.x, data.edge_index)[wallet_idx]
                probs = torch.softmax(logits, dim=0)
                anomaly_prob = float(probs[1:].max().item())
                label_idx = int(torch.argmax(probs).item())
                candidates.append((anomaly_prob, self.id_to_label.get(label_idx, "normal")))

        if not candidates:
            return 0.0, "normal"
        return max(candidates, key=lambda item: item[0])

    @staticmethod
    def _build_alert_payload(
        event: TransactionEvent,
        score: float,
        model_label: str,
        rule_label: str,
    ) -> dict[str, Any]:
        return {
            "tx_id": event.tx_id,
            "from_wallet": event.from_wallet,
            "to_wallet": event.to_wallet,
            "token": event.token,
            "amount": event.amount,
            "timestamp": event.timestamp.isoformat(),
            "model_label": model_label,
            "rule_label": rule_label,
            "score": score,
            "detected_at": datetime.now(tz=timezone.utc).isoformat(),
        }

    def close(self) -> None:
        self.consumer.close()
        self.producer.close()
        self.neo4j.close()
