from datetime import datetime, timedelta, timezone

from app.detection.rules import RuleEngine
from app.schemas import TransactionEvent


def _event(tx_id: str, src: str, dst: str, amount: float, ts: datetime, token: str = "USDT") -> TransactionEvent:
    return TransactionEvent(
        tx_id=tx_id,
        from_wallet=src,
        to_wallet=dst,
        token=token,
        amount=amount,
        timestamp=ts,
        chain="ethereum",
    )


def test_wash_trade_rule_spikes_on_roundtrip() -> None:
    engine = RuleEngine(window_minutes=30)
    now = datetime.now(tz=timezone.utc)
    first = _event("1", "A", "B", 1000.0, now, token="ETH")
    second = _event("2", "B", "A", 990.0, now + timedelta(seconds=120), token="ETH")
    engine.ingest_and_score(first)
    result = engine.ingest_and_score(second)
    assert float(result["wash_trade_score"]) > 0.0
