from app.schemas import TransactionEvent


def test_transaction_event_from_dict_parses_zulu_timestamp() -> None:
    payload = {
        "tx_id": "tx_1",
        "from_wallet": "0xabc",
        "to_wallet": "0xdef",
        "token": "USDT",
        "amount": 12.5,
        "timestamp": "2026-01-15T12:34:56Z",
        "chain": "ethereum",
    }
    event = TransactionEvent.from_dict(payload)
    assert event.tx_id == "tx_1"
    assert event.timestamp.tzinfo is not None
    assert event.as_dict()["timestamp"].endswith("+00:00")
