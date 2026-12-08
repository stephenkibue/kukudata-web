"""
KukuData — reference implementation of the CORRECTED farm calculations.

Pure Python, standard library only. No database, no UI.

Purpose: the rebuild must produce the same numbers as this file. Port it to
TypeScript (src/domain/) and make the port pass every case in
golden-cases.json. This file is the rulebook; docs/domain-rules.md explains
each rule in words.

It deliberately differs from legacy/streamlit/db.py in eight places. Those
differences are the confirmed defects listed in docs/acceptance-tests.md.

Run:  python3 calc_reference.py            -> prints every golden case
      python3 calc_reference.py --write    -> rewrites golden-cases.json
"""
from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

BAG_KG = 50
INITIAL_CHICK_WEIGHT_G = 40
DAYS_PER_MONTH = 30.4375
DEFAULT_HOUSING_LIFE_MONTHS = 60

EGG_LAYING_BREEDS = {"Layers", "Kienyeji"}
FCR_BREEDS = {"Broilers"}


def d(s: str) -> date:
    return date.fromisoformat(s)


def cycle_day(start: str, today: str, closed_at: str | None) -> int:
    """Day 1 is the start date. A closed batch stops ageing on its closing date."""
    end = d(closed_at) if closed_at else d(today)
    return max(1, (end - d(start)).days + 1)


def latest_weight_g(logs: list[dict]) -> float:
    """The weight from the most recent LOG DATE that has a weight.
    Never by time saved: correcting an old day must not change this."""
    weighed = [l for l in logs if (l.get("weight_sample_g") or 0) > 0]
    if not weighed:
        return 0.0
    return float(max(weighed, key=lambda l: l["log_date"])["weight_sample_g"])


def feed_cost_of(log: dict, flock_feed_price_per_bag: float) -> float:
    """Use the cost stored on the day. Rows saved before cost was stored have
    feed but no cost: price those rows, and only those rows, at the flock price."""
    cost = float(log.get("feed_cost") or 0)
    kg = float(log.get("feed_kg") or 0)
    if cost == 0 and kg > 0:
        return kg / BAG_KG * flock_feed_price_per_bag
    return cost


def non_feed_costs(flock: dict) -> float:
    """Itemised costs win when any are filled; otherwise the old single figure."""
    items = sum(float(flock.get(k) or 0) for k in
                ("cost_chicks", "cost_vaccines", "cost_labour", "cost_other"))
    return items if items > 0 else float(flock.get("other_costs") or 0)


def housing_share(housing_cost: float, life_months: int | None, days: int,
                  open_batches: int) -> float:
    """Housing is a monthly cost, charged for the time a batch occupied the
    house and split equally across the batches open at the same time."""
    life = max(1, int(life_months or DEFAULT_HOUSING_LIFE_MONTHS))
    monthly = float(housing_cost or 0) / life
    return monthly * (days / DAYS_PER_MONTH) / max(1, open_batches)


def vaccination(vax: list[dict], day: int) -> dict:
    """Due = scheduled on or before today and not marked N/A.
    Done = marked Given. Skipped is NOT done."""
    due = [v for v in vax if v["scheduled_day"] <= day and v["status"] != "N/A"]
    given = [v for v in due if v["status"] == "Given"]
    overdue = [v for v in due if v["status"] == "Pending"]
    pct = round(100 * len(given) / len(due), 1) if due else None
    return {"vax_due": len(due), "vax_given": len(given),
            "vax_overdue": len(overdue), "vax_pct": pct}


