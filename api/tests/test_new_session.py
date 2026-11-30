"""new_session signal: young session + established user. Old session scores nothing."""
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import update

from app.core.db import SessionLocal
from app.models import RefreshToken, Transaction
from tests.conftest import fund_wallet, register_user_and_wallet


async def _four(client, token, to):
    last = None
    for _ in range(4):
        r = await client.post(
            "/transfers",
            headers={"Authorization": f"Bearer {token}", "Idempotency-Key": str(uuid.uuid4())},
            json={"to_wallet_id": to, "amount": "10.0000", "currency": "KES"})
        assert r.status_code == 201, r.text
        last = r.json()["id"]
    async with SessionLocal() as db:
        return await db.get(Transaction, uuid.UUID(last))


async def test_young_session_of_established_user_is_scored(client):
    _, a, ta = await register_user_and_wallet(client, "+254799902710")
    _, b, _ = await register_user_and_wallet(client, "+254799902711")
    await fund_wallet(a, "1000.0000")
    t = await _four(client, ta, b)
    assert "new_session" in (t.risk_signals or "")


async def test_old_session_is_not_scored(client):
    uid, a, ta = await register_user_and_wallet(client, "+254799902712")
    _, b, _ = await register_user_and_wallet(client, "+254799902713")
    await fund_wallet(a, "1000.0000")
    async with SessionLocal() as db:
        await db.execute(update(RefreshToken).where(RefreshToken.user_id == uuid.UUID(uid))
                         .values(created_at=datetime.now(UTC) - timedelta(days=2)))
        await db.commit()
    t = await _four(client, ta, b)
    assert "new_session" not in (t.risk_signals or "")
