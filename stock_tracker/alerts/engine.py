"""Alert evaluation engine with cooldowns, alert_history persistence, and Telegram/Discord webhooks."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

import requests

from stock_tracker.logging_config import get_logger
from stock_tracker.storage.repositories import StockRepository

logger = get_logger(__name__)


class AlertEngine:
    """Evaluates active alerts against live quotes and logs triggers."""

    def __init__(self, repo: StockRepository) -> None:
        self.repo = repo

    def evaluate(self, quotes: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
        alerts = self.repo.list_alerts()
        triggered_events: list[dict[str, Any]] = []
        now = datetime.now()

        for a in alerts:
            if a.get("triggered"):
                last_ts = a.get("last_triggered_at")
                if not last_ts:
                    continue
                try:
                    if now - datetime.fromisoformat(last_ts) < timedelta(minutes=int(a.get("cooldown_mins", 60))):
                        continue
                except Exception:
                    continue

            sym = a["symbol"]
            q = quotes.get(sym)
            if not q:
                continue

            price = float(q["price"])
            chg_pct = float(q.get("change_pct") or 0.0)
            cond = a["condition"]
            target = float(a["target_price"])

            hit = (
                (cond == "Above" and price >= target)
                or (cond == "Below" and price <= target)
                or (cond == "Change >= %" and abs(chg_pct) >= target)
            )
            if hit:
                self.repo.mark_alert_triggered(a, price)
                event = {
                    "symbol": sym,
                    "condition": cond,
                    "target_price": target,
                    "triggered_price": price,
                    "message": f"ALERT: {sym} hit ₹{price:,.2f} ({cond} {target:,.2f})",
                    "ts": now.isoformat(timespec="seconds"),
                }
                triggered_events.append(event)
                self._dispatch_webhooks(event["message"])

        return triggered_events

    def _dispatch_webhooks(self, message: str) -> None:
        settings = self.repo.get_settings()
        tg_token = str(settings.get("telegram_bot_token") or "").strip()
        tg_chat = str(settings.get("telegram_chat_id") or "").strip()
        webhook = str(settings.get("webhook_url") or "").strip()

        if tg_token and tg_chat:
            try:
                requests.post(
                    f"https://api.telegram.org/bot{tg_token}/sendMessage",
                    json={"chat_id": tg_chat, "text": message},
                    timeout=4,
                )
            except Exception as exc:
                logger.warning("Telegram webhook dispatch failed: %s", exc)

        if webhook:
            try:
                requests.post(webhook, json={"content": message, "text": message}, timeout=4)
            except Exception as exc:
                logger.warning("Webhook dispatch failed: %s", exc)