def compute(flock: dict, logs: list[dict], vax: list[dict], farmer: dict, today: str) -> dict:
    breed = flock["breed_type"]
    initial = int(flock["initial_birds"])
    day = cycle_day(flock["start_date"], today, flock.get("closed_at"))

    deaths = sum(int(l.get("mortality") or 0) for l in logs)
    sold = sum(int(l.get("birds_sold") or 0) for l in logs)
    alive = max(0, initial - deaths - sold)
    mort_pct = 100 * deaths / initial if initial else 0.0

    feed_kg = sum(float(l.get("feed_kg") or 0) for l in logs)
    feed_spend = sum(feed_cost_of(l, float(flock["feed_price_per_bag"])) for l in logs)

    eggs_collected = sum(int(l.get("eggs_collected") or 0) for l in logs)
    eggs_lost = sum(int(l.get("eggs_lost") or 0) for l in logs)
    eggs_saleable = max(0, eggs_collected - eggs_lost)
    # An ESTIMATE of egg value, never "revenue": no sale is recorded.
    egg_value_estimate = eggs_saleable * float(flock.get("egg_price") or 0)
    bird_sales = sum(float(l.get("sale_amount") or 0) for l in logs)
    income = egg_value_estimate + bird_sales

    other = non_feed_costs(flock)
    housing = housing_share(farmer.get("housing_cost", 0), farmer.get("housing_life_months"),
                            day, farmer.get("open_batches", 1))
    total_costs = feed_spend + other + housing

    weight = latest_weight_g(logs)
    fcr = None
    if breed in FCR_BREEDS and weight > INITIAL_CHICK_WEIGHT_G and feed_kg > 0:
        # Every bird the feed grew: those still here and those already sold.
        gain_kg = (alive + sold) * (weight - INITIAL_CHICK_WEIGHT_G) / 1000
        if gain_kg > 0:
            fcr = feed_kg / gain_kg

    feed_cost_per_egg = None
    if breed in EGG_LAYING_BREEDS and eggs_saleable > 0:
        feed_cost_per_egg = feed_spend / eggs_saleable

    feed_cost_per_kg_gain = None
    if fcr is not None:
        gain_kg = (alive + sold) * (weight - INITIAL_CHICK_WEIGHT_G) / 1000
        feed_cost_per_kg_gain = feed_spend / gain_kg

    days_logged = len({l["log_date"] for l in logs})
    completeness = min(100.0, 100 * days_logged / day)

    out = {
        "cycle_day": day,
        "birds_alive": alive,
        "deaths": deaths,
        "birds_sold": sold,
        "mortality_pct": round(mort_pct, 2),
        "feed_kg": round(feed_kg, 2),
        "feed_spend": round(feed_spend, 2),
        "eggs_collected": eggs_collected,
        "eggs_saleable": eggs_saleable,
        "egg_value_estimate": round(egg_value_estimate, 2),
        "bird_sales": round(bird_sales, 2),
        "income": round(income, 2),
        "non_feed_costs": round(other, 2),
        "housing_share": round(housing, 2),
        "total_costs": round(total_costs, 2),
        "feed_margin": round(income - feed_spend, 2),
        "net_profit": round(income - total_costs, 2),
        "latest_weight_g": weight,
        "fcr": None if fcr is None else round(fcr, 3),
        "feed_cost_per_egg": None if feed_cost_per_egg is None else round(feed_cost_per_egg, 2),
        "feed_cost_per_kg_gain": None if feed_cost_per_kg_gain is None else round(feed_cost_per_kg_gain, 2),
        "days_logged": days_logged,
        "completeness_pct": round(completeness, 1),
    }
    out.update(vaccination(vax, day))
    out["recent_feed_cost_per_egg"] = recent_feed_cost_per_egg(flock, logs, today)
    return out


def recent_feed_cost_per_egg(flock: dict, logs: list[dict], today: str,
                              window_days: int = 7, min_days: int = 3) -> float | None:
    """The headline number for laying birds: feed cost per saleable egg over the
    last 7 calendar days (today included). The whole-cycle figure carries months
    of rearing feed from before the first egg, so it tells a farmer nothing about
    this week. Needs records on at least 3 of the 7 days, otherwise None."""
    if flock["breed_type"] not in EGG_LAYING_BREEDS:
        return None
    recent = [l for l in logs if 0 <= (d(today) - d(l["log_date"])).days < window_days]
    if len({l["log_date"] for l in recent}) < min_days:
        return None
    eggs = sum(max(0, int(l.get("eggs_collected") or 0) - int(l.get("eggs_lost") or 0)) for l in recent)
    if eggs <= 0:
        return None
    cost = sum(feed_cost_of(l, float(flock["feed_price_per_bag"])) for l in recent)
    return round(cost / eggs, 2)


def validate_entry(entry: dict, flock: dict, birds_alive: int, today: str) -> list[str]:
    """Returns the codes of every problem that must block a save."""
    p = []
    lays = flock["breed_type"] in EGG_LAYING_BREEDS
    if d(entry["log_date"]) > d(today):
        p.append("date_in_future")
    if d(entry["log_date"]) < d(flock["start_date"]):
        p.append("date_before_start")
    if entry.get("mortality", 0) > birds_alive:
        p.append("deaths_exceed_alive")
    if lays and entry.get("eggs_collected", 0) > birds_alive * 1.05:
        p.append("eggs_exceed_hens")
    if entry.get("eggs_lost", 0) > entry.get("eggs_collected", 0):
        p.append("eggs_lost_exceed_collected")
    w = entry.get("weight_sample_g")
    if w is not None and w == 0:
        p.append("weight_ticked_but_zero")
    if w is not None and 0 < w < 50:
        p.append("weight_looks_like_kilos")
    if entry.get("birds_sold", 0) > birds_alive:
        p.append("sold_exceed_alive")
    if entry.get("birds_sold", 0) > 0 and not entry.get("sale_amount"):
        p.append("sold_without_amount")
    if entry.get("mortality", 0) + entry.get("birds_sold", 0) > birds_alive:
        p.append("deaths_plus_sold_exceed_alive")
    return sorted(set(p))


