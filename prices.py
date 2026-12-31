"""Download prices and icons from poe.ninja and cache them locally."""
import json
import re
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from paths import DATA

CACHE = DATA / "cache"
ICONS = CACHE / "icons"
API = "https://poe.ninja/poe2/api/economy/exchange/current/overview"
TYPES = ["Currency", "Fragments", "Abyss", "UncutGems", "LineageSupportGems", "Essences",
         "SoulCores", "Idols", "Runes", "Ritual", "Expedition", "Delirium", "Breach",
         "Verisium", "Forgemarks"]
ICON_HOST = "https://assets.poe.ninja/"
HEADERS = {"User-Agent": "Stashify/1.3"}
FORMAT = 2               # version of the cache file; older ones are downloaded again


def _get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=20) as r:
        return r.read()


def icon_path(url):
    name = re.sub(r"[^a-z0-9.]+", "_", url[len(ICON_HOST):].lower())
    return ICONS / name


def leagues():
    """Names of the current leagues, the ones with prices first."""
    d = json.loads(_get("https://poe.ninja/poe2/api/data/index-state"))
    return [l["name"] for l in sorted(d["economyLeagues"], key=lambda l: not l.get("indexed"))]


def load(league, max_age_min=30, force=False):
    """Returns {"time", "rates", "items": [{id, name, category, image, divine, volume, change, spark}]}.

    change = price change over the last 7 days in %, spark = history of those days (one value in % each)."""
    ICONS.mkdir(parents=True, exist_ok=True)
    file = CACHE / ("prices_" + re.sub(r"\W+", "_", league) + ".json")
    old = json.loads(file.read_text(encoding="utf-8")) if file.exists() else None
    if old and old.get("format") != FORMAT:
        old = None
    if old and not force and time.time() - old["time"] < max_age_min * 60:
        return old
    items, rates, failed = {}, None, []
    for t in TYPES:
        try:
            d = json.loads(_get(API + "?" + urllib.parse.urlencode({"league": league, "type": t})))
        except Exception as e:  # network error: keep the category from the old data
            failed.append(f"{t}: {e}")
            continue
        if d["core"]["primary"] != "divine":
            raise RuntimeError("poe.ninja no longer returns prices in Divine")
        rates = rates or d["core"]["rates"]
        price = {l["id"]: l.get("primaryValue") for l in d["lines"]}
        volume = {l["id"]: l.get("volumePrimaryValue") for l in d["lines"]}
        spark = {l["id"]: l.get("sparkline") or {} for l in d["lines"]}
        for i in d["items"]:
            if i.get("image", "").startswith(ICON_HOST):
                items[i["id"]] = {"id": i["id"], "name": i["name"], "category": t,
                                  "image": i["image"], "divine": price.get(i["id"]),
                                  "volume": volume.get(i["id"]),
                                  "change": spark.get(i["id"], {}).get("totalChange"),
                                  "spark": [v for v in spark.get(i["id"], {}).get("data") or [] if v is not None]}
        time.sleep(0.2)
    if failed and old:
        items = {**{i["id"]: i for i in old["items"]}, **items}
        rates = rates or old["rates"]
    if not items:
        raise RuntimeError("No prices loaded. " + "; ".join(failed))
    data = {"format": FORMAT, "time": old["time"] if failed and old else time.time(), "rates": rates,
            "items": list(items.values()), "failed": failed}
    urls = {i["image"] for i in data["items"] if not icon_path(i["image"]).exists()}

    def fetch(u):
        try:
            icon_path(u).write_bytes(_get(u))
        except Exception as e:
            failed.append(f"Icon {u}: {e}")
    with ThreadPoolExecutor(4) as ex:
        list(ex.map(fetch, urls))
    file.write_text(json.dumps(data), encoding="utf-8")
    return data


if __name__ == "__main__":
    d = load("Conquerors of Wraeclast", force=True)
    print(len(d["items"]), "Items,", len(list(ICONS.iterdir())), "Icons,", d["rates"], d["failed"])
