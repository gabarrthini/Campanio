def _overlap(a: list[str], b: list[str]) -> list[str]:
    b_lower = {x.lower() for x in b}
    return [x for x in a if x.lower() in b_lower]


def compute_match(viewer: dict, target: dict) -> dict:
    """Compute Campanio match score (0-99) and common tags between two user profiles."""
    score = 0.0
    common: list[str] = []

    weights = [
        ("interests", 25, True),
        ("goals", 25, True),
        ("skills", 15, True),
        ("looking_for", 10, False),
    ]
    for key, weight, include_in_common in weights:
        a = viewer.get(key) or []
        b = target.get(key) or []
        ov = _overlap(a, b)
        denom = max(len(a), len(b))
        if ov and denom > 0:
            score += weight * len(ov) / denom
            if include_in_common:
                common.extend(ov)

    if viewer.get("level") and viewer.get("level") == target.get("level"):
        score += 10
    if viewer.get("dept") and viewer.get("dept", "").lower() == (target.get("dept") or "").lower():
        score += 10
    if viewer.get("year") and viewer.get("year") == target.get("year"):
        score += 5

    pct = min(99, round(score))
    return {"pct": pct, "common": common}
