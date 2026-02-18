from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from app.schemas import TransactionEvent


@dataclass
class WalletWindowStats:
    inflows: deque[tuple[datetime, float, str]] = field(default_factory=deque)
    outflows: deque[tuple[datetime, float, str]] = field(default_factory=deque)
    in_counterparty_counts: dict[str, int] = field(default_factory=dict)
    out_counterparty_counts: dict[str, int] = field(default_factory=dict)


class RuleEngine:
    def __init__(self, window_minutes: int = 30) -> None:
        self.window = timedelta(minutes=window_minutes)
        self.wallet_stats: dict[str, WalletWindowStats] = defaultdict(WalletWindowStats)
        self.pair_transfers: dict[tuple[str, str, str], deque[tuple[datetime, float]]] = defaultdict(deque)

    def _prune_wallet(self, wallet: str, now: datetime) -> None:
        stats = self.wallet_stats[wallet]
        cutoff = now - self.window
        while stats.inflows and stats.inflows[0][0] < cutoff:
            _, _, cp = stats.inflows.popleft()
            remaining = stats.in_counterparty_counts.get(cp, 0) - 1
            if remaining <= 0:
                stats.in_counterparty_counts.pop(cp, None)
            else:
                stats.in_counterparty_counts[cp] = remaining
        while stats.outflows and stats.outflows[0][0] < cutoff:
            _, _, cp = stats.outflows.popleft()
            remaining = stats.out_counterparty_counts.get(cp, 0) - 1
            if remaining <= 0:
                stats.out_counterparty_counts.pop(cp, None)
            else:
                stats.out_counterparty_counts[cp] = remaining

    def _prune_pair(self, key: tuple[str, str, str], now: datetime) -> None:
        queue = self.pair_transfers[key]
        cutoff = now - self.window
        while queue and queue[0][0] < cutoff:
            queue.popleft()

    def ingest_and_score(self, event: TransactionEvent) -> dict[str, float | str]:
        now = event.timestamp
        sender = self.wallet_stats[event.from_wallet]
        receiver = self.wallet_stats[event.to_wallet]

        self._prune_wallet(event.from_wallet, now)
        self._prune_wallet(event.to_wallet, now)

        sender.outflows.append((now, event.amount, event.to_wallet))
        sender.out_counterparty_counts[event.to_wallet] = sender.out_counterparty_counts.get(event.to_wallet, 0) + 1
        receiver.inflows.append((now, event.amount, event.from_wallet))
        receiver.in_counterparty_counts[event.from_wallet] = receiver.in_counterparty_counts.get(event.from_wallet, 0) + 1

        wash_score = self._score_wash_trade(event)
        rug_score = self._score_rug_pull(event.from_wallet, now)
        mule_sender_score = self._score_mule(event.from_wallet, now)
        mule_receiver_score = self._score_mule(event.to_wallet, now)
        mule_score = max(mule_sender_score, mule_receiver_score)

        score_map = {
            "wash_trade": wash_score,
            "rug_pull": rug_score,
            "mule_account": mule_score,
        }
        dominant_label = max(score_map, key=score_map.get)
        max_rule_score = score_map[dominant_label]
        return {
            "wash_trade_score": wash_score,
            "rug_pull_score": rug_score,
            "mule_account_score": mule_score,
            "max_rule_score": max_rule_score,
            "dominant_rule_label": dominant_label,
        }

    def _score_wash_trade(self, event: TransactionEvent) -> float:
        direct_key = (event.from_wallet, event.to_wallet, event.token)
        reverse_key = (event.to_wallet, event.from_wallet, event.token)
        now = event.timestamp
        self._prune_pair(direct_key, now)
        self._prune_pair(reverse_key, now)

        self.pair_transfers[direct_key].append((now, event.amount))
        reverse_events = self.pair_transfers[reverse_key]
        if not reverse_events:
            return 0.0

        candidate_hits = 0
        for ts, amount in reverse_events:
            age_seconds = max((now - ts).total_seconds(), 1.0)
            amount_similarity = 1.0 - min(abs(amount - event.amount) / max(event.amount, 1.0), 1.0)
            time_factor = max(0.0, 1.0 - age_seconds / (15 * 60))
            if amount_similarity > 0.92 and time_factor > 0.0:
                candidate_hits += 1
        return min(1.0, candidate_hits / 6.0)

    def _score_rug_pull(self, wallet: str, now: datetime) -> float:
        self._prune_wallet(wallet, now)
        stats = self.wallet_stats[wallet]
        inflow_volume = sum(amount for _, amount, _ in stats.inflows)
        outflow_volume = sum(amount for _, amount, _ in stats.outflows)
        unique_in = len(stats.in_counterparty_counts)
        unique_out = len(stats.out_counterparty_counts)

        if inflow_volume <= 0 or unique_in < 8:
            return 0.0
        drain_ratio = outflow_volume / inflow_volume
        concentration = min(1.0, unique_in / 25.0)
        dispersion_penalty = 1.0 - min(1.0, unique_out / max(unique_in, 1))
        rug_score = (drain_ratio * 0.6) + (concentration * 0.3) + (dispersion_penalty * 0.1)
        return float(max(0.0, min(1.0, rug_score - 0.55)))

    def _score_mule(self, wallet: str, now: datetime) -> float:
        self._prune_wallet(wallet, now)
        stats = self.wallet_stats[wallet]
        inflow_count = len(stats.inflows)
        outflow_count = len(stats.outflows)
        if inflow_count < 6 or outflow_count < 6:
            return 0.0

        inflow_volume = sum(amount for _, amount, _ in stats.inflows)
        outflow_volume = sum(amount for _, amount, _ in stats.outflows)
        if inflow_volume <= 0:
            return 0.0

        turnover_ratio = min(inflow_volume, outflow_volume) / max(inflow_volume, outflow_volume)
        fan_score = min(1.0, (len(stats.in_counterparty_counts) + len(stats.out_counterparty_counts)) / 30.0)

        latest_in = stats.inflows[-1][0]
        latest_out = stats.outflows[-1][0]
        lag_minutes = abs((latest_out - latest_in).total_seconds()) / 60.0
        fast_turnover_score = max(0.0, 1.0 - min(lag_minutes / 20.0, 1.0))
        mule_score = turnover_ratio * 0.5 + fan_score * 0.3 + fast_turnover_score * 0.2
        return float(max(0.0, min(1.0, mule_score - 0.45)))
