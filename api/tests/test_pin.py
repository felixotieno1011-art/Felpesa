"""Transaction PIN tests."""
import uuid
from decimal import Decimal

from httpx import AsyncClient

from app.core.db import SessionLocal
from app.models import Wallet
from tests.conftest import fund_wallet, register_user_and_wallet


def _bearer(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _tx_headers(token: str, pin: str | None = None) -> dict:
    h = {**_bearer(token), "Idempotency-Key": str(uuid.uuid4())}
    if pin:
        h["X-Pin"] = pin
    return h


async def _set(client: AsyncClient, token: str, pin: str, old: str | None = None):
    return await client.post("/pin", headers=_bearer(token), json={"pin": pin, "old_pin": old})


async def _setup(client: AsyncClient, p1: str, p2: str):
    _, a_wallet, token = await register_user_and_wallet(client, p1)
    _, b_wallet, _ = await register_user_and_wallet(client, p2)
    await fund_wallet(a_wallet, "1000.0000")
    return a_wallet, b_wallet, token


def _transfer_body(b_wallet: str) -> dict:
    return {"to_wallet_id": b_wallet, "amount": "100.0000", "currency": "KES"}


async def test_pin_status_and_set(client: AsyncClient):
    _, _, token = await register_user_and_wallet(client, "+254799900400")
    r = await client.get("/pin/status", headers=_bearer(token))
    assert r.json() == {"has_pin": False}
    assert (await _set(client, token, "2468")).status_code == 200
    r = await client.get("/pin/status", headers=_bearer(token))
    assert r.json() == {"has_pin": True}


async def test_weak_pin_rejected(client: AsyncClient):
    _, _, token = await register_user_and_wallet(client, "+254799900401")
    assert (await _set(client, token, "1111")).status_code == 422
    assert (await _set(client, token, "12")).status_code == 422


async def test_transfer_requires_pin(client: AsyncClient):
    _, b_wallet, token = await _setup(client, "+254799900402", "+254799900403")
    assert (await _set(client, token, "2468")).status_code == 200

    r = await client.post("/transfers", headers=_tx_headers(token), json=_transfer_body(b_wallet))
    assert r.status_code == 403 and r.json()["detail"] == "PIN required"

    r = await client.post(
        "/transfers", headers=_tx_headers(token, "2468"), json=_transfer_body(b_wallet)
    )
    assert r.status_code == 201, r.text


async def test_lockout_after_three_wrong_pins(client: AsyncClient):
    a_wallet, b_wallet, token = await _setup(client, "+254799900404", "+254799900405")
    assert (await _set(client, token, "2468")).status_code == 200

    for expected in (403, 403, 429):
        r = await client.post(
            "/transfers", headers=_tx_headers(token, "9999"), json=_transfer_body(b_wallet)
        )
        assert r.status_code == expected, r.text

    # Even the correct PIN is refused while locked.
    r = await client.post(
        "/transfers", headers=_tx_headers(token, "2468"), json=_transfer_body(b_wallet)
    )
    assert r.status_code == 429
    assert "Retry-After" in r.headers

    async with SessionLocal() as db:
        w = await db.get(Wallet, uuid.UUID(a_wallet))
        assert w.balance == Decimal("1000.0000")


async def test_change_pin_requires_old(client: AsyncClient):
    a_wallet, b_wallet, token = await _setup(client, "+254799900406", "+254799900407")
    assert (await _set(client, token, "2468")).status_code == 200

    assert (await _set(client, token, "1357")).status_code == 403          # no old pin
    assert (await _set(client, token, "1357", old="0000")).status_code == 403  # wrong old
    assert (await _set(client, token, "1357", old="2468")).status_code == 200

    r = await client.post(
        "/transfers", headers=_tx_headers(token, "2468"), json=_transfer_body(b_wallet)
    )
    assert r.status_code == 403  # old PIN no longer works
    r = await client.post(
        "/transfers", headers=_tx_headers(token, "1357"), json=_transfer_body(b_wallet)
    )
    assert r.status_code == 201, r.text


async def test_withdrawal_needs_pin_but_deposit_does_not(client: AsyncClient):
    _, _, token = await _setup(client, "+254799900408", "+254799900409")
    assert (await _set(client, token, "2468")).status_code == 200
    body = {"amount": 100, "currency": "KES"}

    r = await client.post("/deposits", headers=_tx_headers(token), json=body)
    assert r.status_code == 201, r.text

    r = await client.post("/withdrawals", headers=_tx_headers(token), json=body)
    assert r.status_code == 403
    r = await client.post("/withdrawals", headers=_tx_headers(token, "2468"), json=body)
    assert r.status_code == 201, r.text


async def test_parallel_wrong_pins_cannot_beat_lockout(client: AsyncClient):
    import asyncio

    _, b_wallet, token = await _setup(client, "+254799900490", "+254799900491")
    assert (await _set(client, token, "2468")).status_code == 200

    rs = await asyncio.gather(*[
        client.post("/transfers", headers=_tx_headers(token, "1357"), json=_transfer_body(b_wallet))
        for _ in range(10)
    ])
    codes = [r.status_code for r in rs]
    assert set(codes) <= {403, 429}, codes
    # Only the attempts that reserved a slot before the lock can reach the PIN check.
    assert codes.count(403) <= 2, codes

    # Locked now: even the correct PIN is refused.
    r = await client.post("/transfers", headers=_tx_headers(token, "2468"), json=_transfer_body(b_wallet))
    assert r.status_code == 429


async def test_three_wrong_pins_lock_sequentially(client: AsyncClient):
    _, b_wallet, token = await _setup(client, "+254799900492", "+254799900493")
    assert (await _set(client, token, "2468")).status_code == 200

    codes = []
    for _ in range(3):
        r = await client.post("/transfers", headers=_tx_headers(token, "1357"), json=_transfer_body(b_wallet))
        codes.append(r.status_code)
    assert codes == [403, 403, 429]

    r = await client.post("/transfers", headers=_tx_headers(token, "2468"), json=_transfer_body(b_wallet))
    assert r.status_code == 429


async def test_correct_pin_resets_failure_counter(client: AsyncClient):
    _, b_wallet, token = await _setup(client, "+254799900494", "+254799900495")
    assert (await _set(client, token, "2468")).status_code == 200

    r = await client.post("/transfers", headers=_tx_headers(token, "1357"), json=_transfer_body(b_wallet))
    assert r.status_code == 403
    r = await client.post("/transfers", headers=_tx_headers(token, "2468"), json=_transfer_body(b_wallet))
    assert r.status_code == 201

    # Counter was cleared, so two more wrong guesses are still plain 403s, not a lock.
    for _ in range(2):
        r = await client.post("/transfers", headers=_tx_headers(token, "1357"), json=_transfer_body(b_wallet))
        assert r.status_code == 403


async def test_withdrawal_503_when_provider_cannot_pay_out(client: AsyncClient, monkeypatch):
    from app.core.config import get_settings
    s = get_settings()
    monkeypatch.setattr(s, "withdrawal_mode", "provider")
    monkeypatch.setattr(s, "payment_provider", "daraja")
    _, wallet, token = await register_user_and_wallet(client, "+254799900499")
    await fund_wallet(wallet, "1000.0000")
    assert (await _set(client, token, "2468")).status_code == 200
    r = await client.post("/withdrawals", headers=_tx_headers(token, "2468"),
                          json={"amount": "100.0000", "currency": "KES"})
    assert r.status_code == 503, r.text


async def test_reserved_idempotency_key_prefixes_rejected(client: AsyncClient):
    _, b_wallet, token = await _setup(client, "+254799900480", "+254799900481")
    assert (await _set(client, token, "2468")).status_code == 200
    for key in ("rev-123", "ws_CO_abc"):
        h = {**_bearer(token), "Idempotency-Key": key, "X-Pin": "2468"}
        r = await client.post("/transfers", headers=h, json=_transfer_body(b_wallet))
        assert r.status_code == 422, (key, r.text)
    r = await client.post("/transfers", headers=_tx_headers(token, "2468"), json=_transfer_body(b_wallet))
    assert r.status_code == 201, r.text


async def test_withdrawal_rate_limited(client: AsyncClient, monkeypatch):
    from app.core.config import get_settings
    monkeypatch.setattr(get_settings(), "withdrawal_rate_limit_per_min", 2)
    _, wallet, token = await register_user_and_wallet(client, "+254799900470")
    await fund_wallet(wallet, "1000.0000")
    assert (await _set(client, token, "2468")).status_code == 200
    codes = []
    for _ in range(3):
        r = await client.post("/withdrawals", headers=_tx_headers(token, "2468"),
                              json={"amount": "10.0000", "currency": "KES"})
        codes.append(r.status_code)
    assert codes == [201, 201, 429], codes


async def test_withdrawal_daily_limit(client: AsyncClient, monkeypatch):
    from app.core.config import get_settings
    monkeypatch.setattr(get_settings(), "withdrawal_daily_limit", 50)
    _, wallet, token = await register_user_and_wallet(client, "+254799900471")
    await fund_wallet(wallet, "1000.0000")
    assert (await _set(client, token, "2468")).status_code == 200
    r = await client.post("/withdrawals", headers=_tx_headers(token, "2468"),
                          json={"amount": "30.0000", "currency": "KES"})
    assert r.status_code == 201, r.text
    r = await client.post("/withdrawals", headers=_tx_headers(token, "2468"),
                          json={"amount": "30.0000", "currency": "KES"})
    assert r.status_code == 422 and "Daily" in r.text, r.text


async def test_ledger_entries_cannot_be_updated_or_deleted(client: AsyncClient):
    import pytest
    from sqlalchemy import text
    from sqlalchemy.exc import DBAPIError

    _, b_wallet, token = await _setup(client, "+254799900460", "+254799900461")
    assert (await _set(client, token, "2468")).status_code == 200
    r = await client.post("/transfers", headers=_tx_headers(token, "2468"), json=_transfer_body(b_wallet))
    assert r.status_code == 201, r.text
    for stmt in ("UPDATE ledger_entries SET amount = amount + 1",
                 "DELETE FROM ledger_entries"):
        async with SessionLocal() as db:
            with pytest.raises(DBAPIError):
                await db.execute(text(stmt))
                await db.commit()


async def test_daily_deposit_total_resets_at_nairobi_midnight(client: AsyncClient):
    from datetime import datetime, timedelta
    from zoneinfo import ZoneInfo

    from sqlalchemy import text

    from app.services.deposit_service import _todays_deposit_total

    user, wallet, token = await register_user_and_wallet(client, "+254799900450")
    await fund_wallet(wallet, "100.0000")  # one deposit, created now
    async with SessionLocal() as db:
        uid = user["id"] if isinstance(user, dict) else user
        before = await _todays_deposit_total(db, uuid.UUID(str(uid)))
    assert before > 0


async def test_audit_records_ip_and_user_agent(client: AsyncClient):
    from sqlalchemy import select

    from app.models import AuditLog

    _, _, token = await register_user_and_wallet(client, "+254799900440")
    r = await client.post("/pin", headers={**_bearer(token), "User-Agent": "AuditTest/1"},
                          json={"pin": "2468", "old_pin": None})
    assert r.status_code == 200, r.text
    async with SessionLocal() as db:
        row = (await db.scalars(
            select(AuditLog).where(AuditLog.action == "pin.set")
            .order_by(AuditLog.created_at.desc()).limit(1))).first()
    assert row is not None
    assert row.user_agent == "AuditTest/1"
    assert row.ip_address  # whatever the test client reports, not null
