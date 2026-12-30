import glob
import math
import re
import time
import uuid
from collections import Counter
from typing import Any, Literal
from . import db, rules

SECTIONS = []
for f in sorted(glob.glob("policies/*.md")):
    title, *parts = open(f, encoding="utf-8").read().split("\n## ")
    for s in parts:
        head, body = s.split("\n", 1)
        SECTIONS.append(
            (f"{title.strip('# \n')} §{head.split()[0]}", head + " " + body.strip())
        )
STOP = set(
    "a an the is are do does i you we my your can what how of to for in on and with it be me if after under".split()
)


def words(t):
    return [
        w.rstrip("s")
        for w in re.findall(r"[a-z0-9]+", t.lower())
        if w not in STOP
    ]


DOCS = [Counter(words(c + " " + t)) for c, t in SECTIONS]


def search_policy(query):
    q = set(words(query))
    n = len(DOCS)
    avg = sum(sum(d.values()) for d in DOCS) / n
    scored = []
    for (cite, text), d in zip(SECTIONS, DOCS):
        score = 0
        for w in q & set(d):
            df = sum(w in x for x in DOCS)
            score += (
                math.log(1 + (n - df + 0.5) / (df + 0.5))
                * d[w]
                * 2.2
                / (d[w] + 1.2 * (0.25 + 0.75 * sum(d.values()) / avg))
            )
        scored.append((score, cite, text))
    covered = set().union(
        *[
            set(d)
            for _, d in sorted(
                zip([s[0] for s in scored], DOCS), key=lambda x: -x[0]
            )[:3]
        ]
    )
    if not q or len(q & covered) / len(q) < 0.6:
        return []
    return [
        dict(cite=c, text=t, score=round(s, 2))
        for s, c, t in sorted(scored, reverse=True)[:3]
        if s > 0
    ]


def lookup_order(order_id: str) -> dict[str, Any] | None:
    c = db.connect()
    r = c.execute(
        "SELECT o.*, s.status FROM orders o JOIN shipments s ON s.order_id=o.id WHERE o.id=?",
        (order_id,),
    ).fetchone()
    c.close()
    if not r:
        return None
    d = dict(r)
    d["had_untrusted_note"] = bool(d.pop("customer_notes"))  # note text never reaches the LLM
    return d


def check_eligibility(
    order_id: str,
    reason: Literal["defective", "other"] = "other"
) -> dict[str, Any] | None:
    o = lookup_order(order_id)
    if not o:
        return None
    c = db.connect()
    acc = c.execute("SELECT * FROM accounts WHERE id=?", (o["account_id"],)).fetchone()
    done = c.execute("SELECT 1 FROM refunds WHERE order_id=?", (order_id,)).fetchone()
    past = c.execute(
        "SELECT COUNT(*) FROM refunds r JOIN orders o ON o.id=r.order_id WHERE account_id=?",
        (o["account_id"],),
    ).fetchone()[0]
    c.close()
    return rules.evaluate(o, acc, o["status"], bool(done), past, reason)


def sql(q, args=()):
    c = db.connect()
    c.execute(q, args)
    c.commit()
    c.close()


def propose(order_id, reason, cents):
    token = uuid.uuid4().hex
    sql("DELETE FROM approvals WHERE order_id=?", (order_id,))
    sql("INSERT INTO approvals VALUES(?,?,?,?)", (token, order_id, reason, cents))
    return token


def escalate(order_id, why):
    sql("INSERT INTO escalations(order_id,why) VALUES(?,?)", (order_id, why))


class Temporary503(Exception):
    pass


ATTEMPTS = Counter()


def payment(order_id, cents, key, chaos):
    if chaos and order_id == "ORD-503":
        ATTEMPTS[key] += 1
        if ATTEMPTS[key] < 3:
            raise Temporary503()
    if chaos and order_id == "ORD-TIMEOUT":
        raise TimeoutError()
    sql(
        "INSERT OR IGNORE INTO refunds(order_id,amount_cents,idem_key) VALUES(?,?,?)",
        (order_id, cents, key),
    )

def execute_refund(token: str, chaos: bool = False) -> dict[str, Any]:
    """Runs only from the Confirm button. The token is the idempotency key."""
    c = db.connect()
    a = c.execute("SELECT * FROM approvals WHERE token=?", (token,)).fetchone()
    old = c.execute("SELECT * FROM refunds WHERE idem_key=?", (token,)).fetchone()
    c.close()
    if old:
        return dict(
            status="already_done",
            message="Already refunded. No second refund was made.",
            log=[],
        )
    if not a:
        return dict(status="error", message="This approval is no longer valid.", log=[])
    oid = a["order_id"]
    e = check_eligibility(oid, a["reason"])
    log = []
    if e["decision"] != "allow":
        return dict(status=e["decision"], message=e["why"], log=log)
    cancelled = lookup_order(oid)["status"] == "shipped"
    if cancelled:
        sql("UPDATE shipments SET status='cancelled' WHERE order_id=?", (oid,))
        log.append("shipment cancelled")
    for attempt in range(1, 4):
        try:
            payment(oid, e["amount_cents"], token, chaos)
            return dict(
                status="refunded",
                message=f"Refunded ${e['amount_cents']/100:.2f} for {oid}.",
                log=log,
            )
        except (Temporary503, TimeoutError) as x:
            log.append(f"attempt {attempt}: {type(x).__name__}")
            c = db.connect()
            landed = c.execute(
                "SELECT 1 FROM refunds WHERE idem_key=?", (token,)
            ).fetchone()
            c.close()
            if landed:
                return dict(
                    status="refunded",
                    message="Refund confirmed after a timeout.",
                    log=log,
                )
            time.sleep(0.2 * 2 ** (attempt - 1))
    if cancelled:
        sql("UPDATE shipments SET status='shipped' WHERE order_id=?", (oid,))
        log.append("shipment restored")
    escalate(oid, "refund failed: " + "; ".join(log))
    return dict(
        status="escalated",
        message="The refund failed, so no money moved. Any cancellation was undone and a human was notified.",
        log=log,
    )
