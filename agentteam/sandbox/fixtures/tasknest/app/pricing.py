"""Plan pricing for TaskNest subscriptions."""

PLANS = {
    "free": 0.0,
    "team": 12.0,      # USD per seat / month
    "business": 24.0,  # USD per seat / month
}


def monthly_price(plan: str, seats: int) -> float:
    """Return the monthly price before discounts."""
    if plan not in PLANS:
        raise ValueError(f"Unknown plan: {plan}")
    if seats < 1:
        raise ValueError("seats must be >= 1")
    return PLANS[plan] * seats


def apply_discount(price: float, percent: float) -> float:
    """Apply a percentage discount, e.g. percent=20 means 20% off."""
    if percent < 0 or percent > 100:
        raise ValueError("percent must be between 0 and 100")
    return round(price * (1 - percent), 2)


def annual_price(plan: str, seats: int) -> float:
    """Annual billing gets two months free."""
    return round(monthly_price(plan, seats) * 10, 2)
