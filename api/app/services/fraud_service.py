"""Fraud detection hooks. v1: two rules, no blocking.

Design principle: FLAG, don't block. False positives in a wallet
service are worse than false negatives — blocking a legitimate rent
payment is catastrophic, flagging it for admin review is cheap.
Same for velocity: the 4th transfer in a minute is likely legitimate
(a user paying bills), but worth a look.

Blocking is v2, and should only come after you've measured false
positive rate on real traffic.
"""
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models import RefreshToken, Transaction

@dataclass
class FlagResult:
    flagged: bool
    reason: str | None = None  # first/strongest signal, kept compatible with v1 strings
    score: int = 0
    signals: list[str] = field(default_factory=list)


async def evaluate(
    db: AsyncSession,
    *,
    user_id,
    amount: Decimal,
    to_wallet_id=None,
    pin_locked: bool = False,
    session_id=None,
) -> FlagResult:
    """Score a transfer. Flag at FRAUD_FLAG_SCORE or more. Never blocks."""
    s = get_settings()
    score = 0
    signals: list[str] = []
    reason: str | None = None

    if amount > Decimal(s.fraud_amount_threshold):
        score += 50
        reason = f"amount_above_threshold:{amount}"
        signals.append(f"amount_above_threshold:{amount}")

    cutoff = datetime.now(UTC) - timedelta(seconds=s.fraud_rapid_window_seconds)
    recent = int((await db.scalar(select(func.count(Transaction.id)).where(
        Transaction.initiated_by == user_id, Transaction.type == "transfer",
        Transaction.created_at >= cutoff))) or 0)
    if recent >= s.fraud_rapid_max_transfers:
        score += 40
        vel = f"velocity:{recent + 1}_in_{s.fraud_rapid_window_seconds}s"
        reason = reason or vel
        signals.append(vel)

    if to_wallet_id is not None:
        seen = await db.scalar(select(func.count(Transaction.id)).where(
            Transaction.initiated_by == user_id, Transaction.type == "transfer",
            Transaction.status == "completed", Transaction.to_wallet_id == to_wallet_id))
        if not seen:
            score += 15
            signals.append("new_recipient")

    avg, n = (await db.execute(select(func.avg(Transaction.amount), func.count(Transaction.id)).where(
        Transaction.initiated_by == user_id, Transaction.type == "transfer",
        Transaction.status == "completed"))).one()
    if n and n >= 3 and avg and amount >= Decimal(str(avg)) * 5:
        score += 30
        signals.append("unusual_amount")

    if pin_locked:
        score += 25
        signals.append("recent_pin_lockout")

    if session_id is not None and n and n >= 3:
        born = await db.scalar(select(func.min(RefreshToken.created_at)).where(
            RefreshToken.family_id == session_id))
        if born is not None and datetime.now(UTC) - born < timedelta(hours=1):
            score += 20
            signals.append("new_session")

    flagged = score >= s.fraud_flag_score
    if flagged and reason is None:
        reason = "risk_score:" + ",".join(signals)
    return FlagResult(flagged=flagged, reason=reason, score=score, signals=signals)
