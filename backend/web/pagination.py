from dataclasses import dataclass
from math import ceil

PAGE_SIZE = 25


@dataclass(frozen=True)
class Pager:
    """Where a page sits in a longer list: which page, out of how many rows."""

    number: int
    total: int
    pages: int

    @classmethod
    def for_request(cls, requested_page: int, total: int) -> "Pager":
        pages = max(1, ceil(total / PAGE_SIZE))
        # A page number outside the list (0, -3, 999) lands on the nearest real page
        return cls(number=min(max(requested_page, 1), pages), total=total, pages=pages)

    @property
    def offset(self) -> int:
        return (self.number - 1) * PAGE_SIZE

    @property
    def has_previous(self) -> bool:
        return self.number > 1

    @property
    def has_next(self) -> bool:
        return self.number < self.pages
