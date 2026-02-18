from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from neo4j import GraphDatabase

from app.schemas import TransactionEvent


class Neo4jRepository:
    def __init__(self, uri: str, user: str, password: str) -> None:
        self.driver = GraphDatabase.driver(uri, auth=(user, password))

    def close(self) -> None:
        self.driver.close()

    def ensure_schema(self) -> None:
        with self.driver.session() as session:
            session.run("CREATE CONSTRAINT wallet_address IF NOT EXISTS FOR (w:Wallet) REQUIRE w.address IS UNIQUE")
            session.run("CREATE CONSTRAINT tx_id IF NOT EXISTS FOR (t:Transaction) REQUIRE t.tx_id IS UNIQUE")

    def upsert_transaction(self, event: TransactionEvent) -> None:
        query = """
        MERGE (src:Wallet {address: $from_wallet})
        MERGE (dst:Wallet {address: $to_wallet})
        MERGE (tx:Transaction {tx_id: $tx_id})
        ON CREATE SET tx.created_at = datetime($timestamp)
        SET tx.token = $token,
            tx.amount = $amount,
            tx.chain = $chain,
            tx.timestamp = datetime($timestamp)
        MERGE (src)-[r:SENT {tx_id: $tx_id}]->(dst)
        SET r.amount = $amount,
            r.token = $token,
            r.chain = $chain,
            r.timestamp = datetime($timestamp)
        MERGE (src)-[:INITIATED]->(tx)
        MERGE (tx)-[:RECEIVED_BY]->(dst)
        """
        with self.driver.session() as session:
            session.run(
                query,
                from_wallet=event.from_wallet,
                to_wallet=event.to_wallet,
                tx_id=event.tx_id,
                token=event.token,
                amount=event.amount,
                chain=event.chain,
                timestamp=event.timestamp.isoformat(),
            )

    def fetch_recent_edges(self, minutes: int = 30, limit: int = 50000) -> list[dict[str, Any]]:
        cutoff = datetime.now(tz=timezone.utc) - timedelta(minutes=minutes)
        query = """
        MATCH (src:Wallet)-[r:SENT]->(dst:Wallet)
        WHERE r.timestamp >= datetime($cutoff)
        RETURN src.address AS from_wallet,
               dst.address AS to_wallet,
               r.amount AS amount,
               r.token AS token,
               r.timestamp AS timestamp,
               r.tx_id AS tx_id
        ORDER BY r.timestamp DESC
        LIMIT $limit
        """
        with self.driver.session() as session:
            records = session.run(query, cutoff=cutoff.isoformat(), limit=limit)
            return [record.data() for record in records]
