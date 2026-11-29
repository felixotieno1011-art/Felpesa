"""PINs are peppered; old-style hashes still work and are upgraded."""
import uuid

from sqlalchemy import select

from app.core.config import get_settings
from app.core.db import SessionLocal
from app.core.security import hash_password
from app.models import User
from app.services import pin_service
from tests.conftest import fund_wallet, register_user_and_wallet


async def _pin_hash(uid):
    async with SessionLocal() as db:
        return await db.scalar(select(User.pin_hash).where(User.id == uuid.UUID(uid)))


async def test_new_pin_is_stored_peppered(client):
    uid, _, token = await register_user_and_wallet(client, "+254799902300")
    r = await client.post("/pin", headers={"Authorization": f"Bearer {token}"}, json={"pin": "2468"})
    assert r.status_code == 200
    assert (await _pin_hash(uid)).startswith("v2$")


async def test_legacy_hash_still_works_and_is_upgraded(client):
    uid, a, token = await register_user_and_wallet(client, "+254799902301")
    _, b, _ = await register_user_and_wallet(client, "+254799902302")
    await fund_wallet(a, "100.0000")
    async with SessionLocal() as db:
        u = await db.get(User, uuid.UUID(uid))
        u.pin_hash = hash_password("2468")  # old style, no prefix
        await db.commit()
    r = await client.post(
        "/transfers",
        headers={"Authorization": f"Bearer {token}", "Idempotency-Key": str(uuid.uuid4()), "X-Pin": "2468"},
        json={"to_wallet_id": b, "amount": "10.0000", "currency": "KES"},
    )
    assert r.status_code == 201, r.text
    assert (await _pin_hash(uid)).startswith("v2$")


async def test_other_pepper_cannot_verify(monkeypatch):
    h = pin_service.hash_pin("2468")
    assert pin_service._check_pin("2468", h) == (True, False)
    monkeypatch.setattr(get_settings(), "pin_pepper", "a-different-pepper-value-0123456789")
    assert pin_service._check_pin("2468", h)[0] is False
