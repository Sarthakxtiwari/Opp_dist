"""Salesforce -> internal ingestion shape. The ONLY module that may name Salesforce fields.

Everything downstream speaks the internal model, so a second upstream source can be
added without touching the domain. `predicted_class` has no Salesforce counterpart —
it comes from the upstream ML prediction service and is merged in here.
"""

from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Any, Callable

from app.models.enums import PredictedClass
from app.schemas.opportunity import OpportunityIngest

# The six candidate territory fields in the export are all >98% null, so none is
# canonical yet. Swap this single function once the mapping is decided.
TerritoryResolver = Callable[[dict[str, Any]], uuid.UUID]


def resolve_territory(raw: dict[str, Any]) -> uuid.UUID:
    raise NotImplementedError(
        "Salesforce territory mapping is undecided; inject a resolver via to_ingest_payload("
        "territory_resolver=...) or have the caller supply an already-resolved territory_id."
    )


def to_ingest_payload(
    raw: dict[str, Any],
    predicted_class: PredictedClass,
    commission_rate: Decimal | None = None,
    territory_resolver: TerritoryResolver = resolve_territory,
) -> OpportunityIngest:
    amount = raw.get("Amount")
    return OpportunityIngest(
        external_id=raw["Id"],
        territory_id=territory_resolver(raw),
        predicted_class=predicted_class,
        revenue=Decimal(str(amount)) if amount not in (None, "") else None,
        commission_rate=commission_rate,
    )
