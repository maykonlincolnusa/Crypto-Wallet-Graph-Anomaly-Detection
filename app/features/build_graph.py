from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
import torch
from torch_geometric.data import Data


LABEL_MAP = {"normal": 0, "wash_trade": 1, "rug_pull": 2, "mule_account": 3}


@dataclass
class GraphBuildResult:
    data: Data
    wallet_to_idx: dict[str, int]


def build_pyg_data(transactions: pd.DataFrame, wallet_labels: pd.DataFrame) -> GraphBuildResult:
    wallets = pd.Index(sorted(set(transactions["from_wallet"]) | set(transactions["to_wallet"])))
    wallet_to_idx = {wallet: i for i, wallet in enumerate(wallets)}

    out_stats = transactions.groupby("from_wallet").agg(
        out_count=("amount", "count"),
        out_volume=("amount", "sum"),
        out_amount_mean=("amount", "mean"),
        unique_out=("to_wallet", pd.Series.nunique),
    )
    in_stats = transactions.groupby("to_wallet").agg(
        in_count=("amount", "count"),
        in_volume=("amount", "sum"),
        in_amount_mean=("amount", "mean"),
        unique_in=("from_wallet", pd.Series.nunique),
    )

    features = pd.DataFrame(index=wallets)
    features = features.join(out_stats, how="left").join(in_stats, how="left").fillna(0.0)
    features["net_flow"] = features["in_volume"] - features["out_volume"]
    features["turnover"] = features["in_volume"] + features["out_volume"]
    features["log_turnover"] = np.log1p(features["turnover"])

    x = torch.tensor(features.to_numpy(dtype=np.float32), dtype=torch.float32)

    src = transactions["from_wallet"].map(wallet_to_idx).to_numpy()
    dst = transactions["to_wallet"].map(wallet_to_idx).to_numpy()
    edge_index = torch.tensor(np.vstack([src, dst]), dtype=torch.long)
    edge_attr = torch.tensor(transactions["amount"].to_numpy(dtype=np.float32), dtype=torch.float32).unsqueeze(1)

    labels_indexed = pd.DataFrame({"wallet": wallets}).merge(
        wallet_labels.rename(columns={"wallet_id": "wallet"}), on="wallet", how="left"
    )
    y = torch.tensor(labels_indexed["label"].fillna(0).astype(int).to_numpy(), dtype=torch.long)

    data = Data(x=x, edge_index=edge_index, edge_attr=edge_attr, y=y)
    return GraphBuildResult(data=data, wallet_to_idx=wallet_to_idx)
