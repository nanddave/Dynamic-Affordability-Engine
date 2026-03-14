from __future__ import annotations

import json
import sqlite3
from datetime import date
from pathlib import Path

from backend.app.models import CheckoutOrderStatus, HistoricalRate, WebhookEventRecord


class SessionStore:
    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)
        self.fail_on_outcome = False
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _initialize(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS sessions (
                    session_id TEXT PRIMARY KEY,
                    merchant_id TEXT NOT NULL,
                    merchant_category TEXT NOT NULL,
                    bin_prefix TEXT NOT NULL,
                    bank_name TEXT NOT NULL,
                    card_type TEXT NOT NULL,
                    card_tier TEXT NOT NULL,
                    cart_total_paisa INTEGER NOT NULL,
                    device_type TEXT NOT NULL,
                    hour_of_day INTEGER,
                    ranked_offers_json TEXT NOT NULL,
                    fallback_mode INTEGER NOT NULL,
                    llm_invoked INTEGER NOT NULL DEFAULT 0,
                    llm_reasoning TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS outcomes (
                    outcome_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    offer_selected_rank INTEGER,
                    offer_selected_issuer TEXT,
                    offer_selected_tenure INTEGER,
                    payment_method_used TEXT NOT NULL,
                    logged_at TEXT DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS historical_rates (
                    bin_prefix TEXT NOT NULL,
                    bank_name TEXT NOT NULL,
                    merchant_category TEXT NOT NULL,
                    tenure_in_month INTEGER NOT NULL,
                    conversion_rate REAL NOT NULL
                );

                CREATE UNIQUE INDEX IF NOT EXISTS historical_rates_unique_idx
                ON historical_rates (bin_prefix, bank_name, merchant_category, tenure_in_month);

                CREATE TABLE IF NOT EXISTS checkout_orders (
                    order_id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    merchant_order_reference TEXT NOT NULL,
                    status TEXT NOT NULL,
                    source TEXT NOT NULL,
                    fallback INTEGER NOT NULL,
                    reason TEXT,
                    selected_offer_id TEXT NOT NULL,
                    selected_offer_issuer TEXT NOT NULL,
                    selected_offer_tenure INTEGER NOT NULL,
                    payment_id TEXT,
                    payment_status TEXT,
                    challenge_url TEXT,
                    redirect_url TEXT,
                    raw_json TEXT NOT NULL,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS webhook_events (
                    webhook_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    order_id TEXT,
                    event_type TEXT NOT NULL,
                    status TEXT,
                    signature_valid INTEGER NOT NULL,
                    source TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    headers_json TEXT NOT NULL,
                    received_at TEXT DEFAULT CURRENT_TIMESTAMP
                );
                """
            )
            self._ensure_column(conn, "sessions", "hour_of_day", "INTEGER")
            self._ensure_column(conn, "sessions", "llm_invoked", "INTEGER NOT NULL DEFAULT 0")

    def _ensure_column(self, conn: sqlite3.Connection, table_name: str, column_name: str, column_sql: str) -> None:
        columns = {row["name"] for row in conn.execute(f"PRAGMA table_info({table_name})").fetchall()}
        if column_name not in columns:
            conn.execute(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {column_sql}")

    def seed_historical_rates(self, rates: list[HistoricalRate]) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM historical_rates")
            conn.executemany(
                """
                INSERT OR REPLACE INTO historical_rates (
                    bin_prefix, bank_name, merchant_category, tenure_in_month, conversion_rate
                ) VALUES (?, ?, ?, ?, ?)
                """,
                [
                    (
                        rate.bin_prefix,
                        rate.bank_name,
                        rate.merchant_category,
                        rate.tenure_in_month,
                        rate.conversion_rate,
                    )
                    for rate in rates
                ],
            )

    def create_session(self, session_record: dict) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO sessions (
                    session_id, merchant_id, merchant_category, bin_prefix, bank_name,
                    card_type, card_tier, cart_total_paisa, device_type, hour_of_day,
                    ranked_offers_json, fallback_mode, llm_invoked, llm_reasoning
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(session_id) DO UPDATE SET
                    merchant_id = excluded.merchant_id,
                    merchant_category = excluded.merchant_category,
                    bin_prefix = excluded.bin_prefix,
                    bank_name = excluded.bank_name,
                    card_type = excluded.card_type,
                    card_tier = excluded.card_tier,
                    cart_total_paisa = excluded.cart_total_paisa,
                    device_type = excluded.device_type,
                    hour_of_day = excluded.hour_of_day,
                    ranked_offers_json = excluded.ranked_offers_json,
                    fallback_mode = excluded.fallback_mode,
                    llm_invoked = excluded.llm_invoked,
                    llm_reasoning = excluded.llm_reasoning
                """,
                (
                    session_record["session_id"],
                    session_record["merchant_id"],
                    session_record["merchant_category"],
                    session_record["bin_prefix"],
                    session_record["bank_name"],
                    session_record["card_type"],
                    session_record["card_tier"],
                    session_record["cart_total_paisa"],
                    session_record["device_type"],
                    session_record.get("hour_of_day"),
                    json.dumps(session_record["ranked_offers"]),
                    int(session_record["fallback_mode"]),
                    int(session_record.get("llm_invoked", False)),
                    session_record.get("llm_reasoning"),
                ),
            )

    def log_outcome(self, outcome_record: dict) -> None:
        if self.fail_on_outcome:
            raise RuntimeError("simulated outcome failure")
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO outcomes (
                    session_id, offer_selected_rank, offer_selected_issuer,
                    offer_selected_tenure, payment_method_used
                ) VALUES (?, ?, ?, ?, ?)
                """,
                (
                    outcome_record["session_id"],
                    outcome_record.get("offer_selected_rank"),
                    outcome_record.get("offer_selected_issuer"),
                    outcome_record.get("offer_selected_tenure"),
                    outcome_record["payment_method_used"],
                ),
            )

    def upsert_checkout_order(self, order_status: CheckoutOrderStatus) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO checkout_orders (
                    order_id, session_id, merchant_order_reference, status, source, fallback, reason,
                    selected_offer_id, selected_offer_issuer, selected_offer_tenure, payment_id, payment_status,
                    challenge_url, redirect_url, raw_json, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(order_id) DO UPDATE SET
                    session_id = excluded.session_id,
                    merchant_order_reference = excluded.merchant_order_reference,
                    status = excluded.status,
                    source = excluded.source,
                    fallback = excluded.fallback,
                    reason = excluded.reason,
                    selected_offer_id = excluded.selected_offer_id,
                    selected_offer_issuer = excluded.selected_offer_issuer,
                    selected_offer_tenure = excluded.selected_offer_tenure,
                    payment_id = excluded.payment_id,
                    payment_status = excluded.payment_status,
                    challenge_url = excluded.challenge_url,
                    redirect_url = excluded.redirect_url,
                    raw_json = excluded.raw_json,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (
                    order_status.order_id,
                    order_status.session_id,
                    order_status.merchant_order_reference,
                    order_status.status,
                    order_status.source,
                    int(order_status.fallback),
                    order_status.reason,
                    order_status.selected_offer_id,
                    order_status.selected_offer_issuer,
                    order_status.selected_offer_tenure,
                    order_status.payment_id,
                    order_status.payment_status,
                    order_status.challenge_url,
                    order_status.redirect_url,
                    json.dumps(order_status.raw or {}),
                ),
            )

    def get_checkout_order(self, order_id: str) -> CheckoutOrderStatus | None:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT
                    order_id, session_id, merchant_order_reference, status, source, fallback, reason,
                    selected_offer_id, selected_offer_issuer, selected_offer_tenure, payment_id, payment_status,
                    challenge_url, redirect_url, raw_json
                FROM checkout_orders
                WHERE order_id = ?
                """,
                (order_id,),
            ).fetchone()
        if row is None:
            return None
        return CheckoutOrderStatus(
            order_id=row["order_id"],
            session_id=row["session_id"],
            merchant_order_reference=row["merchant_order_reference"],
            status=row["status"],
            source=row["source"],
            fallback=bool(row["fallback"]),
            reason=row["reason"],
            selected_offer_id=row["selected_offer_id"],
            selected_offer_issuer=row["selected_offer_issuer"],
            selected_offer_tenure=row["selected_offer_tenure"],
            payment_id=row["payment_id"],
            payment_status=row["payment_status"],
            challenge_url=row["challenge_url"],
            redirect_url=row["redirect_url"],
            raw=json.loads(row["raw_json"]),
        )

    def log_webhook_event(self, event_record: WebhookEventRecord) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO webhook_events (
                    order_id, event_type, status, signature_valid, source, payload_json, headers_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    event_record.order_id,
                    event_record.event_type,
                    event_record.status,
                    int(event_record.signature_valid),
                    event_record.source,
                    json.dumps(event_record.payload),
                    json.dumps(event_record.headers),
                ),
            )

    def get_recent_webhook_events(self, limit: int = 10) -> list[WebhookEventRecord]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT order_id, event_type, status, signature_valid, source, payload_json, headers_json
                FROM webhook_events
                ORDER BY webhook_id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [
            WebhookEventRecord(
                order_id=row["order_id"],
                event_type=row["event_type"],
                status=row["status"],
                signature_valid=bool(row["signature_valid"]),
                source=row["source"],
                payload=json.loads(row["payload_json"]),
                headers=json.loads(row["headers_json"]),
            )
            for row in rows
        ]

    def get_historical_rates(self, bin_prefix: str, merchant_category: str) -> list[HistoricalRate]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT bin_prefix, bank_name, merchant_category, tenure_in_month, conversion_rate
                FROM historical_rates
                WHERE bin_prefix = ? AND merchant_category = ?
                """,
                (bin_prefix[:4], merchant_category),
            ).fetchall()
        return [
            HistoricalRate(
                bin_prefix=row["bin_prefix"],
                bank_name=row["bank_name"],
                merchant_category=row["merchant_category"],
                tenure_in_month=row["tenure_in_month"],
                conversion_rate=row["conversion_rate"],
            )
            for row in rows
        ]

    def get_analytics_summary(self) -> dict:
        with self._connect() as conn:
            total_sessions = conn.execute("SELECT COUNT(*) FROM sessions").fetchone()[0]
            fallback_sessions = conn.execute(
                "SELECT COUNT(*) FROM sessions WHERE fallback_mode = 1"
            ).fetchone()[0]
            llm_sessions = conn.execute(
                "SELECT COUNT(*) FROM sessions WHERE llm_invoked = 1"
            ).fetchone()[0]
            emi_conversions = conn.execute(
                "SELECT COUNT(*) FROM outcomes WHERE payment_method_used = 'EMI'"
            ).fetchone()[0]
            score_rows = conn.execute("SELECT ranked_offers_json FROM sessions").fetchall()
            top_offer_row = conn.execute(
                """
                SELECT offer_selected_issuer, offer_selected_tenure, COUNT(*) AS count
                FROM outcomes
                WHERE payment_method_used = 'EMI'
                GROUP BY offer_selected_issuer, offer_selected_tenure
                ORDER BY count DESC, offer_selected_issuer ASC
                LIMIT 1
                """
            ).fetchone()
            reasoning_rows = conn.execute(
                """
                SELECT llm_reasoning
                FROM sessions
                WHERE llm_reasoning IS NOT NULL AND llm_reasoning != ''
                ORDER BY datetime(created_at) DESC, session_id DESC
                LIMIT 5
                """
            ).fetchall()
            period_row = conn.execute(
                "SELECT MIN(date(created_at)) AS min_day, MAX(date(created_at)) AS max_day FROM sessions"
            ).fetchone()
            latest_outcome_rows = conn.execute(
                """
                SELECT
                    o.session_id,
                    o.payment_method_used,
                    o.offer_selected_issuer,
                    o.offer_selected_tenure,
                    s.ranked_offers_json
                FROM outcomes o
                INNER JOIN (
                    SELECT session_id, MAX(outcome_id) AS latest_outcome_id
                    FROM outcomes
                    GROUP BY session_id
                ) latest ON latest.latest_outcome_id = o.outcome_id
                INNER JOIN sessions s ON s.session_id = o.session_id
                """
            ).fetchall()
            recent_rows = conn.execute(
                """
                SELECT session_id, merchant_id, bank_name, ranked_offers_json, fallback_mode, hour_of_day, llm_invoked
                FROM sessions
                ORDER BY datetime(created_at) DESC, session_id DESC
                LIMIT 5
                """
            ).fetchall()

        top_offer = (
            {
                "issuer": top_offer_row["offer_selected_issuer"],
                "tenure": top_offer_row["offer_selected_tenure"],
            }
            if top_offer_row
            else None
        )
        rank_1_scores: list[float] = []
        for row in score_rows:
            ranked_offers = json.loads(row["ranked_offers_json"])
            if ranked_offers and ranked_offers[0].get("score") is not None:
                rank_1_scores.append(float(ranked_offers[0]["score"]))

        period_days = 0
        if period_row["min_day"] and period_row["max_day"]:
            min_day = date.fromisoformat(period_row["min_day"])
            max_day = date.fromisoformat(period_row["max_day"])
            period_days = (max_day - min_day).days + 1

        personalized_emi_outcomes = 0
        default_order_emi_outcomes = 0
        switched_offer_outcomes = 0
        for row in latest_outcome_rows:
            if row["payment_method_used"] != "EMI":
                continue

            personalized_emi_outcomes += 1
            selected_default_rank = None
            for offer in json.loads(row["ranked_offers_json"]):
                if (
                    offer.get("issuer_name") == row["offer_selected_issuer"]
                    and offer.get("tenure_in_month") == row["offer_selected_tenure"]
                ):
                    selected_default_rank = offer.get("default_rank")
                    break

            if selected_default_rank == 1:
                default_order_emi_outcomes += 1
            if selected_default_rank and selected_default_rank > 1:
                switched_offer_outcomes += 1

        personalized_emi_rate = round(personalized_emi_outcomes / total_sessions, 4) if total_sessions else 0.0
        default_order_emi_rate = round(default_order_emi_outcomes / total_sessions, 4) if total_sessions else 0.0

        return {
            "total_sessions": total_sessions,
            "emi_conversion_rate": round(emi_conversions / total_sessions, 4) if total_sessions else 0.0,
            "top_converting_offer": top_offer,
            "fallback_rate": round(fallback_sessions / total_sessions, 4) if total_sessions else 0.0,
            "avg_score_rank1": round(sum(rank_1_scores) / len(rank_1_scores), 2) if rank_1_scores else 0.0,
            "llm_invocation_rate": round(llm_sessions / total_sessions, 4) if total_sessions else 0.0,
            "period_days": period_days,
            "before_after_benchmark": {
                "personalized_emi_rate": personalized_emi_rate,
                "default_order_emi_rate": default_order_emi_rate,
                "uplift_rate": round(personalized_emi_rate - default_order_emi_rate, 4),
                "switched_offer_rate": (
                    round(switched_offer_outcomes / personalized_emi_outcomes, 4)
                    if personalized_emi_outcomes
                    else 0.0
                ),
                "sample_size": len(latest_outcome_rows),
            },
            "sample_reasonings": [row["llm_reasoning"] for row in reasoning_rows],
            "recent_sessions": [
                {
                    "session_id": row["session_id"],
                    "merchant_id": row["merchant_id"],
                    "bank_name": row["bank_name"],
                    "fallback_mode": bool(row["fallback_mode"]),
                    "hour_of_day": row["hour_of_day"],
                    "llm_invoked": bool(row["llm_invoked"]),
                    "ranked_offers": json.loads(row["ranked_offers_json"]),
                }
                for row in recent_rows
            ],
        }
