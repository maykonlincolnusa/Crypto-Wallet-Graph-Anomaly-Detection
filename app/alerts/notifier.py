from __future__ import annotations

import json
from typing import Any

import requests

from app.config import Settings


class AlertNotifier:
    def __init__(self, settings: Settings, timeout_seconds: int = 5) -> None:
        self.settings = settings
        self.timeout_seconds = timeout_seconds

    def notify(self, payload: dict[str, Any]) -> None:
        message = self._format_message(payload)
        self._notify_telegram(message)
        self._notify_slack(message)

    def _notify_telegram(self, text: str) -> None:
        if not self.settings.telegram_bot_token or not self.settings.telegram_chat_id:
            return
        url = f"https://api.telegram.org/bot{self.settings.telegram_bot_token}/sendMessage"
        requests.post(
            url,
            json={"chat_id": self.settings.telegram_chat_id, "text": text},
            timeout=self.timeout_seconds,
        )

    def _notify_slack(self, text: str) -> None:
        if not self.settings.slack_webhook_url:
            return
        requests.post(
            self.settings.slack_webhook_url,
            data=json.dumps({"text": text}),
            headers={"Content-Type": "application/json"},
            timeout=self.timeout_seconds,
        )

    @staticmethod
    def _format_message(payload: dict[str, Any]) -> str:
        return (
            "[ALERT] Wallet anomaly detected\n"
            f"tx_id: {payload['tx_id']}\n"
            f"from: {payload['from_wallet']}\n"
            f"to: {payload['to_wallet']}\n"
            f"score: {payload['score']:.3f}\n"
            f"model_label: {payload['model_label']}\n"
            f"rule_label: {payload['rule_label']}\n"
            f"token: {payload['token']}\n"
            f"amount: {payload['amount']:.4f}\n"
            f"timestamp: {payload['timestamp']}"
        )
