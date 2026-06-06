"""Purchase offers — discriminated buy-once vs subscription variants."""

from __future__ import annotations

import re
from typing import Annotated, Literal

from pydantic import BaseModel, Field

_CADENCE_WEEKS = re.compile(r"every\s+(\d+)\s+weeks?", re.IGNORECASE)

SellingPlan = dict[str, object]


class BuyOnceOffer(BaseModel):
    kind: Literal["buy_once"] = "buy_once"
    price: float

    @classmethod
    def from_price(cls, price: float) -> BuyOnceOffer:
        return cls(price=price)


class SubscriptionOffer(BaseModel):
    kind: Literal["subscription"] = "subscription"
    price: float
    cadence_weeks: int
    plan_id: str | None = None
    name: str | None = None

    @classmethod
    def cadence_weeks_from_name(cls, name: str) -> int | None:
        match = _CADENCE_WEEKS.search(name)
        return int(match.group(1)) if match else None

    @classmethod
    def from_selling_plan(
        cls,
        buy_once_price: float,
        plan: SellingPlan,
    ) -> SubscriptionOffer | None:
        name = str(plan.get("name") or "")
        weeks = cls.cadence_weeks_from_name(name)
        if weeks is None:
            return None
        raw_pct = plan.get("adjustmentPercentage")
        pct = float(raw_pct) if isinstance(raw_pct, (int, float)) else 0.0
        price = round(buy_once_price * (1 - pct / 100), 2)
        return cls(
            price=price,
            cadence_weeks=weeks,
            plan_id=str(plan["id"]) if plan.get("id") else None,
            name=name or None,
        )

    @classmethod
    def from_selling_plans(
        cls,
        buy_once_price: float,
        selling_plans: list[SellingPlan],
    ) -> tuple[SubscriptionOffer, ...]:
        return tuple(
            offer
            for plan in selling_plans
            if (offer := cls.from_selling_plan(buy_once_price, plan)) is not None
        )


Offer = Annotated[
    BuyOnceOffer | SubscriptionOffer,
    Field(discriminator="kind"),
]


def default_offers(price: float) -> tuple[Offer, ...]:
    return (BuyOnceOffer.from_price(price),)
