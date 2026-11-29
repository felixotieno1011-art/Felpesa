"""Fraud scoring: signals add up, flag at the threshold, never block, reviewable by admin."""
import uuid
from decimal import Decimal

from sqlalchemy import select, update

from app.core.db import SessionLocal
from app.models import Transaction, User
from tests.conftest import fund_wallet, register_user_and_wallet


def _h(t):
    return {"Authorization": f"Bearer {t}", "Idempotency-Key": str(uuid.uuid4())}


async def _send(client, token, to, amt):
    r = await client.post("/transfers", headers=_h(token),
                          json={"to_wallet_id": to, "amount": str(amt), "currency": "KES"})
    assert r.status_code == 201, r.text
    return r.json()["id"]


async def _row(tid):
    async with SessionLocal() as db:
        return await db.get(Transaction, uuid.UUID(tid))


async def test_new_recipient_alone_does_not_flag(client):
    _, a, ta = await register_user_and_wallet(client, "+254799902600")
    _, b, _ = await register_user_and_wallet(client, "+254799902601")
    await fund_wallet(a, "1000.0000")
    t = await _row(await _send(client, ta, b, "10.0000"))
    assert t.risk_score == 15 and t.flagged_fraud is False
    assert "new_recipient" in (t.risk_signals or "")


async def test_second_payment_to_same_recipient_scores_zero(client):
    _, a, ta = await register_user_and_wallet(client, "+254799902602")
    _, b, _ = await register_user_and_wallet(client, "+254799902603")
    await fund_wallet(a, "1000.0000")
    await _send(client, ta, b, "10.0000")
    t = await _row(await _send(client, ta, b, "10.0000"))
    assert t.risk_score == 0 and t.flagged_fraud is False


async def test_unusual_amount_with_new_recipient_flags_but_completes(client):
    _, a, ta = await register_user_and_wallet(client, "+254799902604")
    _, b, _ = await register_user_and_wallet(client, "+254799902605")
    _, c, _ = await register_user_and_wallet(client, "+254799902606")
    await fund_wallet(a, "2000.0000")
    for _ in range(3):
        await _send(client, ta, b, "10.0000")
    t = await _row(await _send(client, ta, c, "500.0000"))   # 50x average, new recipient
    assert t.status == "completed"                            # never blocked
    assert t.flagged_fraud is True and t.risk_score >= 40
    assert "unusual_amount" in t.risk_signals and "new_recipient" in t.risk_signals


async def test_admin_review_queue(client):
    _, a, ta = await register_user_and_wallet(client, "+254799902607")
    _, b, _ = await register_user_and_wallet(client, "+254799902608")
    _, c, _ = await register_user_and_wallet(client, "+254799902609")
    await fund_wallet(a, "2000.0000")
    for _ in range(3):
        await _send(client, ta, b, "10.0000")
    flagged_id = await _send(client, ta, c, "500.0000")

    uid, _, tok = await register_user_and_wallet(client, "+254799902610")
    h = {"Authorization": f"Bearer {tok}"}
    assert (await client.get("/admin/flagged", headers=h)).status_code == 403
    async with SessionLocal() as db:
        await db.execute(update(User).where(User.id == uuid.UUID(uid)).values(role="admin"))
        await db.commit()

    items = (await client.get("/admin/flagged", headers=h)).json()["items"]
    assert flagged_id in [i["id"] for i in items]
    assert (await client.post(f"/admin/flagged/{flagged_id}/review", headers=h)).status_code == 200
    items = (await client.get("/admin/flagged", headers=h)).json()["items"]
    assert flagged_id not in [i["id"] for i in items]
