from app.training.synthetic import SyntheticConfig, generate_synthetic_dataset


def test_synthetic_dataset_basic_shape_and_labels() -> None:
    transactions, labels = generate_synthetic_dataset(SyntheticConfig(num_wallets=500, num_transactions=2000, seed=7))
    assert not transactions.empty
    assert len(labels) == 500
    assert set(transactions.columns) >= {"tx_id", "from_wallet", "to_wallet", "amount", "timestamp"}
    assert labels["label"].isin([0, 1, 2, 3]).all()
