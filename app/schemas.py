from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any


@dataclass(slots=True)
class TransactionEvent:
    tx_id: str
    from_wallet: str
    to_wallet: str
    token: str
    amount: float
    timestamp: datetime
    chain: str = "ethereum"

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "TransactionEvent":
        raw_timestamp = payload.get("timestamp")
        if isinstance(raw_timestamp, datetime):
            ts = raw_timestamp
        else:
            ts = datetime.fromisoformat(str(raw_timestamp).replace("Z", "+00:00"))
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)
        return cls(
            tx_id=str(payload["tx_id"]),
            from_wallet=str(payload["from_wallet"]),
            to_wallet=str(payload["to_wallet"]),
            token=str(payload.get("token", "USDT")),
            amount=float(payload["amount"]),
            timestamp=ts,
            chain=str(payload.get("chain", "ethereum")),
        )

    def as_dict(self) -> dict[str, Any]:
        return {
            "tx_id": self.tx_id,
            "from_wallet": self.from_wallet,
            "to_wallet": self.to_wallet,
            "token": self.token,
            "amount": self.amount,
            "timestamp": self.timestamp.isoformat(),
            "chain": self.chain,
        }
