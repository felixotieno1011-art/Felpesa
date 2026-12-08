import uuid
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import select

from app.core.audit import audit
from app.models import MpesaRequest, Transaction

from app.deps import AdminUser, SessionDep
from app.services.payment_recon_service import run_reconciliation

router = APIRouter(prefix="/admin", tags=["admin"])


@router.post("/reconcile-payments")
async def reconcile_payments(
    admin: AdminUser, db: SessionDep,
    min_age_seconds: Annotated[int, Query(ge=0, le=86400)] = 300,
) -> dict:
    """Re-check stuck payment attempts against the provider. Safe to run repeatedly."""
    return await run_reconciliation(db, min_age_seconds=min_age_seconds)


@router.get("/payments/needs-review")
async def payments_needs_review(
    admin: AdminUser, db: SessionDep,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
) -> dict:
    """Payment attempts a human must look at. No provider id = timed-out push."""
    rows = (await db.scalars(
        select(MpesaRequest).where(MpesaRequest.status == "needs_review")
        .order_by(MpesaRequest.created_at.desc()).limit(limit))).all()
    return {"items": [{
        "id": str(r.id), "kind": r.kind, "user_id": str(r.user_id),
        "phone": r.phone, "amount": str(r.amount), "reason": r.result_desc,
        "checkout_request_id": r.checkout_request_id,
        "no_provider_id": r.checkout_request_id is None,
        "mpesa_receipt": r.mpesa_receipt, "created_at": r.created_at.isoformat(),
    } for r in rows]}


@router.get("/flagged")
async def flagged(admin: AdminUser, db: SessionDep,
                  limit: Annotated[int, Query(ge=1, le=100)] = 50) -> dict:
    rows = (await db.scalars(
        select(Transaction).where(Transaction.flagged_fraud.is_(True), Transaction.reviewed_at.is_(None))
        .order_by(Transaction.risk_score.desc(), Transaction.created_at.desc()).limit(limit))).all()
    return {"items": [{
        "id": str(t.id), "amount": str(t.amount), "type": t.type, "risk_score": t.risk_score,
        "signals": t.risk_signals, "reason": t.fraud_reason,
        "initiated_by": str(t.initiated_by), "created_at": t.created_at.isoformat(),
    } for t in rows]}


@router.post("/flagged/{txn_id}/review")
async def review(txn_id: uuid.UUID, admin: AdminUser, db: SessionDep) -> dict:
    """Mark a flagged transfer as looked at. Moves no money."""
    t = await db.scalar(select(Transaction).where(Transaction.id == txn_id).with_for_update())
    if t is None or not t.flagged_fraud:
        await db.rollback()
        raise HTTPException(404, "Not found")
    if t.reviewed_at is None:
        t.reviewed_at = datetime.now(UTC)
        t.reviewed_by = admin.id
        await audit(db, actor_id=admin.id, action="fraud.reviewed", entity_type="transaction",
                    entity_id=t.id, metadata={"score": t.risk_score})
    await db.commit()
    return {"ok": True}
