from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import Any
from . import agent, db, tools


db.seed()
app = FastAPI()


class Chat(BaseModel):
    session: str
    message: str


class Confirm(BaseModel):
    token: str
    chaos: bool = False


@app.get("/")
def home():
    return FileResponse("static/index.html")


@app.post("/api/chat")
def chat(b: Chat) -> dict[str, Any]:
    return agent.chat(b.session, b.message[:1000])


@app.post("/api/confirm")
def confirm(b: Confirm) -> dict[str, Any]:
    return tools.execute_refund(b.token, b.chaos)


@app.get("/api/tables")
def tables():
    c = db.connect()
    q = lambda s: [dict(r) for r in c.execute(s)]
    out = {
        "orders": q(
            "SELECT id,account_id,category,amount_cents/100.0 usd,status "
            "FROM orders JOIN shipments ON order_id=id"
        ),
        "refunds": q("SELECT order_id,amount_cents/100.0 usd FROM refunds"),
        "escalations": q("SELECT order_id,why FROM escalations"),
    }
    c.close()
    return out
