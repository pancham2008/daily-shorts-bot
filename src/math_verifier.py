"""Independent Python Dollar Math Verifier: checks arithmetic consistency on receipt/price items to prevent wrong math."""

from __future__ import annotations

import re
from typing import Any


def _extract_dollars(text: str) -> float | None:
    cleaned = str(text or "").replace(",", "")
    m = re.search(r"([+-])?\s*\$?\s*(\d+(?:\.\d{1,2})?)", cleaned)
    if not m:
        return None
    val = float(m.group(2))
    return -val if m.group(1) == "-" else val


def verify_and_fix_scene_math(scenes: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[str]]:
    """Verify 3-row price/receipt items (row0 + row1 == row2). Returns (checked_scenes, warnings)."""
    warnings: list[str] = []
    checked: list[dict[str, Any]] = []

    for sc in scenes:
        copy_sc = dict(sc)
        items = copy_sc.get("items") or []
        if isinstance(items, list) and len(items) == 3:
            v0 = _extract_dollars(items[0][1]) if len(items[0]) >= 2 else None
            v1 = _extract_dollars(items[1][1]) if len(items[1]) >= 2 else None
            v2 = _extract_dollars(items[2][1]) if len(items[2]) >= 2 else None
            # Check additive receipt pattern (e.g., BASE $5 + FEE +$2.25 = TOTAL $7.25)
            if v0 is not None and v1 is not None and v2 is not None and v0 > 0 and v1 > 0:
                expected = round(v0 + v1, 2)
                if abs(expected - v2) > 0.05 and any(
                    k in str(items[2][0]).upper() for k in ("TOTAL", "PAY", "FINAL", "REAL", "COST")
                ):
                    warnings.append(
                        f"Scene {copy_sc.get('scene_number', '?')} math mismatch: {v0} + {v1} = {expected}, got {v2} (auto-corrected)."
                    )
                    fmt = f"${expected:,.2f}" if expected % 1 else f"${int(expected):,}"
                    new_items = [list(r) for r in items]
                    new_items[2][1] = fmt
                    copy_sc["items"] = new_items
        checked.append(copy_sc)

    return checked, warnings
