from httpx import AsyncClient
from sqlalchemy import select

from app.core.db import SessionLocal
from app.models import AuditLog
from tests.conftest import register_user_and_wallet


async def test_failed_login_is_audited(client: AsyncClient):
    await register_user_and_wallet(client, "+254799902420")
    r = await client.post("/auth/login", json={"phone": "+254799902420", "password": "wrong-password-1"},
                          headers={"User-Agent": "LoginFail/1"})
    assert r.status_code == 401
    async with SessionLocal() as db:
        row = (await db.scalars(
            select(AuditLog).where(AuditLog.action == "auth.login_failed")
            .order_by(AuditLog.created_at.desc()).limit(1))).first()
    assert row is not None
    assert row.metadata_json["phone_last4"] == "2420"
    assert row.user_agent == "LoginFail/1"


async def test_unknown_phone_still_runs_password_check(client: AsyncClient, monkeypatch):
    from app.services import auth_service
    calls = []
    real = auth_service.verify_password
    monkeypatch.setattr(auth_service, "verify_password",
                        lambda p, h: (calls.append(1), real(p, h))[1])
    r = await client.post("/auth/login", json={"phone": "+254799902430", "password": "whatever-123"})
    assert r.status_code == 401
    assert len(calls) == 1


async def test_register_rejects_password_over_72_bytes(client: AsyncClient):
    r = await client.post("/auth/register", json={
        "phone": "+254799902431", "full_name": "Long Pass", "password": "x" * 73})
    assert r.status_code == 422
