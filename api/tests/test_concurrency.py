"""Money under concurrent load: balances stay exact, the ledger balances, no deadlocks."""
import asyncio
import uuid
from decimal import Decimal

from sqlalchemy import func, select

from app.core.db import SessionLocal
from app.models import LedgerEntry, Wallet
from tests.conftest import fund_wallet, register_user_and_wallet


def _h(token):
    return {"Authorization": f"Bearer {token}", "Idempotency-Key": str(uuid.uuid4())}


async def _bal(wallet_id: str) -> Decimal:
    async with SessionLocal() as db:
        return (await db.get(Wallet, uuid.UUID(wallet_id))).balance


async def _ledger_net(wallet_id: str) -> Decimal:
    """credits - debits for one wallet: must equal its cached balance."""
    async with SessionLocal() as db:
        rows = await db.execute(
            select(LedgerEntry.direction, func.coalesce(func.sum(LedgerEntry.amount), 0))
            .where(LedgerEntry.wallet_id == uuid.UUID(wallet_id))
            .group_by(LedgerEntry.direction))
        t = {d: Decimal(str(a)) for d, a in rows.all()}
    return t.get("credit", Decimal("0")) - t.get("debit", Decimal("0"))


async def test_simultaneous_deposits_add_up(client):
    _, w, token = await register_user_and_wallet(client, "+254799902500")
    rs = await asyncio.gather(*[
        client.post("/deposits", headers=_h(token), json={"amount": 100, "currency": "KES"})
        for _ in range(5)])
    assert [r.status_code for r in rs] == [201] * 5, [r.text for r in rs]
    assert await _bal(w) == Decimal("500.0000")
    assert await _ledger_net(w) == Decimal("500.0000")


async def test_simultaneous_withdrawals_cannot_overdraw(client):
    _, w, token = await register_user_and_wallet(client, "+254799902501")
    await fund_wallet(w, "100.0000")
    rs = await asyncio.gather(*[
        client.post("/withdrawals", headers=_h(token), json={"amount": 60, "currency": "KES"})
        for _ in range(3)])
    codes = sorted(r.status_code for r in rs)
    assert codes == [201, 422, 422], codes          # exactly one fits in 100
    assert await _bal(w) == Decimal("40.0000")
    assert await _ledger_net(w) == Decimal("40.0000")


async def test_simultaneous_transfers_cannot_overdraw(client):
    _, a, ta = await register_user_and_wallet(client, "+254799902502")
    _, b, _ = await register_user_and_wallet(client, "+254799902503")
    await fund_wallet(a, "100.0000")
    rs = await asyncio.gather(*[
        client.post("/transfers", headers=_h(ta),
                    json={"to_wallet_id": b, "amount": "40.0000", "currency": "KES"})
        for _ in range(4)])
    ok = [r for r in rs if r.status_code == 201]
    assert len(ok) == 2, [r.status_code for r in rs]    # 100 covers two 40s
    assert await _bal(a) == Decimal("20.0000")
    assert await _bal(b) == Decimal("80.0000")
    assert await _ledger_net(a) + await _ledger_net(b) == Decimal("100.0000")


async def test_ring_of_transfers_no_deadlock(client):
    users = [await register_user_and_wallet(client, f"+25479990251{i}") for i in range(3)]
    wallets = [u[1] for u in users]
    tokens = [u[2] for u in users]
    for w in wallets:
        await fund_wallet(w, "1000.0000")
    calls = []
    for i in range(3):
        for _ in range(3):  # each wallet sends to the next one, three times
            calls.append(client.post(
                "/transfers", headers=_h(tokens[i]),
                json={"to_wallet_id": wallets[(i + 1) % 3], "amount": "10.0000", "currency": "KES"}))
    rs = await asyncio.wait_for(asyncio.gather(*calls), timeout=60)
    assert all(r.status_code == 201 for r in rs), [r.status_code for r in rs]
    for w in wallets:
        assert await _bal(w) == Decimal("1000.0000")    # each sent 30 and received 30
    assert sum([await _ledger_net(w) for w in wallets]) == Decimal("3000.0000")
