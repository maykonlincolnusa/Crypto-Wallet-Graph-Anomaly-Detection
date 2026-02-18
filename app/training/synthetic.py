from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd


@dataclass
class SyntheticConfig:
    num_wallets: int = 500_000
    num_transactions: int = 2_500_000
    seed: int = 42


def generate_synthetic_dataset(config: SyntheticConfig) -> tuple[pd.DataFrame, pd.DataFrame]:
    rng = np.random.default_rng(config.seed)
    wallets = np.array([f"0x{i:040x}" for i in range(config.num_wallets)], dtype=object)
    labels = np.zeros(config.num_wallets, dtype=np.int64)

    max_anomalies = max(config.num_wallets - 1, 0)
    if max_anomalies <= 0:
        raise ValueError("num_wallets must be >= 2")
    target_wash = max(1, int(config.num_wallets * 0.01))
    target_rug = max(1, int(config.num_wallets * 0.004))
    target_mule = max(1, int(config.num_wallets * 0.012))
    total_target = max(target_wash + target_rug + target_mule, 1)
    scale = min(1.0, max_anomalies / total_target)
    wash_size = max(1, int(target_wash * scale))
    rug_size = max(1, int(target_rug * scale))
    mule_size = max(1, min(max_anomalies - wash_size - rug_size, int(target_mule * scale)))
    if mule_size < 1:
        mule_size = 1
        if wash_size > rug_size and wash_size > 1:
            wash_size -= 1
        elif rug_size > 1:
            rug_size -= 1

    wash_idx = rng.choice(config.num_wallets, size=wash_size, replace=False)
    remain = np.setdiff1d(np.arange(config.num_wallets), wash_idx)
    rug_size = min(rug_size, len(remain))
    rug_idx = rng.choice(remain, size=rug_size, replace=False) if rug_size > 0 else np.array([], dtype=int)
    remain = np.setdiff1d(remain, rug_idx)
    mule_size = min(mule_size, len(remain))
    mule_idx = rng.choice(remain, size=mule_size, replace=False) if mule_size > 0 else np.array([], dtype=int)

    labels[wash_idx] = 1
    labels[rug_idx] = 2
    labels[mule_idx] = 3

    normal_tx = int(config.num_transactions * 0.84)
    wash_tx = int(config.num_transactions * 0.08)
    rug_tx = int(config.num_transactions * 0.04)
    mule_tx = config.num_transactions - normal_tx - wash_tx - rug_tx

    base_time = datetime.now(tz=timezone.utc) - timedelta(days=30)

    normal_src = rng.integers(0, config.num_wallets, size=normal_tx)
    normal_dst = rng.integers(0, config.num_wallets, size=normal_tx)
    same_mask = normal_src == normal_dst
    normal_dst[same_mask] = (normal_dst[same_mask] + 1) % config.num_wallets
    normal_amount = rng.lognormal(mean=2.0, sigma=1.0, size=normal_tx)
    normal_ts = rng.integers(0, 30 * 24 * 3600, size=normal_tx)
    normal_token = rng.choice(np.array(["USDT", "USDC", "ETH", "WBTC"], dtype=object), size=normal_tx)

    rows: list[dict[str, object]] = []
    for i in range(normal_tx):
        rows.append(
            {
                "tx_id": f"tx_normal_{i}",
                "from_wallet": wallets[normal_src[i]],
                "to_wallet": wallets[normal_dst[i]],
                "token": str(normal_token[i]),
                "amount": float(normal_amount[i]),
                "timestamp": (base_time + timedelta(seconds=int(normal_ts[i]))).isoformat(),
                "chain": "ethereum",
            }
        )

    for i in range(wash_tx):
        wa = int(rng.choice(wash_idx))
        wb = int(rng.choice(wash_idx))
        if wa == wb:
            wb = (wb + 1) % config.num_wallets
        amount = float(rng.uniform(2000, 60000))
        first_ts = base_time + timedelta(seconds=int(rng.integers(0, 30 * 24 * 3600)))
        second_ts = first_ts + timedelta(seconds=int(rng.integers(20, 500)))
        token = str(rng.choice(["ETH", "USDT"]))
        rows.append(
            {
                "tx_id": f"tx_wash_{i}_a",
                "from_wallet": wallets[wa],
                "to_wallet": wallets[wb],
                "token": token,
                "amount": amount,
                "timestamp": first_ts.isoformat(),
                "chain": "ethereum",
            }
        )
        rows.append(
            {
                "tx_id": f"tx_wash_{i}_b",
                "from_wallet": wallets[wb],
                "to_wallet": wallets[wa],
                "token": token,
                "amount": float(amount * rng.uniform(0.96, 1.04)),
                "timestamp": second_ts.isoformat(),
                "chain": "ethereum",
            }
        )

    for i in range(rug_tx):
        rug_wallet = int(rng.choice(rug_idx))
        available = np.setdiff1d(np.arange(config.num_wallets), [rug_wallet])
        contributor_count = min(15, len(available))
        contributors = rng.choice(available, size=contributor_count, replace=False)
        if len(contributors) == 0:
            continue
        start_ts = base_time + timedelta(seconds=int(rng.integers(0, 29 * 24 * 3600)))
        token = "RUGX"
        total_liquidity = 0.0
        for j, contributor in enumerate(contributors):
            inflow = float(rng.uniform(1000, 9000))
            total_liquidity += inflow
            rows.append(
                {
                    "tx_id": f"tx_rug_in_{i}_{j}",
                    "from_wallet": wallets[int(contributor)],
                    "to_wallet": wallets[rug_wallet],
                    "token": token,
                    "amount": inflow,
                    "timestamp": (start_ts + timedelta(seconds=j * 60)).isoformat(),
                    "chain": "ethereum",
                }
            )
        sink_wallet = int(rng.integers(0, config.num_wallets))
        rows.append(
            {
                "tx_id": f"tx_rug_out_{i}",
                "from_wallet": wallets[rug_wallet],
                "to_wallet": wallets[sink_wallet],
                "token": token,
                "amount": float(total_liquidity * rng.uniform(0.85, 1.05)),
                "timestamp": (start_ts + timedelta(minutes=20)).isoformat(),
                "chain": "ethereum",
            }
        )

    for i in range(mule_tx):
        mule_wallet = int(rng.choice(mule_idx))
        src_wallet = int(rng.integers(0, config.num_wallets))
        dst_wallet = int(rng.integers(0, config.num_wallets))
        amount = float(rng.uniform(500, 12000))
        ts = base_time + timedelta(seconds=int(rng.integers(0, 30 * 24 * 3600)))
        rows.append(
            {
                "tx_id": f"tx_mule_in_{i}",
                "from_wallet": wallets[src_wallet],
                "to_wallet": wallets[mule_wallet],
                "token": "USDT",
                "amount": amount,
                "timestamp": ts.isoformat(),
                "chain": "ethereum",
            }
        )
        rows.append(
            {
                "tx_id": f"tx_mule_out_{i}",
                "from_wallet": wallets[mule_wallet],
                "to_wallet": wallets[dst_wallet],
                "token": "USDT",
                "amount": float(amount * rng.uniform(0.95, 0.995)),
                "timestamp": (ts + timedelta(seconds=int(rng.integers(30, 300)))).isoformat(),
                "chain": "ethereum",
            }
        )

    transactions = pd.DataFrame(rows).sort_values("timestamp").reset_index(drop=True)
    labels_df = pd.DataFrame({"wallet_id": wallets, "label": labels})
    return transactions, labels_df


def save_dataset(transactions: pd.DataFrame, labels: pd.DataFrame, output_dir: str | Path) -> None:
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    transactions.to_csv(output_path / "transactions.csv", index=False)
    labels.to_csv(output_path / "wallet_labels.csv", index=False)
