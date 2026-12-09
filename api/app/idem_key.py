"""Idempotency-Key header type. Keys used by the system itself are reserved."""
from typing import Annotated

from fastapi import Header
from pydantic import AfterValidator

RESERVED_PREFIXES = ("rev-", "ws_CO_")


def _not_reserved(v: str) -> str:
    if v.startswith(RESERVED_PREFIXES):
        raise ValueError("Idempotency-Key uses a reserved prefix")
    return v


IdemKey = Annotated[
    str,
    Header(alias="Idempotency-Key", min_length=1, max_length=64),
    AfterValidator(_not_reserved),
]
