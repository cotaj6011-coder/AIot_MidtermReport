"""Vehicle eligibility and hourly-budget constraints are independent of ranking."""
from __future__ import annotations

import re


def hourly_fee(text: str, vehicle: str = "car") -> dict:
    result = {"value": None, "evidence_class": "Unknown", "raw_text": text, "unit": "TWD/hour"}
    if not text: return result
    # A motorcycle rate cannot be applied to cars, or vice versa.
    if vehicle == "motorcycle":
        match = re.search(r"機車[：:]?([^。；]*)(?:[。；]|$)", text)
        if not match: return result
        text = match.group(1)
    else:
        text = re.split(r"機車|大客車|大型車", text)[0]
    if text.strip() in {"免費", "未收費", "免收費"}:
        return {**result, "value": 0, "evidence_class": "Observed", "basis": "official_free"}
    # Parse only explicitly stated hourly/half-hour rates, never monthly/daily amounts.
    rates = [float(value) * (2 if unit in {"30分鐘", "半小時"} else 1)
             for value, unit in re.findall(r"(\d+(?:\.\d+)?)元\s*[/／]\s*(30分鐘|半小時|小時|時)", text)]
    rates += [float(value) for value in re.findall(r"每小時(?:新[臺台]幣)?\s*(\d+(?:\.\d+)?)元", text)]
    if not rates: return result
    # Complex discounts, periods and progressive pricing are retained in raw_text.
    # The maximum stated hourly rate is a conservative estimate, not a bill quote.
    return {**result, "value": max(rates), "evidence_class": "Estimated", "basis": "maximum_stated_hourly_rate"}


def budget_status(fee: dict, maximum: float | None) -> str:
    if maximum is None: return "NOT_REQUESTED"
    if fee["value"] is None: return "UNKNOWN_NOT_VERIFIED"
    return "WITHIN_BUDGET" if fee["value"] <= maximum else "OVER_BUDGET"
