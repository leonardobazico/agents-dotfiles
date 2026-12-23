from __future__ import annotations

VALID_TIERS = ("must-run", "agent-verified", "spot-check", "post-action")


class SpecValidationError(ValueError):
    pass


def validate_verifications(
    raw_items: list[dict], head_ref: str, step_ids: set[str]
) -> list[dict]:
    seen_ids: set[str] = set()
    built: list[dict] = []
    for idx, item in enumerate(raw_items):
        tier = item.get("tier")
        if tier not in VALID_TIERS:
            raise SpecValidationError(f"Verification #{idx + 1} invalid tier: {tier!r}")
        for req in ("id", "title", "why", "who", "command", "expected"):
            if not str(item.get(req) or "").strip():
                raise SpecValidationError(f"Verification #{idx + 1} missing '{req}'.")
        vid = str(item["id"])
        if vid in seen_ids:
            raise SpecValidationError(f"Duplicate verification id: {vid!r}")
        seen_ids.add(vid)
        step_id = item.get("stepId")
        if step_id is not None and step_id not in step_ids:
            raise SpecValidationError(
                f"Verification {vid!r} references unknown stepId: {step_id!r}"
            )
        observed = item.get("observed")
        if tier == "agent-verified" and not str(observed or "").strip():
            raise SpecValidationError(
                f"agent-verified check {vid!r} requires 'observed'."
            )
        keys = ("id", "tier", "stepId", "title", "why", "who", "command", "expected")
        entry = {k: item.get(k) for k in keys}
        entry["observed"] = observed
        entry["verifiedAt"] = item.get("verifiedAt") or (
            head_ref if tier == "agent-verified" else None
        )
        built.append(entry)
    return built


def validate_id_items(items: list[dict], kind: str, required_field: str) -> list[dict]:
    seen: set[str] = set()
    for idx, entry in enumerate(items):
        item_id = str(entry.get("id") or "").strip()
        if not item_id or item_id in seen:
            raise SpecValidationError(f"{kind} #{idx + 1} missing or duplicate 'id'.")
        if not str(entry.get(required_field) or "").strip():
            raise SpecValidationError(f"{kind} {item_id!r} missing '{required_field}'.")
        seen.add(item_id)
    return items