# --------------------------------------------------------------------------
# Golden cases
# --------------------------------------------------------------------------
def _log(day_iso, feed_kg=0, price=None, **kw):
    row = {"log_date": day_iso, "feed_kg": feed_kg, "mortality": 0, "eggs_collected": 0,
           "eggs_lost": 0, "weight_sample_g": None, "birds_sold": 0, "sale_amount": 0}
    row["feed_cost"] = round(feed_kg / BAG_KG * price, 2) if price else 0
    row.update(kw)
    return row


def _days(start_iso, n):
    from datetime import timedelta
    s = d(start_iso)
    return [(s + timedelta(days=i)).isoformat() for i in range(n)]


def cases() -> list[dict]:
    out = []
    broiler = {"breed_type": "Broilers", "initial_birds": 500, "start_date": "2026-10-01",
               "feed_price_per_bag": 4500, "egg_price": 0, "closed_at": None}
    layer = {"breed_type": "Layers", "initial_birds": 300, "start_date": "2026-05-01",
             "feed_price_per_bag": 3900, "egg_price": 15, "closed_at": None}
    no_house = {"housing_cost": 0, "housing_life_months": 60, "open_batches": 1}

    # 1. Latest weight is chosen by log date, even when an older day was saved last.
    days = _days("2026-10-01", 35)
    logs = [_log(x, 50, 4500) for x in days]
    logs[20]["weight_sample_g"] = 900
    logs[34]["weight_sample_g"] = 1700
    logs = logs[:20] + logs[21:] + [logs[20]]   # day 21 is last in save order
    out.append({"name": "latest weight by date, not by save order",
                "defect": 1, "today": "2026-11-04",
                "flock": broiler, "logs": logs, "vax": [], "farmer": no_house})

    # 2 + 3. One FCR everywhere, counting sold birds, costed at the batch's own price.
    b2 = dict(broiler, initial_birds=100, start_date="2026-10-01")
    days = _days("2026-10-01", 40)
    logs = [_log(x, 7, 4500) for x in days]
    logs[38]["weight_sample_g"] = 1800
    logs[39].update(weight_sample_g=1800, birds_sold=80, sale_amount=57600)
    out.append({"name": "FCR after selling 80 of 100 birds",
                "defect": "2,3", "today": "2026-11-09",
                "flock": b2, "logs": logs, "vax": [], "farmer": no_house})

    # 5. A closed batch stops ageing.
    b5 = dict(b2, closed_at="2026-11-09")
    out.append({"name": "closed batch read 30 days later",
                "defect": 5, "today": "2026-12-09",
                "flock": b5, "logs": logs, "vax": [], "farmer": no_house})

    # 6. Skipped vaccines are not done; N/A is excluded; nothing due gives null.
    vax = [{"scheduled_day": 0, "status": "Given"}, {"scheduled_day": 7, "status": "Skipped"},
           {"scheduled_day": 14, "status": "Pending"}, {"scheduled_day": 21, "status": "N/A"},
           {"scheduled_day": 56, "status": "Pending"}]
    out.append({"name": "vaccination: given 1 of 3 due, 1 overdue",
                "defect": 6, "today": "2026-10-25",
                "flock": dict(broiler), "logs": [], "vax": vax, "farmer": no_house})
    out.append({"name": "vaccination: nothing due yet gives null, not 100",
                "defect": 6, "today": "2026-10-01",
                "flock": dict(broiler), "logs": [],
                "vax": [{"scheduled_day": 7, "status": "Pending"}], "farmer": no_house})

    # 7. Egg value is an estimate on saleable eggs.
    days = _days("2026-11-01", 10)
    logs = [_log(x, 34.5, 3900, eggs_collected=240, eggs_lost=6) for x in days]
    out.append({"name": "layers: estimate on saleable eggs, cost per egg",
                "defect": 7, "today": "2026-11-10",
                "flock": layer, "logs": logs, "vax": [], "farmer": no_house})

    # Headline cost per egg uses the last 7 days, not the whole cycle.
    days = _days("2026-05-01", 194)
    logs = [_log(x, 30, 3900) for x in days[:140]]                       # rearing: feed, no eggs
    logs += [_log(x, 34.5, 3900, eggs_collected=240, eggs_lost=6) for x in days[140:]]
    out.append({"name": "layers: whole-cycle cost per egg versus last 7 days",
                "defect": None, "today": "2026-11-10",
                "flock": layer, "logs": logs, "vax": [], "farmer": no_house})
    out.append({"name": "layers: only 2 days recorded this week gives no headline",
                "defect": None, "today": "2026-11-10",
                "flock": layer, "logs": logs[:140] + logs[-2:], "vax": [], "farmer": no_house})

    # 8. Housing by time in use, split across open batches.
    house = {"housing_cost": 120000, "housing_life_months": 60, "open_batches": 1}
    out.append({"name": "housing: 42-day broiler batch, one batch in the house",
                "defect": 8, "today": "2026-11-11",
                "flock": dict(broiler), "logs": [], "vax": [], "farmer": house})
    out.append({"name": "housing: 194-day layer batch sharing the house with one other",
                "defect": 8, "today": "2026-11-10",
                "flock": dict(layer), "logs": [], "vax": [], "farmer": dict(house, open_batches=2)})

    # Legacy rows with feed but no stored cost are priced row by row.
    days = _days("2026-11-01", 4)
    logs = [_log(days[0], 50), _log(days[1], 50), _log(days[2], 50, 4200), _log(days[3], 50, 4200)]
    out.append({"name": "feed spend: two legacy rows without cost, two with",
                "defect": None, "today": "2026-11-04",
                "flock": dict(layer, start_date="2026-11-01"), "logs": logs, "vax": [], "farmer": no_house})

    # Itemised costs replace the old single figure; kienyeji earns both ways.
    kien = {"breed_type": "Kienyeji", "initial_birds": 200, "start_date": "2026-08-01",
            "feed_price_per_bag": 3900, "egg_price": 25, "closed_at": None,
            "other_costs": 9999, "cost_chicks": 22000, "cost_vaccines": 4000,
            "cost_labour": 0, "cost_other": 1500}
    days = _days("2026-11-01", 5)
    logs = [_log(x, 20, 3900, eggs_collected=70, eggs_lost=2) for x in days]
    logs[2].update(mortality=2)
    logs[4].update(birds_sold=10, sale_amount=9000)
    out.append({"name": "kienyeji: eggs and bird sales, itemised costs",
                "defect": None, "today": "2026-11-05",
                "flock": kien, "logs": logs, "vax": [], "farmer": no_house})

    for c in out:
        c["expected"] = compute(c["flock"], c["logs"], c["vax"], c["farmer"], c["today"])
    return out


