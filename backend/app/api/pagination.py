"""Helpers for paginated list responses."""

import math
from typing import Any


def build_page(items: list[Any], total: int, page: int, page_size: int) -> dict:
    pages = math.ceil(total / page_size) if page_size > 0 else 1
    return {"items": items, "total": total, "page": page, "page_size": page_size, "pages": pages}
