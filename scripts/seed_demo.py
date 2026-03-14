from __future__ import annotations

import argparse
import sqlite3
from pathlib import Path

from backend.app.store import SessionStore


REASONINGS = [
    "HDFC PREMIUM, Rs45K cart: 12-month selected - Rs3,750/mo sits below psychological Rs4,000 threshold.",
    "ICICI GOLD, Rs18K cart: No-cost 6-month prioritised - zero interest matches mid-value cart profile.",
    "HDFC PREMIUM, Rs18K cart: 6-month No-Cost over 3-month despite equal score - lower monthly commitment preferred.",
]


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[1]


def _count_sessions(db_path: Path) -> int:
    if not db_path.exists():
        return 0
    with sqlite3.connect(db_path) as conn:
        row = conn.execute("SELECT COUNT(*) FROM sessions").fetchone()
    return int(row[0]) if row else 0


def _build_ranked_offers(bank_name: str, index: int) -> list[dict]:
    if bank_name == "HDFC BANK":
        if index % 3 == 0:
            return [
                {"issuer_name": "HDFC BANK", "tenure_in_month": 12, "rank": 1, "default_rank": 4, "score": 94.2},
                {"issuer_name": "HDFC BANK", "tenure_in_month": 6, "rank": 2, "default_rank": 3, "score": 91.6},
                {"issuer_name": "BAJAJ FINSERV", "tenure_in_month": 6, "rank": 3, "default_rank": 1, "score": 32.0},
            ]
        return [
            {"issuer_name": "HDFC BANK", "tenure_in_month": 6, "rank": 1, "default_rank": 3, "score": 95.5},
            {"issuer_name": "HDFC BANK", "tenure_in_month": 3, "rank": 2, "default_rank": 2, "score": 65.0},
            {"issuer_name": "BAJAJ FINSERV", "tenure_in_month": 6, "rank": 3, "default_rank": 1, "score": 32.0},
        ]
    if bank_name == "ICICI BANK":
        return [
            {"issuer_name": "ICICI BANK", "tenure_in_month": 6, "rank": 1, "default_rank": 2, "score": 92.2},
            {"issuer_name": "ICICI BANK", "tenure_in_month": 12, "rank": 2, "default_rank": 3, "score": 58.1},
            {"issuer_name": "BAJAJ FINSERV", "tenure_in_month": 6, "rank": 3, "default_rank": 1, "score": 28.0},
        ]
    return [
        {"issuer_name": "AXIS BANK", "tenure_in_month": 6, "rank": 1, "default_rank": 2, "score": 88.3},
        {"issuer_name": "BAJAJ FINSERV", "tenure_in_month": 6, "rank": 2, "default_rank": 1, "score": 25.0},
    ]


def seed_demo(db_path: Path) -> int:
    store = SessionStore(db_path)
    existing_sessions = _count_sessions(db_path)
    if existing_sessions > 10:
        return existing_sessions

    specs = [
        ("HDFC BANK", "CREDIT", "PREMIUM", "ELECTRONICS", "401200", 30, 15),
        ("ICICI BANK", "CREDIT", "GOLD", "ELECTRONICS", "437551", 10, 5),
        ("AXIS BANK", "DEBIT", "CLASSIC", "ELECTRONICS", "411111", 5, 2),
    ]

    llm_budget = 8
    session_counter = 1
    for bank_name, card_type, card_tier, merchant_category, bin_prefix, total_count, emi_count in specs:
        for index in range(total_count):
            session_id = f"demo-seed-{session_counter:03d}"
            cart_total_paisa = [700_000, 1_800_000, 4_500_000][index % 3]
            llm_invoked = llm_budget > 0 and (index % 2 == 0)
            llm_reasoning = REASONINGS[index % len(REASONINGS)] if llm_invoked else None
            ranked_offers = _build_ranked_offers(bank_name, index)
            store.create_session(
                {
                    "session_id": session_id,
                    "merchant_id": "demo-electronics-001",
                    "merchant_category": merchant_category,
                    "bin_prefix": bin_prefix,
                    "bank_name": bank_name,
                    "card_type": card_type,
                    "card_tier": card_tier,
                    "cart_total_paisa": cart_total_paisa,
                    "device_type": "DESKTOP",
                    "hour_of_day": 10 + (index % 10),
                    "ranked_offers": ranked_offers,
                    "fallback_mode": False,
                    "llm_invoked": llm_invoked,
                    "llm_reasoning": llm_reasoning,
                }
            )
            if llm_invoked:
                llm_budget -= 1

            payment_method_used = "EMI" if index < emi_count else "FULL"
            selected_offer = ranked_offers[0]
            if payment_method_used == "EMI" and index % 5 == 0:
                selected_offer = ranked_offers[-1]
            store.log_outcome(
                {
                    "session_id": session_id,
                    "offer_selected_rank": selected_offer["rank"] if payment_method_used == "EMI" else None,
                    "offer_selected_issuer": selected_offer["issuer_name"] if payment_method_used == "EMI" else None,
                    "offer_selected_tenure": selected_offer["tenure_in_month"] if payment_method_used == "EMI" else None,
                    "payment_method_used": payment_method_used,
                }
            )
            session_counter += 1

    return _count_sessions(db_path)


def main() -> int:
    parser = argparse.ArgumentParser(description="Seed demo sessions and outcomes into demo.sqlite3.")
    parser.add_argument(
        "--db-path",
        default=str(_repo_root() / "demo.sqlite3"),
        help="Path to the SQLite database to seed.",
    )
    args = parser.parse_args()
    db_path = Path(args.db_path)
    seeded_count = seed_demo(db_path)
    print(f"Demo seed complete. Sessions in database: {seeded_count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
