"""A failure callback is verified with the provider before it can close a payment."""
from decimal import Decimal

from sqlalchemy import select

from app.core.db import SessionLocal
from app.models import MpesaRequest
from app.services import daraja
from app.services import payment_recon_service as recon
from tests.conftest import register_user_and_wallet
from tests.test_mpesa import SECRET, _balance, _cb, _start, _status


async def _attempt_id(checkout):
    async with SessionLocal() as db:
        return await db.scalar(
            select(MpesaRequest.id).where(MpesaRequest.checkout_request_id == checkout))


async def test_forged_failure_does_not_close_a_paid_payment(client, monkeypatch):
    _, wallet, token = await register_user_and_wallet(client, "+254799902100")
    checkout = await _start(client, monkeypatch, token, 100)  # provider query says paid
    await client.post(f"/hooks/stk/{SECRET}", json=_cb(checkout, code=1032))
    assert (await _status(client, token, checkout))["status"] == "needs_review"
    assert await _balance(wallet) == Decimal("0")

    aid = await _attempt_id(checkout)
    async with SessionLocal() as db:
        assert await recon.reconcile_collection(db, aid) == "credited"
    assert await _balance(wallet) == Decimal("100.0000")


async def test_failure_callback_with_failing_query_goes_to_review(client, monkeypatch):
    _, wallet, token = await register_user_and_wallet(client, "+254799902101")
    checkout = await _start(client, monkeypatch, token, 100)

    async def down(_ck):
        raise RuntimeError("provider down")

    monkeypatch.setattr(daraja, "stk_query", down)
    await client.post(f"/hooks/stk/{SECRET}", json=_cb(checkout, code=1037))
    assert (await _status(client, token, checkout))["status"] == "needs_review"
    assert await _balance(wallet) == Decimal("0")
