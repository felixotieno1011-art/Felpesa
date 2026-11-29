"""The database itself refuses unbalanced ledger entries and bad directions."""
import uuid
from decimal import Decimal

import pytest

from app.core.db import SessionLocal
from app.models import LedgerEntry, Transaction
from tests.conftest import register_user_and_wallet


def _txn(uid, wid):
    return Transaction(
        idempotency_key=str(uuid.uuid4()), type="transfer", status="completed",
        amount=Decimal("10"), currency="KES", from_wallet_id=uuid.UUID(wid),
        to_wallet_id=uuid.UUID(wid), initiated_by=uuid.UUID(uid),
    )


async def test_unbalanced_entries_rejected_at_commit(client):
    uid, wid, _ = await register_user_and_wallet(client, "+254799902200")
    async with SessionLocal() as db:
        t = _txn(uid, wid)
        db.add(t)
        await db.flush()
        db.add(LedgerEntry(transaction_id=t.id, wallet_id=uuid.UUID(wid), direction="debit",
                           amount=Decimal("10"), balance_after=Decimal("0")))
        with pytest.raises(Exception, match="do not balance"):
            await db.commit()


async def test_balanced_entries_commit(client):
    uid, wid, _ = await register_user_and_wallet(client, "+254799902201")
    async with SessionLocal() as db:
        t = _txn(uid, wid)
        db.add(t)
        await db.flush()
        for d in ("debit", "credit"):
            db.add(LedgerEntry(transaction_id=t.id, wallet_id=uuid.UUID(wid), direction=d,
                               amount=Decimal("10"), balance_after=Decimal("0")))
        await db.commit()


async def test_bad_direction_rejected(client):
    uid, wid, _ = await register_user_and_wallet(client, "+254799902202")
    async with SessionLocal() as db:
        t = _txn(uid, wid)
        db.add(t)
        await db.flush()
        db.add(LedgerEntry(transaction_id=t.id, wallet_id=uuid.UUID(wid), direction="sideways",
                           amount=Decimal("10"), balance_after=Decimal("0")))
        with pytest.raises(Exception):
            await db.commit()
