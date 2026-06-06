"""Shared type aliases used across domain modules."""

from __future__ import annotations

from typing import Literal

RetailerId = Literal["PC", "PB", "BP", "MW", "HB", "PS", "PO", "SD"]
Category = Literal["litter", "dry", "wet"]
BaseUnit = Literal["kg", "L", "count"]
RunStatus = Literal["complete", "partial", "catastrophic"]
OfferKind = Literal["once", "subscription"]
OfferFilter = Literal["all", "once", "subscription"]
