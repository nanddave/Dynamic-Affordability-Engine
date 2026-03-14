from __future__ import annotations

import json
from pathlib import Path

from backend.app.models import CardInfo


UNKNOWN_CARD = CardInfo(
    bank_name="UNKNOWN",
    card_type="UNKNOWN",
    card_tier="UNKNOWN",
    card_network="UNKNOWN",
)


class BinLookup:
    def __init__(self, fixture_path: Path) -> None:
        payload = json.loads(Path(fixture_path).read_text())
        self._rows = {row["bin_prefix"]: row for row in payload}

    def resolve(self, bin_number: str) -> CardInfo:
        row = self._rows.get(bin_number[:6])
        if row is None:
            return UNKNOWN_CARD
        return CardInfo(
            bank_name=row["bank_name"],
            card_type=row["card_type"],
            card_tier=row["card_tier"],
            card_network=row["card_network"],
        )
