from __future__ import annotations

from dataclasses import dataclass, field

PASS, WARN, FAIL, INFO = "pass", "warn", "fail", "info"

# Evidence levels (spec P2-9). Finding an element is not the same as checking its content.
FOUND = "found"        # found automatically: an element is present in the text
CHECKED = "checked"    # checked automatically: a rule was evaluated on the content
MANUAL = "manual"      # requires a manual check
HUMAN = "human"        # checked by a human: reviewer, date and basis recorded


@dataclass
class Item:
    status: str
    label: str
    note: str = ""
    level: str = ""
    note_ru: str = ""
    label_ru: str = ""


@dataclass
class Check:
    key: str
    title: str
    status: str = PASS
    summary: str = ""
    items: list[Item] = field(default_factory=list)
    summary_ru: str = ""

    def add(self, status: str, label: str, note: str = "", level: str = "", note_ru: str = "", label_ru: str = "") -> None:
        self.items.append(Item(status, label, note, level, note_ru, label_ru))

    def settle(self) -> "Check":
        """Overall status = worst item status (fail > warn > pass/info)."""
        order = {FAIL: 3, WARN: 2, PASS: 1, INFO: 0}
        if self.items:
            worst = max(self.items, key=lambda i: order[i.status]).status
            self.status = worst if worst != INFO else PASS
        return self