def validation_cases() -> list[dict]:
    flock = {"breed_type": "Layers", "start_date": "2026-11-01"}
    base = {"log_date": "2026-11-20", "mortality": 0, "eggs_collected": 0, "eggs_lost": 0,
            "weight_sample_g": None, "birds_sold": 0, "sale_amount": 0}
    tests = [
        ("clean entry", {}),
        ("future date", {"log_date": "2026-11-22"}),
        ("before the batch started", {"log_date": "2026-10-31"}),
        ("more deaths than birds", {"mortality": 301}),
        ("more eggs than hens", {"eggs_collected": 316}),
        ("eggs within 5 percent tolerance", {"eggs_collected": 315}),
        ("lost more eggs than collected", {"eggs_collected": 10, "eggs_lost": 11}),
        ("weighed but zero", {"weight_sample_g": 0}),
        ("weight typed in kilos", {"weight_sample_g": 1.8}),
        ("sold more than alive", {"birds_sold": 301, "sale_amount": 1000}),
        ("sold with no money", {"birds_sold": 5}),
        ("deaths plus sold exceed alive", {"mortality": 200, "birds_sold": 150, "sale_amount": 5000}),
    ]
    out = []
    for name, change in tests:
        entry = dict(base, **change)
        out.append({"name": name, "flock": flock, "birds_alive": 300, "today": "2026-11-21",
                    "entry": entry, "expected": validate_entry(entry, flock, 300, "2026-11-21")})
    return out


if __name__ == "__main__":
    data = {"calculation_cases": cases(), "validation_cases": validation_cases()}
    if "--write" in sys.argv:
        Path(__file__).with_name("golden-cases.json").write_text(json.dumps(data, indent=1))
        print("wrote golden-cases.json")
    for c in data["calculation_cases"]:
        e = c["expected"]
        print(f"- {c['name']}\n    day {e['cycle_day']}, alive {e['birds_alive']}, fcr {e['fcr']}, "
              f"feed {e['feed_spend']:,.0f}, income {e['income']:,.0f}, housing {e['housing_share']:,.0f}, "
              f"net {e['net_profit']:,.0f}, cost/egg {e['feed_cost_per_egg']}, cost/kg {e['feed_cost_per_kg_gain']}, "
              f"complete {e['completeness_pct']}%, vax {e['vax_given']}/{e['vax_due']} = {e['vax_pct']}")
    for c in data["validation_cases"]:
        print(f"- {c['name']}: {c['expected']}")
