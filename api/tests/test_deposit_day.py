"""Daily deposit total resets at midnight Nairobi time, not UTC."""
import uuid
from datetime import datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from httpx import AsyncClient
from sqlalchemy import update

from app.core.db import SessionLocal
from app.models import Transaction, Wallet
from app.services.deposit_service import _todays_deposit_total
from tests.conftest import fund_wallet, register_user_and_wallet


async def test_deposit_day_boundary_is_nairobi_midnight(client: AsyncClient):
    _, wallet_id, _ = await register_user_and_wallet(client, "+254799900451")
    await fund_wallet(wallet_id, "100.0000")
    day_start = datetime.now(ZoneInfo("Africa/Nairobi")).replace(
        hour=0, minute=0, second=0, microsecond=0)

    async with SessionLocal() as db:
        uid = (await db.get(Wallet, uuid.UUID(wallet_id))).user_id
        assert await _todays_deposit_total(db, uid) == Decimal("100")

        async def move(ts):
            await db.execute(update(Transaction).where(
                Transaction.to_wallet_id == uuid.UUID(wallet_id),
                Transaction.type == "deposit").values(created_at=ts))
            await db.commit()

        await move(day_start + timedelta(seconds=1))   # just after Nairobi midnight
        assert await _todays_deposit_total(db, uid) == Decimal("100")
        await move(day_start - timedelta(seconds=1))   # just before: yesterday
        assert await _todays_deposit_total(db, uid) == Decimal("0")
