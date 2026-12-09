LEVELS = ("none", "wrangler", "lead")


def compute_status(participants):
    has_lead = any(p["level"] == "lead" for p in participants)
    return "confirmed" if len(participants) >= 3 and has_lead else "unconfirmed"


def can_join(level):
    return level in ("wrangler", "lead")
