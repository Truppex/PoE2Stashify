"""Stash total: remembers the items of every scanned tab and the total value per day, separately per league.

Only item id, position and count are stored. The value is always computed with current prices, so the total
also reflects price changes. The daily history keeps the total last computed on each day.

A tab is recognized by its content (same items in the same places), because the program cannot read tab
names. Special tabs such as Currency have fixed slots and are recognized by their kind.
"""
import datetime
import json
import re
import time

from paths import DATA

GENERIC = {"Tab", "Quad tab", "Sub-page", "Special tab"}       # kinds that a stash can have many of
OLD_TITLES = {"Quad-Tab": "Quad tab", "Unterseite": "Sub-page", "Spezial-Tab": "Special tab"}
SAME = .35              # from this similarity on, a scan counts as the same tab
NEAR = 8                # position difference in 1080p pixels that still counts as the same place
KEEP_DAYS = 120
THIN_DIV = 1            # less trade (in div) counts as a thin market; same limit as in the overlay


def file_for(league):
    return DATA / ("stash_" + (re.sub(r"\W+", "_", league) or "league") + ".json")


def entries(found):
    """Recognized items of a scan as [[id, x, y, count]]."""
    return [[e["item"]["id"], int(round(e["x"])), int(round(e["y"])), int(e["count"])]
            for e in found if e.get("item")]


def similarity(a, b):
    """0 to 1: how many items lie in the same place, weighted by similar counts."""
    if not a or not b:
        return 0.0
    by_id = {}
    for n, (id_, x, y, c) in enumerate(b):
        by_id.setdefault(id_, []).append((n, x, y, c))
    used, score = set(), 0.0
    for id_, x, y, c in a:
        for n, x2, y2, c2 in by_id.get(id_, ()):
            if n not in used and abs(x - x2) <= NEAR and abs(y - y2) <= NEAR:
                used.add(n)
                score += .5 + .5 * min(c, c2) / max(c, c2, 1)
                break
    return score / max(len(a), len(b))


def thin(item):
    return (item.get("volume") or 0) < THIN_DIV


class Stash:
    def __init__(self, league):
        self.league, self.file = league, file_for(league)
        self.tabs, self.days = [], {}
        try:
            d = json.loads(self.file.read_text(encoding="utf-8"))
            tabs = [t for t in d.get("tabs", []) if isinstance(t, dict) and {"id", "title", "items", "time"} <= t.keys()]
            for t in tabs:
                t["title"] = OLD_TITLES.get(t["title"], t["title"])
            days = {k: float(v) for k, v in (d.get("days") or {}).items()
                    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(k)) and isinstance(v, (int, float))}
            self.tabs, self.days = tabs, days
        except (OSError, ValueError, TypeError, AttributeError):
            pass

    def save(self):
        tmp = self.file.with_suffix(".tmp")
        tmp.write_text(json.dumps({"league": self.league, "tabs": self.tabs, "days": self.days}, ensure_ascii=False),
                       encoding="utf-8")
        tmp.replace(self.file)

    def find(self, title, items):
        """Remembered tab this scan belongs to, or None."""
        same = [t for t in self.tabs if t["title"] == title]
        best = max(same, key=lambda t: similarity(items, t["items"]), default=None)
        if best and similarity(items, best["items"]) >= SAME:
            return best
        if title not in GENERIC and len(same) == 1:     # special tab with fixed slots: usually there is only one
            return same[0]
        return None

    def record(self, title, found, now=None):
        """Take over a scan. Returns (tab, new) or (None, False) if it contained nothing with a value."""
        items = entries(found)
        if not items:
            return None, False
        tab = self.find(title, items)
        new = tab is None
        if new:
            tab = {"id": max((t["id"] for t in self.tabs), default=0) + 1, "title": title}
            self.tabs.append(tab)
        tab.update(items=items, time=now or time.time())
        return tab, new

    def forget(self, tab_id=None):
        """Forget one tab; without an id all tabs and the history."""
        if tab_id is None:
            self.tabs, self.days = [], {}
        else:
            self.tabs = [t for t in self.tabs if t["id"] != tab_id]

    @staticmethod
    def value(tab, by_id, skip_thin=False):
        total = 0.0
        for id_, _, _, count in tab["items"]:
            i = by_id.get(id_)
            if i and i.get("divine") and not (skip_thin and thin(i)):
                total += i["divine"] * count
        return total

    def total(self, by_id, skip_thin=False):
        return sum(self.value(t, by_id, skip_thin) for t in self.tabs)

    def note_day(self, total, today=None):
        """Keep the total for today and drop old days."""
        today = today or datetime.date.today()
        self.days[today.isoformat()] = round(total, 5)
        cut = (today - datetime.timedelta(days=KEEP_DAYS)).isoformat()
        self.days = {k: v for k, v in self.days.items() if k >= cut}

    def before(self, today=None):
        """(date, value) of the last day before today, or None."""
        today = (today or datetime.date.today()).isoformat()
        old = sorted(k for k in self.days if k < today)
        return (datetime.date.fromisoformat(old[-1]), self.days[old[-1]]) if old else None

    def summary(self, by_id, skip_thin=False, today=None):
        """For display: total, number of tabs, change since the last day before today."""
        total = self.total(by_id, skip_thin)
        prev = self.before(today)
        return {"total": total, "tabs": len(self.tabs), "since": prev[0] if prev else None,
                "delta": total - prev[1] if prev else None,
                "oldest": min((t["time"] for t in self.tabs), default=None)}
