"""All dates, tiers and refund maths. No LLM here."""
from datetime import date


def evaluate(order, account, ship, refunded, past_refunds, reason="other", today=None):
    today = today or date.today()

    def out(decision, why, cites, cents=0):
        return dict(decision=decision, why=why, cites=cites, amount_cents=cents)

    if refunded:
        return out("deny", "This order was already refunded.", ["Refund Policy §3"])
    amt = order["amount_cents"]
    review = amt > 100000 or account["flagged"] or past_refunds >= 3
    if review:
        return out("escalate", "This needs manual review.", ["Fraud Escalation §1"])
    if ship == "shipped":
        return out(
            "allow",
            "Not delivered yet: cancel shipment, full refund.",
            ["Shipping and SLA §2"],
            amt,
        )
    if ship != "delivered":
        return out("escalate", f"Shipment status is {ship}.", ["Shipping and SLA §2"])
    days = (today - date.fromisoformat(order["delivered"])).days
    defective = reason == "defective"
    if order["final_sale"] and not defective:
        return out("deny", "Final sale item.", ["Final Sale Items §1"])
    window, cite = 30, "Refund Policy §1"
    if order["category"] == "electronics" and order["ordered"] >= "2026-10-01":
        window, cite = 15, "Addendum 2026-10-01 §1"
    elif account["region"] == "EU" and order["category"] != "electronics":
        window, cite = 45, "Regional Exceptions §1"
    if defective:
        window, cite = 365, "Warranty §1"
    if days > window:
        return out(
            "deny",
            f"Delivered {days} days ago; window is {window} days.",
            [cite],
        )
    cites, fee, note = [cite], 0, "No restocking fee."
    if days > 14 and not defective:
        if account["tier"] == "enterprise":
            cites.append("Account Tier Rules §1")
        else:
            fee, note = amt * 10 // 100, "10% restocking fee applied."
            cites.append("Refund Policy §2")
    return out(
        "allow",
        f"Delivered {days} days ago, within {window} days. {note}",
        cites,
        amt - fee,
    )
