"""Shared type aliases used across domain modules."""

from __future__ import annotations

from typing import Literal

RetailerId = Literal["PC", "PB", "BP", "HB", "PS", "PO", "SD"]
Category = Literal["litter", "dry", "wet"]
BaseUnit = Literal["kg", "L", "count"]
RunStatus = Literal["complete", "partial", "catastrophic"]
OfferKind = Literal["once", "subscription", "intro"]
OfferFilter = Literal["all", "once", "subscription", "intro"]
