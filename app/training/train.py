from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd
import torch
import torch.nn.functional as F
from sklearn.metrics import classification_report, recall_score
from sklearn.model_selection import train_test_split

from app.features.build_graph import build_pyg_data
from app.models.gnn import GraphAnomalyGNN


@dataclass
class TrainConfig:
    data_dir: str
    epochs: int = 12
    lr: float = 0.001
    weight_decay: float = 0.0005
    hidden_dim: int = 64
    checkpoint: str = "models/gnn_wallet_anomaly.pt"
    seed: int = 42


def train_model(config: TrainConfig) -> dict[str, float]:
    torch.manual_seed(config.seed)

    data_dir = Path(config.data_dir)
    transactions = pd.read_csv(data_dir / "transactions.csv")
    wallet_labels = pd.read_csv(data_dir / "wallet_labels.csv")

    graph_result = build_pyg_data(transactions, wallet_labels)
    data = graph_result.data

    indices = torch.arange(data.num_nodes).numpy()
    train_idx, test_idx = train_test_split(
        indices,
        test_size=0.2,
        random_state=config.seed,
        stratify=data.y.numpy(),
    )
    train_mask = torch.zeros(data.num_nodes, dtype=torch.bool)
    test_mask = torch.zeros(data.num_nodes, dtype=torch.bool)
    train_mask[torch.tensor(train_idx)] = True
    test_mask[torch.tensor(test_idx)] = True

    model = GraphAnomalyGNN(
        in_channels=data.num_node_features,
        hidden_channels=config.hidden_dim,
        num_classes=4,
    )
    optimizer = torch.optim.Adam(model.parameters(), lr=config.lr, weight_decay=config.weight_decay)

    for epoch in range(1, config.epochs + 1):
        model.train()
        optimizer.zero_grad()
        logits = model(data.x, data.edge_index)
        loss = F.cross_entropy(logits[train_mask], data.y[train_mask])
        loss.backward()
        optimizer.step()
        if epoch % 2 == 0 or epoch == 1:
            print(f"[train] epoch={epoch:02d} loss={loss.item():.4f}")

    model.eval()
    with torch.no_grad():
        logits = model(data.x, data.edge_index)
        preds = logits.argmax(dim=1)
        y_true = data.y[test_mask].cpu().numpy()
        y_pred = preds[test_mask].cpu().numpy()

    report = classification_report(
        y_true,
        y_pred,
        labels=[0, 1, 2, 3],
        target_names=["normal", "wash_trade", "rug_pull", "mule_account"],
        zero_division=0,
        output_dict=True,
    )
    suspicious_true = (y_true > 0).astype(int)
    suspicious_pred = (y_pred > 0).astype(int)
    suspicious_recall = float(recall_score(suspicious_true, suspicious_pred, zero_division=0))

    checkpoint_path = Path(config.checkpoint)
    checkpoint_path.parent.mkdir(parents=True, exist_ok=True)
    torch.save(
        {
            "model_state_dict": model.state_dict(),
            "in_channels": data.num_node_features,
            "hidden_dim": config.hidden_dim,
            "num_classes": 4,
        },
        checkpoint_path,
    )

    metrics = {
        "macro_f1": float(report["macro avg"]["f1-score"]),
        "weighted_f1": float(report["weighted avg"]["f1-score"]),
        "suspicious_recall": suspicious_recall,
        "normal_f1": float(report["normal"]["f1-score"]),
        "wash_trade_f1": float(report["wash_trade"]["f1-score"]),
        "rug_pull_f1": float(report["rug_pull"]["f1-score"]),
        "mule_account_f1": float(report["mule_account"]["f1-score"]),
    }
    print("[eval] metrics:", metrics)
    return metrics
