from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class LineItem:
    sku: str
    unit_price_cents: int
    quantity: int


@dataclass
class Order:
    items: List[LineItem] = field(default_factory=list)
    discount_code: Optional[str] = None
    shipping_cents: int = 599
