from __future__ import annotations

import json
import sys
from typing import Any

from fastapi.testclient import TestClient

from backend.app.main import create_app


SCENARIOS = [
    {
        "label": "HDFC credit",
        "bin": "401200",
        "merchant_id": "demo-electronics-001",
        "merchant_category": "ELECTRONICS",
        "cart_total_paisa": 1_800_000,
        "product_code": "LAPTOP-123",
    },
    {
        "label": "ICICI credit",
        "bin": "512345",
        "merchant_id": "demo-electronics-001",
        "merchant_category": "ELECTRONICS",
        "cart_total_paisa": 1_800_000,
        "product_code": "PHONE-456",
    },
    {
        "label": "Axis debit",
        "bin": "411111",
        "merchant_id": "demo-electronics-001",
        "merchant_category": "ELECTRONICS",
        "cart_total_paisa": 1_800_000,
        "product_code": "TABLET-789",
    },
]


def _rank_payload(index: int, scenario: dict[str, Any]) -> dict[str, Any]:
    return {
        "bin": scenario["bin"],
        "cart_total_paisa": scenario["cart_total_paisa"],
        "merchant_id": scenario["merchant_id"],
        "merchant_category": scenario["merchant_category"],
        "device_type": "DESKTOP",
        "session_id": f"smoke-session-{index}",
        "hour_of_day": 14,
        "product_details": [
            {
                "product_code": scenario["product_code"],
                "product_amount": scenario["cart_total_paisa"],
            }
        ],
    }


def main() -> int:
    client = TestClient(create_app())
    config_status = client.get("/api/config/status")
    config_body = config_status.json()
    print("Config status:")
    print(json.dumps(config_body, indent=2))

    had_live_success = False
    print("\nRank-offer smoke results:")
    for index, scenario in enumerate(SCENARIOS, start=1):
        response = client.post("/api/rank-offers", json=_rank_payload(index, scenario))
        response.raise_for_status()
        body = response.json()
        ranked_offers = body.get("ranked_offers", [])
        top_offer = ranked_offers[0] if ranked_offers else None
        summary = {
            "label": scenario["label"],
            "source": body.get("source"),
            "fallback": body.get("fallback"),
            "offer_count": len(ranked_offers),
            "top_offer": (
                {
                    "issuer_name": top_offer["issuer_name"],
                    "tenure_in_month": top_offer["tenure_in_month"],
                    "score": top_offer["score"],
                }
                if top_offer
                else None
            ),
            "llm_invoked": body.get("llm_invoked"),
            "llm_reasoning": body.get("llm_reasoning"),
        }
        print(json.dumps(summary, indent=2))
        if body.get("source") == "live" and not body.get("fallback") and ranked_offers:
            had_live_success = True

    if had_live_success:
        print("\nSmoke check reached live Pine offers for at least one scenario.")
        return 0

    print("\nSmoke check did not reach non-fallback live Pine offers.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
