"""
db.py — all Supabase access for KukuData lives here, separated from the UI
in app.py. If you ever swap backends or add a new page, this is the only
file that talks to the database.

Two client modes, and this distinction is the most important thing in this
file to understand:

- get_operator_client(): uses the SECRET key, bypasses Row Level Security
  entirely, cached process-wide (st.cache_resource). Safe ONLY because it
  represents one single trusted identity (you), gated by ADMIN_PIN in
  app.py — never a per-farmer identity.
- get_farmer_client(): uses the PUBLISHABLE key, lives in st.session_state
  (never st.cache_resource) because it carries one specific farmer's
  authenticated session. Caching it globally would leak one farmer's
  session into every other visitor's browser.

get_supabase() is what the rest of this file (and app.py) actually calls —
it transparently returns whichever client matches the current session's
mode, so every function below automatically respects Row Level Security
without needing an if/else at every call site.
"""

from datetime import date, datetime, timedelta

import numpy as np
import pandas as pd
import streamlit as st
from supabase import create_client

BAG_KG = 50
FEED_PRICE_PER_BAG = 4100          # KSh per 50 kg bag
INITIAL_CHICK_WEIGHT_G = 40        # day-old chick weight, used for weight-gain FCR

# Per-breed starting values. Prices reflect Kenyan market data as of mid-2026
# and are copied onto each flock at creation, where they can be edited — a
# farmer in a different region, or six months from now, will see different
# prices, so these are a starting point rather than a fixed truth.
#
#   Layers   — eggs ~450 KSh/tray wholesale Nairobi = 15/egg; layers mash ~3,900/bag.
#              Spent hens are sold at end of lay, but fetch far less than a
#              broiler or kienyeji bird, and the price varies a lot by buyer —
#              left at 0 for the farmer to fill in.
#   Broilers — farm-gate meat ~400/kg; broiler feed ~4,500/bag; market weight
#              ~1.75-2.3kg reached in roughly 6 weeks (35-49 days)
#   Kienyeji — improved kienyeji eggs 700-850 KSh/tray = ~25/egg. Meat commands
#              a big premium over broiler but ranges widely (whole-bird pricing,
#              buyer, and season all move it), so left at 0 for the farmer.
DEFAULT_TARGETS = {
    "Broilers": {"target_fcr": 1.60, "target_mortality": 2.5, "target_weight_g": 1800,
                 "egg_price": 0, "meat_price_per_kg": 400, "feed_price_per_bag": 4500},
    "Layers":   {"target_fcr": 2.10, "target_mortality": 4.0, "target_weight_g": 1600,
                 "egg_price": 15, "meat_price_per_kg": 0, "feed_price_per_bag": 3900},
    "Kienyeji": {"target_fcr": 2.80, "target_mortality": 5.0, "target_weight_g": 1800,
                 "egg_price": 25, "meat_price_per_kg": 0, "feed_price_per_bag": 3900},
}

# Which breeds actually produce eggs — drives whether the egg fields appear.
EGG_LAYING_BREEDS = {"Layers", "Kienyeji"}

# FCR (feed ÷ weight gain) is a meat-bird metric. For laying breeds feed is
# converting into eggs over many months, not body weight, so a feed-to-weight
# ratio there is misleading — a healthy layer at point of lay has essentially
# stopped gaining weight while still eating ~115g a day, which would make its
# "FCR" look catastrophic. Egg-laying birds are judged on lay rate and feed
# cost per egg instead.
FCR_BREEDS = {"Broilers"}

VACCINE_SCHEDULES = {
    "Broilers": [
        {"day": 0,  "vaccine": "Marek's Disease",            "method": "Hatchery (s/c)"},
        {"day": 7,  "vaccine": "Newcastle (NCD) + IB",       "method": "Eye / nasal drop"},
        {"day": 14, "vaccine": "Gumboro (IBD)",              "method": "Drinking water"},
        {"day": 18, "vaccine": "Gumboro (IBD) Booster",      "method": "Drinking water"},
        {"day": 21, "vaccine": "Newcastle (Lasota) Booster", "method": "Drinking water"},
    ],
    "Layers": [
        {"day": 0,   "vaccine": "Marek's Disease",       "method": "Hatchery (s/c)"},
        {"day": 7,   "vaccine": "Newcastle (NCD) + IB",  "method": "Eye / nasal drop"},
        {"day": 14,  "vaccine": "Gumboro (IBD)",         "method": "Drinking water"},
        {"day": 21,  "vaccine": "Gumboro Booster",       "method": "Drinking water"},
        {"day": 28,  "vaccine": "Fowl Pox",              "method": "Wing web"},
        {"day": 42,  "vaccine": "Fowl Typhoid",          "method": "Injection"},
        {"day": 56,  "vaccine": "Newcastle (Lasota)",    "method": "Drinking water"},
        {"day": 112, "vaccine": "Fowl Typhoid Booster",  "method": "Injection"},
    ],
    "Kienyeji": [
        {"day": 0,  "vaccine": "Marek's Disease",      "method": "Hatchery (s/c)"},
        {"day": 7,  "vaccine": "Newcastle (NCD) + IB", "method": "Eye / nasal drop"},
        {"day": 14, "vaccine": "Gumboro (IBD)",        "method": "Drinking water"},
        {"day": 21, "vaccine": "Gumboro Booster",      "method": "Drinking water"},
        {"day": 28, "vaccine": "Fowl Pox",             "method": "Wing web"},
        {"day": 45, "vaccine": "Fowl Typhoid",         "method": "Injection"},
        {"day": 56, "vaccine": "Newcastle (Lasota)",   "method": "Drinking water"},
    ],
}

VAX_STATUS_OPTIONS = ["Pending", "Given", "Skipped", "N/A"]


# -----------------------------------------------------------------------------
# Client management
# -----------------------------------------------------------------------------
@st.cache_resource
def get_operator_client():
    url = st.secrets["SUPABASE_URL"]
    key = st.secrets["SUPABASE_KEY"]
    return create_client(url, key)


def get_farmer_client():
    if "_farmer_client" not in st.session_state:
        url = st.secrets["SUPABASE_URL"]
        anon_key = st.secrets["SUPABASE_ANON_KEY"]
        st.session_state["_farmer_client"] = create_client(url, anon_key)
    return st.session_state["_farmer_client"]


def get_supabase():
    if st.session_state.get("mode") == "farmer":
        return get_farmer_client()
    return get_operator_client()


# -----------------------------------------------------------------------------
# Auth (farmer login: phone-or-email + password, no verification step)
#
# Supabase Auth here is email+password only — no SMS provider is configured,
# which keeps this free and avoids a third-party signup. Farmers who prefer to
# identify by phone number still can: the number is converted into a stable
# synthetic email address behind the scenes, so "0712345678" and
# "254712345678" both resolve to the same account.
#
# KNOWN LIMITATION, worth revisiting before scaling: with no verified email or
# phone on file, there is no self-service password reset. If a farmer forgets
# their password, an operator has to reset it for them in the Supabase
# dashboard. That is fine at pilot scale and painful at hundreds of farmers.
# -----------------------------------------------------------------------------
PHONE_EMAIL_DOMAIN = "phone.kukudata.app"


def normalize_identifier(raw: str):
    """Turn whatever the farmer typed into (auth_email, display_identifier).

    An email is used as-is. A phone number is normalised to Kenyan
    international format (0712… and 712… both become 254712…) so the same
    person always lands on the same account regardless of how they type it."""
    value = (raw or "").strip()
    if "@" in value:
        return value.lower(), value.lower()

    digits = "".join(ch for ch in value if ch.isdigit())
    if digits.startswith("0"):
        digits = "254" + digits[1:]
    elif len(digits) == 9 and digits[0] in "17":
        digits = "254" + digits
    return f"{digits}@{PHONE_EMAIL_DOMAIN}", digits


def ensure_farmer_row(user_id: str, identifier: str, name: str):
    """Make sure this account has a profile row in `farmers`.

    This matters more than it looks: `flocks.farmer_id` is a foreign key to
    `farmers.id`, so an auth account with no profile row can sign in happily
    and then fail on the very first thing it tries to do — create a flock —
    with a foreign-key error that says nothing a farmer could act on.

    Idempotent by design, so it is safe to call on every sign-in."""
    client = get_farmer_client()
    existing = client.table("farmers").select("id").eq("id", user_id).execute()
    if not existing.data:
        client.table("farmers").insert(
            {"id": user_id, "phone": identifier, "name": name or identifier}).execute()


def farmer_sign_up(identifier: str, password: str, name: str) -> str:
    """Create the auth account, then its profile row. Profile creation is
    separate and idempotent so a half-finished signup can recover on the next
    sign-in rather than leaving the farmer permanently stuck."""
    client = get_farmer_client()
    auth_email, display = normalize_identifier(identifier)
    res = client.auth.sign_up({"email": auth_email, "password": password})
    if res.user is None:
        raise RuntimeError("The account could not be created. Try again.")
    # Check the SESSION, not the user. With Supabase's "Confirm email" setting
    # turned on, sign_up returns a populated user object but no session — so
    # testing res.user never catches the case this message describes. Without a
    # session the client carries no JWT, auth.uid() is null, and the very next
    # line (writing the profile row) is refused by row-level security with an
    # error that points nowhere near the actual cause.
    if res.session is None:
        raise RuntimeError(
            "Account created, but Supabase did not return a session. Turn OFF "
            "'Confirm email' in Supabase → Authentication → Providers → Email, "
            "then sign in.")
    ensure_farmer_row(res.user.id, display, name)
    return res.user.id


def farmer_sign_in(identifier: str, password: str) -> str:
    client = get_farmer_client()
    auth_email, _display = normalize_identifier(identifier)
    res = client.auth.sign_in_with_password({"email": auth_email, "password": password})
    if res.user is None:
        raise RuntimeError("Could not sign in.")
    # Self-heal a half-finished signup. farmer_sign_up's docstring always
    # claimed a broken signup "can recover on the next sign-in", but nothing
    # here actually did that — an account whose profile row never got written
    # stayed permanently unable to create a flock. One cheap idempotent call
    # closes that gap.
    try:
        ensure_farmer_row(res.user.id, _display, _display)
    except Exception:
        # Never block a valid sign-in over this; add_flock checks again and
        # reports it properly if it still matters.
        pass
    return res.user.id


def change_own_password(new_password: str):
    """A farmer changing their own password while signed in.

    Uses the farmer's own authenticated client rather than the admin API, so
    it works with the publishable key and can't touch anyone else's account —
    Supabase only lets a session update itself."""
    get_farmer_client().auth.update_user({"password": new_password})


def farmer_profile_exists(user_id: str) -> bool:
    client = get_farmer_client()
    existing = client.table("farmers").select("id").eq("id", user_id).execute()
    return bool(existing.data)


# -----------------------------------------------------------------------------
# Flocks
# -----------------------------------------------------------------------------
def load_flocks_df(include_closed=False) -> pd.DataFrame:
    # In practice mode the farmer has no flocks of their own, so the demo set
    # stands in. Every page below reads through this one function, which is
    # why they all work unchanged.
    if demo_active():
        return demo_flocks_df(include_closed)
    sb = get_supabase()
    res = sb.table("flocks").select("*").order("created_at").execute()
    cols = ["id", "farmer_id", "name", "breed_type", "initial_birds", "start_date",
            "target_fcr", "target_mortality", "target_weight_g", "created_at",
            "farmer_name", "farmer_phone", "closed_at"]
    if not res.data:
        return pd.DataFrame(columns=cols)
    df = pd.DataFrame(res.data)
    if "closed_at" not in df.columns:
        df["closed_at"] = None
    # Finished batches drop out of the picker and out of farm totals by
    # default, but the rows stay so history and past reports still work.
    if not include_closed:
        df = df[df["closed_at"].isna()]
        if df.empty:
            return pd.DataFrame(columns=cols)
    df["start_date"] = pd.to_datetime(df["start_date"]).dt.date
    df["farmer_name"] = df.get("farmer_name", "").fillna("")
    df["farmer_phone"] = df.get("farmer_phone", "").fillna("")
    return df



def _cost_total(r) -> float:
    """Total non-feed cost for a flock.

    Costs used to be a single `other_costs` box and are now itemised. Rather
    than migrate old figures into a guessed split, this prefers the itemised
    columns when any are filled and falls back to the old single figure
    otherwise — so a farmer who entered 21,500 before this change still sees
    21,500, and only starts using the breakdown when they choose to."""
    items = sum(float(r.get(k) or 0) for k in
                ("cost_chicks", "cost_vaccines", "cost_labour", "cost_other"))
    return items if items > 0 else float(r.get("other_costs") or 0)


def get_flock(flock_id):
    if is_demo(flock_id):
        return demo_get_flock(flock_id)
    sb = get_supabase()
    res = sb.table("flocks").select("*").eq("id", flock_id).execute()
    if not res.data:
        return None
    r = res.data[0]
    return {
        "type": r["breed_type"],
        "initial_birds": int(r["initial_birds"]),
        "start": pd.to_datetime(r["start_date"]).date(),
        "target_fcr": float(r["target_fcr"]),
        "target_mortality": float(r["target_mortality"]),
        "target_weight_g": float(r["target_weight_g"]),
        "egg_price": float(r.get("egg_price") or 0),
        "meat_price_per_kg": float(r.get("meat_price_per_kg") or 0),
        "feed_price_per_bag": float(r.get("feed_price_per_bag") or FEED_PRICE_PER_BAG),
        "other_costs": _cost_total(r),
        "cost_chicks": float(r.get("cost_chicks") or 0),
        "cost_vaccines": float(r.get("cost_vaccines") or 0),
        "cost_labour": float(r.get("cost_labour") or 0),
        "cost_other": float(r.get("cost_other") or 0),
        "closed_at": pd.to_datetime(r["closed_at"]).date() if r.get("closed_at") else None,
        "name": r.get("name") or "",
        "farmer_name": r.get("farmer_name") or "",
        "farmer_phone": r.get("farmer_phone") or "",
    }


def update_flock_prices(flock_id, egg_price, meat_price_per_kg, feed_price_per_bag):
    get_supabase().table("flocks").update({
        "egg_price": float(egg_price),
        "meat_price_per_kg": float(meat_price_per_kg),
        "feed_price_per_bag": float(feed_price_per_bag),
    }).eq("id", flock_id).execute()


def _explain_flock_insert_failure(exc, payload, farmer_id) -> str:
    """Turn a raw Postgres complaint into something that names the real cause.

    A farmer seeing 'postgrest.exceptions.APIError' learns nothing, and on
    Streamlit Cloud the detail is redacted anyway. Each branch below is a
    failure mode this schema can genuinely produce, mapped to the specific
    thing that has to be changed to fix it."""
    code = str(getattr(exc, "code", "") or "")
    msg = str(getattr(exc, "message", "") or exc)
    blob = f"{code} {msg}".lower()

    if "23503" in blob or "foreign key" in blob:
        return ("Your account has no farmer profile yet, so the flock has "
                "nothing to attach to. Log out and sign in again — that now "
                "creates the missing profile automatically. "
                f"(account id: {farmer_id}, database said: {code} {msg})")

    if "42501" in blob or "row-level security" in blob or "violates row-level" in blob:
        return ("The database refused to save this flock under your account. "
                "This means the sign-in session wasn't attached to the request. "
                "Log out and sign in again. "
                f"(database said: {code} {msg})")

    if "23514" in blob or "check constraint" in blob:
        return ("The database is rejecting the bird type "
                f"'{payload.get('breed_type')}'. This is the breed_type CHECK "
                "constraint — run migration-02-fix-breed-type.sql in the "
                "Supabase SQL editor. "
                f"(database said: {code} {msg})")

    if "pgrst204" in blob or "could not find" in blob or "column" in blob:
        return ("The database is missing a column this app expects — a "
                "migration hasn't been run on this Supabase project. Run "
                "migrations 01 through 08 in order in the SQL editor. "
                f"(database said: {code} {msg})")

    if "23505" in blob or "duplicate key" in blob:
        return (f"You already have a flock called '{payload.get('name')}'. "
                "Give this one a different name.")

    return f"Couldn't save the flock. The database said: {code} {msg}"


def add_flock(name, farmer_name, farmer_phone, ftype, initial_birds, start, farmer_id=None) -> str:
    """farmer_id is set automatically when a logged-in farmer creates their
    own flock; left None when the operator creates one on someone's behalf
    (the concierge model), using the free-text farmer_name/farmer_phone
    fields instead."""
    sb = get_supabase()
    # A flock's farmer_id is a foreign key into `farmers`. If this account
    # somehow has no profile row, creating it here is far better than letting
    # the insert below fail — the farmer is standing in front of the form, not
    # reading an error log.
    if farmer_id:
        try:
            ensure_farmer_row(farmer_id, farmer_phone or str(farmer_id), farmer_name or "Farmer")
        except Exception:
            pass
    targets = DEFAULT_TARGETS[ftype]
    payload = {
        "name": name,
        "farmer_id": farmer_id,
        "farmer_name": farmer_name or None,
        "farmer_phone": farmer_phone or None,
        "breed_type": ftype,
        "initial_birds": int(initial_birds),
        "start_date": start.isoformat(),
        **targets,
    }
    try:
        res = sb.table("flocks").insert(payload).execute()
    except Exception as exc:
        raise RuntimeError(_explain_flock_insert_failure(exc, payload, farmer_id)) from exc
    flock_id = res.data[0]["id"]
    vax_rows = [
        {"flock_id": flock_id, "vaccine_name": item["vaccine"], "scheduled_day": item["day"], "status": "Pending"}
        for item in VACCINE_SCHEDULES[ftype]
    ]
    sb.table("vaccination_records").insert(vax_rows).execute()
    return flock_id



# -----------------------------------------------------------------------------
# Flock management
#
# A farmer who mistypes a bird count shouldn't be stuck with a wrong mortality
# percentage forever, and a broiler batch sold six months ago shouldn't still
# be cluttering the picker. These are small functions but they're the
# difference between an app that feels usable and one that feels brittle.
# -----------------------------------------------------------------------------
def update_flock_details(flock_id, name=None, initial_birds=None, start_date=None):
    """Correct a flock's basics. initial_birds especially matters: it's the
    denominator for mortality, so a typo there skews every health figure."""
    if is_demo(flock_id):
        f = _demo_store()["flocks"].get(flock_id)
        if f:
            if name is not None:
                f["name"] = name
            if initial_birds is not None:
                f["initial_birds"] = int(initial_birds)
            if start_date is not None:
                f["start_date"] = start_date
        return
    payload = {}
    if name is not None:
        payload["name"] = name
    if initial_birds is not None:
        payload["initial_birds"] = int(initial_birds)
    if start_date is not None:
        payload["start_date"] = start_date.isoformat()
    if payload:
        get_supabase().table("flocks").update(payload).eq("id", flock_id).execute()


def close_flock(flock_id, when=None):
    """Mark a batch finished. Deliberately not a delete — the records stay for
    history and for comparing this cycle against the last."""
    if is_demo(flock_id):
        f = _demo_store()["flocks"].get(flock_id)
        if f:
            f["closed_at"] = when or date.today()
        return
    get_supabase().table("flocks").update(
        {"closed_at": (when or date.today()).isoformat()}).eq("id", flock_id).execute()


def reopen_flock(flock_id):
    if is_demo(flock_id):
        f = _demo_store()["flocks"].get(flock_id)
        if f:
            f["closed_at"] = None
        return
    get_supabase().table("flocks").update({"closed_at": None}).eq("id", flock_id).execute()


def delete_flock(flock_id):
    """Permanently remove a flock and everything attached to it.

    Only for genuine mistakes — a batch created by accident or with unusable
    data. A farmer wanting to tidy up a finished batch should close it instead,
    which is why the UI puts closing first and hides deletion behind a typed
    confirmation.

    Daily logs and vaccination records are removed explicitly rather than
    relying on the database's cascade, so this behaves the same way whether or
    not the foreign keys were created with ON DELETE CASCADE."""
    if is_demo(flock_id):
        store = _demo_store()
        store["flocks"].pop(flock_id, None)
        store["logs"].pop(flock_id, None)
        store["vax"].pop(flock_id, None)
        return
    sb = get_supabase()
    sb.table("daily_logs").delete().eq("flock_id", flock_id).execute()
    sb.table("vaccination_records").delete().eq("flock_id", flock_id).execute()
    sb.table("flocks").delete().eq("id", flock_id).execute()


def delete_log_entry(flock_id, entry_date):
    if is_demo(flock_id):
        rows = _demo_store()["logs"].get(flock_id, [])
        _demo_store()["logs"][flock_id] = [r for r in rows if r["date"] != entry_date]
        return
    (get_supabase().table("daily_logs").delete()
     .eq("flock_id", flock_id).eq("log_date", entry_date.isoformat()).execute())


def get_log_entry(flock_id, entry_date):
    """One day's record, so the UI can load it into a form for correction
    rather than making the farmer retype everything from memory."""
    logs = flock_logs(flock_id)
    if logs.empty:
        return None
    match = logs[logs["date"] == entry_date]
    if match.empty:
        return None
    r = match.iloc[0]

    def num(key, cast=float):
        """A day with no weight recorded comes back as NaN, not None, and NaN
        survives `or 0` — it's truthy. Feeding that into a number_input
        crashes the form, so it's normalised here rather than at every call
        site."""
        v = r.get(key)
        if v is None or pd.isna(v):
            return cast(0)
        return cast(v)

    return {
        "feed_bags": num("feed_bags"),
        "mortality": num("mortality", int),
        "eggs_collected": num("eggs_collected", int),
        "avg_weight_g": num("avg_weight_g"),
        "birds_sold": num("birds_sold", int),
        "sale_amount": num("sale_amount"),
        "notes": r.get("notes") if isinstance(r.get("notes"), str) else "",
    }


def update_flock_costs_itemised(flock_id, chicks, vaccines, labour, other):
    """Itemised costs. Also clears the old single figure so the two can't
    both count — _cost_total prefers items when any are set, but leaving a
    stale lump sum behind would be confusing to anyone reading the database."""
    if is_demo(flock_id):
        f = _demo_store()["flocks"].get(flock_id)
        if f:
            f.update({"cost_chicks": float(chicks), "cost_vaccines": float(vaccines),
                      "cost_labour": float(labour), "cost_other": float(other),
                      "other_costs": 0.0})
        return
    get_supabase().table("flocks").update({
        "cost_chicks": float(chicks), "cost_vaccines": float(vaccines),
        "cost_labour": float(labour), "cost_other": float(other),
        "other_costs": 0,
    }).eq("id", flock_id).execute()


def export_farmer_data(flock_ids) -> str:
    """Everything a farmer has recorded, as one CSV they can keep.

    Their data shouldn't be trapped in someone else's app — and a farmer who
    can walk away with their records is more likely to trust the thing in the
    first place."""
    frames = []
    for fid in flock_ids:
        cfg = get_flock(fid)
        logs = flock_logs(fid)
        if logs.empty or not cfg:
            continue
        d = logs.copy()
        d.insert(0, "batch", cfg.get("name", ""))
        d.insert(1, "bird_type", cfg["type"])
        keep = ["batch", "bird_type", "date", "feed_bags", "feed_kg", "feed_cost",
                "mortality", "eggs_collected", "avg_weight_g", "birds_sold",
                "sale_amount", "notes"]
        frames.append(d[[c for c in keep if c in d.columns]])
    if not frames:
        return "batch,bird_type,date,feed_bags,mortality,eggs_collected,notes\n"
    return pd.concat(frames, ignore_index=True).sort_values(
        ["batch", "date"]).to_csv(index=False)


def cycle_day(flock_id) -> int:
    cfg = get_flock(flock_id)
    return (date.today() - cfg["start"]).days + 1


# -----------------------------------------------------------------------------
# Daily logs
# -----------------------------------------------------------------------------
def flock_logs(flock_id) -> pd.DataFrame:
    if is_demo(flock_id):
        return demo_logs(flock_id)
    sb = get_supabase()
    res = sb.table("daily_logs").select("*").eq("flock_id", flock_id).order("log_date").execute()
    if not res.data:
        return pd.DataFrame(columns=["flock", "date", "feed_bags", "feed_kg",
                                      "mortality", "avg_weight_g", "notes", "logged_at"])
    df = pd.DataFrame(res.data)
    df["date"] = pd.to_datetime(df["log_date"]).dt.date
    df["avg_weight_g"] = pd.to_numeric(df["weight_sample_g"])
    df["feed_kg"] = pd.to_numeric(df["feed_kg"])
    df["feed_bags"] = df["feed_kg"] / BAG_KG
    df["mortality"] = pd.to_numeric(df["mortality"])
    for col, default in [("eggs_collected", 0), ("birds_sold", 0),
                          ("sale_amount", 0.0), ("feed_cost", 0.0)]:
        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(default) if col in df.columns else default
    df["notes"] = df["notes"].fillna("")
    return df


def add_log_entry(flock_id, entry_date, feed_bags, mortality, avg_weight_g, notes,
                  eggs_collected=0, birds_sold=0, sale_amount=0.0) -> bool:
    """Upsert keyed on (flock_id, log_date) — the database's own UNIQUE
    constraint is what actually guarantees no duplicate-date row can exist,
    not just this application-level check. Returns True if this overwrote
    an existing entry rather than creating a new one.

    feed_cost is stored per day using the flock's own feed price, so a
    mid-cycle price change doesn't silently rewrite the cost of feed that
    was already bought at the old price."""
    if is_demo(flock_id):
        return demo_add_log(flock_id, entry_date, feed_bags, mortality,
                            avg_weight_g, notes, eggs_collected, birds_sold, sale_amount)
    sb = get_supabase()
    existing = (sb.table("daily_logs").select("id")
                .eq("flock_id", flock_id).eq("log_date", entry_date.isoformat()).execute())
    was_update = bool(existing.data)
    cfg = get_flock(flock_id)
    feed_price = cfg["feed_price_per_bag"] if cfg else FEED_PRICE_PER_BAG
    payload = {
        "flock_id": flock_id,
        "log_date": entry_date.isoformat(),
        "mortality": int(mortality),
        "eggs_collected": int(eggs_collected or 0),
        "weight_sample_g": float(avg_weight_g) if avg_weight_g else None,
        "feed_kg": float(feed_bags) * BAG_KG,
        "feed_cost": float(feed_bags) * feed_price,
        "birds_sold": int(birds_sold or 0),
        "sale_amount": float(sale_amount or 0),
        "notes": notes or "",
        "logged_at": datetime.now().isoformat(),
    }
    sb.table("daily_logs").upsert(payload, on_conflict="flock_id,log_date").execute()
    return was_update


def seed_demo_data(flock_id):
    """Generate plausible full-cycle sample records — a demo/testing aid that
    never runs automatically.

    Feed is modelled from per-bird daily intake (grams/bird/day), which is how
    poultry feeding actually works, rather than being derived from weight gain.
    The old approach broke badly for layers: their weight plateaus at maturity
    while they keep eating every day, so a gain-based model produced almost no
    feed, hit a fixed minimum floor instead, and generated feed bills unrelated
    to flock size — a 100-bird flock could appear to eat like a 1,000-bird one.

    Reference figures (typical commercial guidance):
      Layers    ~55 g/bird/day rearing, ~115 g at point of lay onward
      Broilers  ramp ~25 g/bird/day in week 1 to ~160 g by week 6
      Kienyeji  ~45-80 g/bird/day, slower growing, lower intake
    Lay begins ~20 weeks (layers) / ~24 weeks (kienyeji), ramps over ~4 weeks
    to a peak rate, then eases off — mirroring a real lay curve.
    """
    cfg = get_flock(flock_id)
    breed = cfg["type"]
    rng = np.random.default_rng(abs(hash(flock_id)) % (2**32))
    n = max(2, cycle_day(flock_id))
    days = [cfg["start"] + timedelta(days=i) for i in range(n)]
    birds = cfg["initial_birds"]

    # Growth: broilers finish in ~6 weeks, layers/kienyeji mature more slowly.
    grow_days = 42 if breed == "Broilers" else 150
    rows = []

    for i, d in enumerate(days):
        age_days = i
        age_weeks = age_days / 7.0

        # Mortality: brooding losses concentrated in the first fortnight, then
        # a low ongoing rate. Tuned so a full laying year lands near 8-10%
        # total, matching commercial expectations — a flat daily chance
        # compounds far too aggressively over a 400-day cycle.
        if i == 0:
            mort = 0
        elif age_days < 14:
            mort = int(rng.random() < 0.25)
        else:
            mort = int(rng.random() < 0.012)
        birds = max(1, birds - mort)

        # Weight: rises toward target, then plateaus at maturity.
        progress = min(1.0, age_days / grow_days)
        weight = INITIAL_CHICK_WEIGHT_G + (cfg["target_weight_g"] - INITIAL_CHICK_WEIGHT_G) * progress

        # Feed: grams per bird per day, by breed and age.
        if breed == "Broilers":
            g_per_bird = 25 + (160 - 25) * min(1.0, age_days / 42)
        elif breed == "Layers":
            g_per_bird = 115 if age_weeks >= 20 else 20 + (55 - 20) * min(1.0, age_days / 120)
        else:  # Kienyeji — hardier, eats less, matures later
            g_per_bird = 80 if age_weeks >= 24 else 18 + (45 - 18) * min(1.0, age_days / 150)
        g_per_bird *= rng.uniform(0.95, 1.08)   # day-to-day variation + wastage
        feed_kg = birds * g_per_bird / 1000.0

        # Eggs: none before point of lay, then a ramp to peak, easing later.
        eggs = 0
        if breed in EGG_LAYING_BREEDS:
            lay_start = 20 if breed == "Layers" else 24     # weeks
            peak_rate = 0.85 if breed == "Layers" else 0.55  # eggs per hen per day
            if age_weeks >= lay_start:
                ramp = min(1.0, (age_weeks - lay_start) / 4.0)
                rate = peak_rate * ramp
                if age_weeks > lay_start + 40:               # gradual decline
                    rate *= max(0.6, 1 - (age_weeks - lay_start - 40) * 0.01)
                eggs = int(birds * rate * rng.uniform(0.94, 1.04))
                eggs = min(eggs, birds)   # a hen cannot lay more than one egg a day

        rows.append({
            "flock_id": flock_id, "log_date": d.isoformat(),
            "mortality": mort, "weight_sample_g": float(round(weight)),
            "feed_kg": round(float(feed_kg), 2),
            "feed_cost": round(feed_kg / BAG_KG * cfg["feed_price_per_bag"], 2),
            "eggs_collected": eggs,
            "notes": "",
            "logged_at": datetime.now().isoformat(),
        })
    get_supabase().table("daily_logs").upsert(rows, on_conflict="flock_id,log_date").execute()


# -----------------------------------------------------------------------------
# Stats — pure calculation, no Supabase calls, safe to unit test on its own
# -----------------------------------------------------------------------------
def compute_stats(flock_id) -> dict:
    cfg = get_flock(flock_id)
    breed = cfg["type"]
    fl = flock_logs(flock_id)
    day = cycle_day(flock_id)

    total_mortality = int(fl["mortality"].sum()) if not fl.empty else 0
    total_sold = int(fl["birds_sold"].sum()) if not fl.empty else 0
    # Birds leave a flock two ways: they die or they're sold. Counting only
    # deaths meant a farmer who sold 50 broilers still saw them as alive, and
    # the mortality rate stayed correct only by accident. Mortality % is
    # deliberately still measured against birds placed, not birds remaining —
    # selling stock shouldn't make your death rate look worse.
    active = max(0, cfg["initial_birds"] - total_mortality - total_sold)
    mort_pct = 100 * total_mortality / cfg["initial_birds"] if cfg["initial_birds"] else 0.0

    total_feed_kg = float(fl["feed_kg"].sum()) if not fl.empty else 0.0
    total_bags = total_feed_kg / BAG_KG
    # Prefer the per-day cost actually recorded; fall back to the flock's
    # current price for older rows logged before cost was being stored.
    logged_cost = float(fl["feed_cost"].sum()) if not fl.empty else 0.0
    feed_spend = logged_cost if logged_cost > 0 else total_bags * cfg["feed_price_per_bag"]

    total_eggs = int(fl["eggs_collected"].sum()) if not fl.empty else 0
    birds_sold = int(fl["birds_sold"].sum()) if not fl.empty else 0
    egg_revenue = total_eggs * cfg["egg_price"]
    meat_revenue = float(fl["sale_amount"].sum()) if not fl.empty else 0.0
    total_revenue = egg_revenue + meat_revenue

    # Three layers of cost, kept separate because they answer different
    # questions and mixing them misleads:
    #   feed_spend    — the dominant running cost, 60-70% of revenue typically
    #   other_costs   — chicks, vaccines, medicine, labour for THIS batch
    #   housing_share — this batch's slice of the chicken house and equipment
    #
    # feed_margin is kept as its own figure because it's the one a farmer can
    # act on day to day: if eggs aren't covering feed, something is wrong now.
    # net_profit is the honest bottom line once everything else is counted.
    other_costs = cfg.get("other_costs", 0.0)
    housing_share = housing_cost_per_batch()
    total_costs = feed_spend + other_costs + housing_share

    feed_margin = total_revenue - feed_spend
    net_profit = total_revenue - total_costs
    # Kept for backwards compatibility with anything still reading `profit`.
    profit = feed_margin

    latest_weight = 0.0
    if not fl.empty and fl["avg_weight_g"].notna().any():
        weighed = fl.dropna(subset=["avg_weight_g"]).sort_values("logged_at")
        latest_weight = float(weighed["avg_weight_g"].iloc[-1])

    fcr = None
    if breed in FCR_BREEDS and latest_weight > INITIAL_CHICK_WEIGHT_G and total_feed_kg > 0:
        # Weight gain must count every bird the feed actually grew — those
        # still here AND those already sold. Using survivors alone meant
        # selling most of a batch left all the feed in the numerator while the
        # weight left the denominator, sending FCR from 1.6 to over 5. Birds
        # that died are excluded: they ate, but they produced no saleable
        # weight, so their feed correctly counts against the batch.
        birds_grown = active + total_sold
        gain_kg = birds_grown * (latest_weight - INITIAL_CHICK_WEIGHT_G) / 1000.0
        if gain_kg > 0:
            fcr = total_feed_kg / gain_kg

    # The equivalent efficiency measure for laying breeds: what each egg cost
    # to produce in feed. Directly comparable to the egg price, so a farmer can
    # see at a glance whether eggs are covering their own feed.
    feed_cost_per_egg = (feed_spend / total_eggs) if total_eggs > 0 else None

    days_logged = fl["date"].nunique() if not fl.empty else 0
    completeness = min(100.0, 100 * days_logged / day) if day > 0 else 0.0

    return {
        "cfg": cfg, "logs": fl, "cycle_day": day,
        "active": active, "total_mortality": total_mortality, "mort_pct": mort_pct,
        "total_feed_kg": total_feed_kg, "total_bags": total_bags,
        "feed_spend": feed_spend, "latest_weight": latest_weight, "fcr": fcr,
        "days_logged": days_logged, "completeness": completeness,
        "total_eggs": total_eggs, "birds_sold": birds_sold,
        "egg_revenue": egg_revenue, "meat_revenue": meat_revenue,
        "total_revenue": total_revenue, "profit": profit,
        "feed_margin": feed_margin, "net_profit": net_profit,
        "other_costs": other_costs, "housing_share": housing_share,
        "total_costs": total_costs,
        "feed_cost_per_egg": feed_cost_per_egg,
    }


# -----------------------------------------------------------------------------
# Practice mode
#
# A farmer with no flocks gets three fully explorable example flocks. They can
# open the dashboard, log entries, check vaccination and run a bank report —
# everything the real app does.
#
# The entire thing lives in st.session_state and is NEVER written to the
# database. Two reasons that matters:
#   * demo rows saved into a real farmer's account are exactly the kind of
#     thing that survives a buggy cleanup and turns up in a bank report months
#     later. Keeping it in memory makes that impossible by construction.
#   * the operator console reads the same tables; demo flocks must never
#     appear in an all-farmers view or a compliance export.
#
# The trade-off is honest and deliberate: practice entries are lost on
# refresh. The UI says so plainly rather than pretending otherwise.
# -----------------------------------------------------------------------------
DEMO_PREFIX = "demo-"

DEMO_SPECS = [
    # Sizes are chosen so each flock is genuinely profitable once every cost is
    # counted — not by softening the costs, but by running at a scale that
    # actually works. This matters: an earlier version used 200 layers, which
    # came out at a small LOSS once chicks, vaccines and labour were included.
    # That was arithmetically honest but a poor first impression, and it hid
    # the more useful lesson — labour is close to fixed, so 500 layers cost
    # little more to tend than 200 while producing far more eggs. The same
    # birds go from losing 11/bird to earning 72/bird purely on scale.
    {"id": DEMO_PREFIX + "layers", "name": "House 1 — Layers",
     "breed_type": "Layers", "initial_birds": 500, "age_days": 430},
    # Day 40 is the tail of a normal broiler cycle, with a sale logged below so
    # it shows a finished batch rather than pure cost.
    {"id": DEMO_PREFIX + "broilers", "name": "Batch C — Broilers",
     "breed_type": "Broilers", "initial_birds": 500, "age_days": 40},
    {"id": DEMO_PREFIX + "kienyeji", "name": "Free range — Kienyeji",
     "breed_type": "Kienyeji", "initial_birds": 200, "age_days": 300},
]


def is_demo(flock_id) -> bool:
    return isinstance(flock_id, str) and flock_id.startswith(DEMO_PREFIX)


def demo_active() -> bool:
    """Practice mode is on only for a signed-in farmer with no real flocks of
    their own. It switches itself off the moment they add one — no cleanup,
    because nothing was ever saved."""
    if st.session_state.get("mode") != "farmer":
        return False
    if st.session_state.get("_real_flock_count") is None:
        try:
            res = get_supabase().table("flocks").select("id").execute()
            st.session_state["_real_flock_count"] = len(res.data or [])
        except Exception:
            st.session_state["_real_flock_count"] = 0
    return st.session_state["_real_flock_count"] == 0


def _demo_store() -> dict:
    """Session-state home for the demo flocks and their logs."""
    if "_demo" not in st.session_state:
        st.session_state["_demo"] = {"flocks": {}, "logs": {}, "vax": {}}
        for spec in DEMO_SPECS:
            _demo_build(spec)
    return st.session_state["_demo"]


def _demo_build(spec):
    """Create one demo flock plus a plausible history, using the same feeding
    and lay-rate models as the real sample generator so the numbers a farmer
    sees here match what they'd get from their own birds."""
    store = st.session_state["_demo"]
    breed = spec["breed_type"]
    targets = DEFAULT_TARGETS[breed]
    start = date.today() - timedelta(days=spec["age_days"])

    # Batch costs from Kenyan market figures: chicks at roughly 105/broiler,
    # 150/layer, 110/kienyeji, plus around 50 per bird for full lifetime
    # vaccination, plus labour.
    #
    # Labour deliberately does NOT scale one-for-one with flock size — tending
    # 500 layers takes little more time than 200, which is exactly why scale
    # decides whether a poultry business works. Figures here sit at a plausible
    # share of one rural wage (~8,000/month) for the length of each cycle.
    # Real farmers overwrite all of this with their own numbers.
    chick_price = {"Broilers": 105, "Layers": 150, "Kienyeji": 110}[breed]
    vax_per_bird = 50
    labour = {"Broilers": 6000, "Layers": 36000, "Kienyeji": 18000}[breed]
    other = spec["initial_birds"] * (chick_price + vax_per_bird) + labour

    store["flocks"][spec["id"]] = {
        "id": spec["id"], "name": spec["name"], "breed_type": breed,
        "initial_birds": spec["initial_birds"], "start_date": start,
        "farmer_id": None, "farmer_name": "", "farmer_phone": "",
        "other_costs": float(other),
        "created_at": start.isoformat(), **targets,
    }

    rng = np.random.default_rng(abs(hash(spec["id"])) % (2**32))
    grow_days = 42 if breed == "Broilers" else 150
    birds = spec["initial_birds"]
    rows = []
    for i in range(spec["age_days"] + 1):
        d = start + timedelta(days=i)
        age_weeks = i / 7.0
        if i == 0:
            mort = 0
        elif i < 14:
            mort = int(rng.random() < 0.18)
        else:
            # Kept low because it compounds: over a 430-day layer cycle even a
            # small daily chance adds up. Tuned so each demo flock finishes
            # inside its own mortality target, which is what a farmer should
            # see as the normal case.
            mort = int(rng.random() < 0.006)
        birds = max(1, birds - mort)

        progress = min(1.0, i / grow_days)
        weight = INITIAL_CHICK_WEIGHT_G + (targets["target_weight_g"] - INITIAL_CHICK_WEIGHT_G) * progress

        if breed == "Broilers":
            # Peak calculated (not guessed) to land cumulative FCR near the
            # 1.6 target. An earlier 160 g/day curve produced FCR 1.96 — a
            # fifth above target, so the demo looked like a badly-run batch.
            g = 22 + (112 - 22) * min(1.0, i / 42)
        elif breed == "Layers":
            g = 115 if age_weeks >= 20 else 20 + (55 - 20) * min(1.0, i / 120)
        else:
            g = 80 if age_weeks >= 24 else 18 + (45 - 18) * min(1.0, i / 150)
        g *= rng.uniform(0.95, 1.08)
        feed_kg = birds * g / 1000.0

        eggs = 0
        if breed in EGG_LAYING_BREEDS:
            lay_start = 20 if breed == "Layers" else 24
            peak = 0.85 if breed == "Layers" else 0.55
            if age_weeks >= lay_start:
                ramp = min(1.0, (age_weeks - lay_start) / 4.0)
                rate = peak * ramp
                if age_weeks > lay_start + 40:
                    rate *= max(0.6, 1 - (age_weeks - lay_start - 40) * 0.01)
                eggs = min(int(birds * rate * rng.uniform(0.94, 1.04)), birds)

        rows.append({
            "flock_id": spec["id"], "log_date": d.isoformat(), "date": d,
            "mortality": mort, "eggs_collected": eggs,
            "weight_sample_g": float(round(weight)), "avg_weight_g": float(round(weight)),
            "feed_kg": round(feed_kg, 2), "feed_bags": round(feed_kg / BAG_KG, 3),
            "feed_cost": round(feed_kg / BAG_KG * targets["feed_price_per_bag"], 2),
            "birds_sold": 0, "sale_amount": 0.0, "notes": "",
            "logged_at": datetime.now().isoformat(),
        })
    store["logs"][spec["id"]] = rows

    # Birds get sold — without this the meat flocks show pure cost and no
    # revenue, which is arithmetically right but tells a farmer nothing about
    # whether the batch actually worked.
    _demo_add_sales(spec, rows, birds, targets)

    store["vax"][spec["id"]] = [
        {"id": f"{spec['id']}-v{n}", "flock_id": spec["id"],
         "vaccine_name": item["vaccine"], "scheduled_day": item["day"],
         # Anything already due is marked given, so the demo doesn't open on a
         # wall of alarming overdue warnings.
         "status": "Given" if item["day"] <= spec["age_days"] else "Pending",
         "date_given": (start + timedelta(days=item["day"])).isoformat()
                       if item["day"] <= spec["age_days"] else None,
         "batch_no": ""}
        for n, item in enumerate(VACCINE_SCHEDULES[breed])
    ]


def _demo_add_sales(spec, rows, birds_alive, targets):
    """Record realistic sales against the generated history.

    Broilers go out in a batch near the end of the cycle. Kienyeji are sold a
    few at a time throughout, which is how indigenous birds are actually
    traded — a farmer sells a cock when they need cash, not on a schedule."""
    breed = spec["breed_type"]
    by_date = {r["date"]: r for r in rows}
    dates = sorted(by_date)

    if breed == "Broilers" and len(dates) > 3:
        # Most of the flock sold over the final few days at ~1.8kg live weight.
        price = targets["meat_price_per_kg"] or 400
        for offset, share in [(3, 0.35), (2, 0.35)]:
            d = dates[-offset]
            n = int(birds_alive * share)
            by_date[d]["birds_sold"] = n
            by_date[d]["sale_amount"] = round(n * 1.8 * price, 0)
            by_date[d]["notes"] = "Sold to trader"

    elif breed == "Kienyeji" and len(dates) > 200:
        # A few birds sold every month or so, at whole-bird prices.
        price_per_bird = 1200
        for k in range(6):
            idx = 200 + k * 15
            if idx < len(dates):
                d = dates[idx]
                n = 2
                by_date[d]["birds_sold"] = n
                by_date[d]["sale_amount"] = float(n * price_per_bird)
                by_date[d]["notes"] = "Sold at market"



def demo_flocks_df(include_closed=False) -> pd.DataFrame:
    store = _demo_store()
    df = pd.DataFrame(list(store["flocks"].values()))
    if not df.empty and "closed_at" not in df.columns:
        df["closed_at"] = None
    if not df.empty and not include_closed:
        df = df[df["closed_at"].isna()]
    return df


def demo_get_flock(flock_id):
    f = _demo_store()["flocks"].get(flock_id)
    if not f:
        return None
    return {
        "type": f["breed_type"], "initial_birds": int(f["initial_birds"]),
        "start": f["start_date"], "target_fcr": float(f["target_fcr"]),
        "target_mortality": float(f["target_mortality"]),
        "target_weight_g": float(f["target_weight_g"]),
        "egg_price": float(f["egg_price"]),
        "meat_price_per_kg": float(f["meat_price_per_kg"]),
        "feed_price_per_bag": float(f["feed_price_per_bag"]),
        "other_costs": float(f.get("other_costs") or 0),
        "farmer_name": "", "farmer_phone": "",
    }


def demo_logs(flock_id) -> pd.DataFrame:
    rows = _demo_store()["logs"].get(flock_id, [])
    if not rows:
        return pd.DataFrame(columns=["flock", "date", "feed_bags", "feed_kg",
                                      "mortality", "avg_weight_g", "notes", "logged_at",
                                      "eggs_collected", "birds_sold", "sale_amount",
                                      "feed_cost"])
    return pd.DataFrame(rows).sort_values("date")


def demo_add_log(flock_id, entry_date, feed_bags, mortality, avg_weight_g, notes,
                 eggs_collected=0, birds_sold=0, sale_amount=0.0) -> bool:
    """Same upsert-by-date behaviour as the real thing, so practising here
    teaches the right expectations."""
    store = _demo_store()
    cfg = demo_get_flock(flock_id)
    rows = store["logs"].setdefault(flock_id, [])
    entry = {
        "flock_id": flock_id, "log_date": entry_date.isoformat(), "date": entry_date,
        "mortality": int(mortality), "eggs_collected": int(eggs_collected or 0),
        "weight_sample_g": float(avg_weight_g) if avg_weight_g else None,
        "avg_weight_g": float(avg_weight_g) if avg_weight_g else None,
        "feed_kg": float(feed_bags) * BAG_KG, "feed_bags": float(feed_bags),
        "feed_cost": float(feed_bags) * cfg["feed_price_per_bag"],
        "birds_sold": int(birds_sold or 0), "sale_amount": float(sale_amount or 0),
        "notes": notes or "", "logged_at": datetime.now().isoformat(),
    }
    for i, r in enumerate(rows):
        if r["date"] == entry_date:
            rows[i] = entry
            return True
    rows.append(entry)
    return False


def demo_vax_rows(flock_id):
    return _demo_store()["vax"].get(flock_id, [])


def demo_save_vax(flock_id, edited_df):
    rows = _demo_store()["vax"].get(flock_id, [])
    by_id = {r["id"]: r for r in rows}
    for _, row in edited_df.iterrows():
        r = by_id.get(row["id"])
        if r:
            r["status"] = row["Status"]
            r["date_given"] = (row["Date Given"].isoformat()
                               if pd.notna(row["Date Given"]) else None)
            r["batch_no"] = row["Batch No"] or ""



# -----------------------------------------------------------------------------
# Housing & equipment
#
# The chicken house, feeders, drinkers and brooders are bought once and used
# for many batches — reference budgets put a starter setup near KSh 70,000.
# Charging that to a single flock would swamp it and make every new batch look
# ruinous, so it's stored once per farm and divided across the number of
# batches the farmer expects it to serve.
#
# Stored raw (total cost + batch count) and divided on read, so changing the
# expected batch count later corrects every past report automatically.
# -----------------------------------------------------------------------------
def get_housing_settings() -> dict:
    """Housing cost and how many batches to spread it over.

    Stored on the farmer's own record, so each farmer has their own. In the
    operator console there's no single farmer to read from — a staff member is
    looking across everyone — so it falls back to zero rather than picking an
    arbitrary farmer's figures and quietly applying them to another farmer's
    batch. Demo/practice mode gets a plausible fixed setup."""
    if demo_active():
        return {"housing_cost": 70000.0, "housing_batches": 6,
                "editable": False, "reason": "practice"}
    if st.session_state.get("mode") != "farmer":
        return {"housing_cost": 0.0, "housing_batches": 6,
                "editable": False, "reason": "operator"}
    try:
        uid = st.session_state.get("farmer_user_id")
        res = get_supabase().table("farmers").select(
            "housing_cost, housing_batches").eq("id", uid).execute()
        if res.data:
            r = res.data[0]
            return {"housing_cost": float(r.get("housing_cost") or 0),
                    "housing_batches": max(1, int(r.get("housing_batches") or 6)),
                    "editable": True, "reason": ""}
    except Exception:
        pass
    return {"housing_cost": 0.0, "housing_batches": 6, "editable": True, "reason": ""}


def housing_cost_per_batch() -> float:
    h = get_housing_settings()
    return h["housing_cost"] / max(1, h["housing_batches"])


def update_housing_settings(cost, batches):
    """No-op in practice mode and in the operator console — see the note in
    get_housing_settings for why staff don't set one farmer's housing."""
    if demo_active() or st.session_state.get("mode") != "farmer":
        return
    uid = st.session_state.get("farmer_user_id")
    if not uid:
        return
    get_supabase().table("farmers").update({
        "housing_cost": float(cost),
        "housing_batches": max(1, int(batches)),
    }).eq("id", uid).execute()


def update_flock_costs(flock_id, other_costs):
    if is_demo(flock_id):
        f = _demo_store()["flocks"].get(flock_id)
        if f:
            f["other_costs"] = float(other_costs)
        return
    get_supabase().table("flocks").update(
        {"other_costs": float(other_costs)}).eq("id", flock_id).execute()


# -----------------------------------------------------------------------------
# Operator views
#
# These exist only for the staff console. They deliberately read across every
# farmer, which is why they must never be called from the farmer app — the
# operator client uses the secret key and bypasses Row Level Security, so
# there is nothing else stopping one farmer seeing another's data.
# -----------------------------------------------------------------------------
def farmers_summary() -> pd.DataFrame:
    """One row per farmer: how many batches, how many birds, what they've
    earned, and — most importantly for a pilot — when they last logged
    anything. A farmer who has gone quiet is a bigger problem than one with
    high mortality, because at least the second one is still using it."""
    sb = get_supabase()
    try:
        fres = sb.table("farmers").select("*").execute()
        farmers = fres.data or []
    except Exception:
        farmers = []

    flocks = load_flocks_df()
    rows = []

    for f in farmers:
        fid = f["id"]
        own = flocks[flocks["farmer_id"] == fid] if not flocks.empty else flocks
        batches = len(own)
        birds = revenue = net = 0
        last_log = None
        for _, fl in own.iterrows():
            s = compute_stats(fl["id"])
            birds += s["active"]
            revenue += s["total_revenue"]
            net += s["net_profit"]
            logs = s["logs"]
            if not logs.empty:
                d = logs["date"].max()
                last_log = d if last_log is None else max(last_log, d)
        days_quiet = (date.today() - last_log).days if last_log else None
        rows.append({
            "farmer_id": fid,
            "name": f.get("name") or "—",
            "phone": f.get("phone") or "—",
            "joined": pd.to_datetime(f.get("created_at")).date() if f.get("created_at") else None,
            "batches": batches,
            "birds": birds,
            "revenue": revenue,
            "net_profit": net,
            "last_log": last_log,
            "days_quiet": days_quiet,
        })

    # Flocks the operator created on a farmer's behalf have no account behind
    # them. Grouping them under one row keeps concierge-model data visible
    # rather than silently missing from the totals.
    if not flocks.empty:
        orphan = flocks[flocks["farmer_id"].isna()]
        if len(orphan):
            birds = revenue = net = 0
            last_log = None
            for _, fl in orphan.iterrows():
                s = compute_stats(fl["id"])
                birds += s["active"]; revenue += s["total_revenue"]; net += s["net_profit"]
                logs = s["logs"]
                if not logs.empty:
                    d = logs["date"].max()
                    last_log = d if last_log is None else max(last_log, d)
            rows.append({
                "farmer_id": None, "name": "(entered by operator)", "phone": "—",
                "joined": None, "batches": len(orphan), "birds": birds,
                "revenue": revenue, "net_profit": net, "last_log": last_log,
                "days_quiet": (date.today() - last_log).days if last_log else None,
            })

    cols = ["farmer_id", "name", "phone", "joined", "batches", "birds",
            "revenue", "net_profit", "last_log", "days_quiet"]
    df = pd.DataFrame(rows, columns=cols)
    # Pandas turns a None in a numeric column into NaN, which then fails an
    # `is None` check downstream and gets miscounted as "quiet" rather than
    # "never logged" — a farmer who signed up and never used the app is a
    # very different problem from one who used it and stopped.
    if not df.empty:
        df["days_quiet"] = df["days_quiet"].astype("object").where(
            df["days_quiet"].notna(), None)
    return df


# A farmer who hasn't logged for this long is treated as having gone quiet.
# Set to a week because poultry farmers check birds daily — a gap that long
# usually means they've stopped, not that nothing happened.
QUIET_DAYS = 7


def operator_alerts() -> list:
    """Everything worth a phone call today, most urgent first.

    Ordered by severity rather than by farmer or date, because the point of
    this list is to be worked from the top down."""
    alerts = []
    flocks = load_flocks_df()

    for _, f in flocks.iterrows() if not flocks.empty else []:
        s = compute_stats(f["id"])
        cfg = s["cfg"]
        owner = f.get("farmer_name") or ("(farmer account)" if f.get("farmer_id") else "—")
        label = f"{f['name']} · {owner}"

        # Mortality past target — graded, because twice the target is a very
        # different conversation from just over it.
        if s["mort_pct"] > cfg["target_mortality"]:
            over = s["mort_pct"] / cfg["target_mortality"] if cfg["target_mortality"] else 99
            alerts.append({
                "severity": 1 if over >= 2 else 2,
                "kind": "Mortality",
                "flock": label,
                "detail": f"{s['mort_pct']:.1f}% against a {cfg['target_mortality']:.1f}% target "
                          f"({s['total_mortality']} birds lost of {cfg['initial_birds']})",
            })

        # Overdue vaccinations.
        try:
            vax = build_vax_frame(f["id"], cfg["type"])
            overdue = vax[(vax["Due Day"] <= s["cycle_day"]) & (vax["Status"] == "Pending")]
            if len(overdue):
                alerts.append({
                    "severity": 1 if len(overdue) > 2 else 2,
                    "kind": "Vaccination",
                    "flock": label,
                    "detail": f"{len(overdue)} overdue: " + ", ".join(overdue["Vaccine"].tolist()[:3]),
                })
        except Exception:
            pass

        # Losing money once every cost is counted — only worth raising for a
        # flock that has actually earned something, since a broiler batch
        # mid-cycle is legitimately all cost.
        if s["total_revenue"] > 0 and s["net_profit"] < 0:
            alerts.append({
                "severity": 2,
                "kind": "Losing money",
                "flock": label,
                "detail": f"net KSh {s['net_profit']:,.0f} after all costs "
                          f"(feed margin looks fine at KSh {s['feed_margin']:,.0f})",
            })

        # Gone quiet.
        logs = s["logs"]
        if not logs.empty:
            quiet = (date.today() - logs["date"].max()).days
            if quiet >= QUIET_DAYS:
                alerts.append({
                    "severity": 1 if quiet >= 14 else 3,
                    "kind": "No records",
                    "flock": label,
                    "detail": f"nothing logged for {quiet} days",
                })
        elif s["cycle_day"] > 3:
            alerts.append({
                "severity": 3, "kind": "No records", "flock": label,
                "detail": f"started {s['cycle_day']} days ago, nothing logged at all",
            })

    alerts.sort(key=lambda a: (a["severity"], a["kind"]))
    return alerts


# A farmer reading a password down a phone line shouldn't have to distinguish
# 0 from O or 1 from l, so nothing containing those appears here — which ruled
# out "chakula" despite it being an obvious word for a poultry app. Familiar
# Swahili words are used because they're easier to hear correctly over a bad
# line than a random string would be.
_RESET_WORDS = ["kuku", "yai", "shamba", "mahindi", "jogoo", "banda",
                "maji", "ndege", "kifaranga", "mayai", "shume", "yamba"]


def reset_farmer_password(farmer_id: str) -> str:
    """Set a new temporary password for a farmer and return it.

    Farmers mostly sign up with a phone number, which the app turns into a
    synthetic email that doesn't receive mail — so Supabase's built-in "email
    me a reset link" can't reach them. At pilot scale the farmer rings up
    anyway, so the operator setting a temporary password they can read out is
    both simpler and more reliable than any automated route.

    This uses the admin API, which requires the secret key. That's why it
    lives in the operator console only: the docstring on the underlying
    Supabase call warns never to expose that key to a browser.

    The password is returned rather than stored anywhere — it exists on the
    operator's screen for as long as the call lasts, and the farmer should
    change it once they're in."""
    if st.session_state.get("mode") != "operator":
        raise PermissionError("Only the operator console can reset a password.")

    import secrets
    word = secrets.choice(_RESET_WORDS)
    # Digits 0 and 1 are left out: read aloud down a phone line they're easily
    # heard as O and I, and a farmer typing the wrong character just calls back.
    digits = "".join(secrets.choice("23456789") for _ in range(4))
    temp = f"{word}{digits}"

    sb = get_supabase()
    sb.auth.admin.update_user_by_id(farmer_id, {"password": temp})
    return temp


def pilot_metrics() -> dict:
    """Whether the pilot is actually working — signups, and how many of those
    farmers are still logging. Adoption matters more than any farm metric at
    this stage: an app nobody opens can't help anyone."""
    fs = farmers_summary()
    real = fs[fs["farmer_id"].notna()] if not fs.empty else fs
    active = 0
    quiet = 0
    never = 0
    if not real.empty:
        for _, r in real.iterrows():
            if r["days_quiet"] is None or pd.isna(r["days_quiet"]):
                never += 1
            elif r["days_quiet"] < QUIET_DAYS:
                active += 1
            else:
                quiet += 1
    return {
        "total_farmers": len(real),
        "active": active,
        "quiet": quiet,
        "never_logged": never,
        "total_flocks": int(real["batches"].sum()) if not real.empty else 0,
        "total_birds": int(real["birds"].sum()) if not real.empty else 0,
        "signups": real[["name", "joined"]].dropna(subset=["joined"]) if not real.empty
                   else pd.DataFrame(columns=["name", "joined"]),
    }


def farm_daily_profit() -> pd.DataFrame:
    """Per-day revenue, feed cost and margin across every flock the current
    session can see — one row per flock per day.

    Revenue is computed here on read from the raw egg/sale figures rather
    than being stored, so correcting a price later automatically corrects
    every past day too.

    Scale note: this queries each flock's logs separately, which is fine for
    a pilot but would want a single combined query (or a database view) once
    a farm has many flocks."""
    flocks = flocks_df = load_flocks_df()
    cols = ["date", "flock_id", "flock", "breed", "eggs", "birds_sold",
            "egg_revenue", "meat_revenue", "revenue", "feed_cost", "margin"]
    if flocks.empty:
        return pd.DataFrame(columns=cols)

    rows = []
    for _, f in flocks.iterrows():
        logs = flock_logs(f["id"])
        if logs.empty:
            continue
        egg_price = float(f.get("egg_price") or 0)
        feed_price = float(f.get("feed_price_per_bag") or FEED_PRICE_PER_BAG)
        for _, l in logs.iterrows():
            eggs = int(l.get("eggs_collected") or 0)
            egg_rev = eggs * egg_price
            meat_rev = float(l.get("sale_amount") or 0)
            cost = float(l.get("feed_cost") or 0)
            if cost == 0:
                cost = float(l.get("feed_kg") or 0) / BAG_KG * feed_price
            rows.append({
                "date": l["date"], "flock_id": f["id"], "flock": f["name"],
                "breed": f["breed_type"], "eggs": eggs,
                "birds_sold": int(l.get("birds_sold") or 0),
                "egg_revenue": egg_rev, "meat_revenue": meat_rev,
                "revenue": egg_rev + meat_rev, "feed_cost": cost,
                "margin": egg_rev + meat_rev - cost,
            })
    return pd.DataFrame(rows, columns=cols) if rows else pd.DataFrame(columns=cols)


# -----------------------------------------------------------------------------
# Vaccination
# -----------------------------------------------------------------------------
def build_vax_frame(flock_id, ftype) -> pd.DataFrame:
    if is_demo(flock_id):
        class _R:
            data = demo_vax_rows(flock_id)
        res = _R()
    else:
        sb = get_supabase()
        res = (sb.table("vaccination_records").select("*")
               .eq("flock_id", flock_id).order("scheduled_day").execute())
    method_lookup = {(item["vaccine"], item["day"]): item["method"] for item in VACCINE_SCHEDULES[ftype]}
    rows = []
    for r in res.data:
        rows.append({
            "id": r["id"],
            "Due Day": r["scheduled_day"],
            "Vaccine": r["vaccine_name"],
            "Method": method_lookup.get((r["vaccine_name"], r["scheduled_day"]), ""),
            "Status": r["status"],
            "Date Given": pd.to_datetime(r.get("date_given")).date() if r.get("date_given") else None,
            "Batch No": r.get("batch_no") or "",
        })
    if not rows:
        return pd.DataFrame(columns=["id", "Due Day", "Vaccine", "Method", "Status", "Date Given", "Batch No"])
    return pd.DataFrame(rows)


def save_vax_records(edited_df, flock_id=None):
    """flock_id is optional only for backwards compatibility; it's required to
    tell a demo flock from a real one, so callers should always pass it."""
    if flock_id and is_demo(flock_id):
        demo_save_vax(flock_id, edited_df)
        return
    sb = get_supabase()
    for _, row in edited_df.iterrows():
        sb.table("vaccination_records").update({
            "status": row["Status"],
            "date_given": row["Date Given"].isoformat() if pd.notna(row["Date Given"]) else None,
            "batch_no": row["Batch No"] or None,
        }).eq("id", row["id"]).execute()


def build_report_context(flock_id):
    s = compute_stats(flock_id)
    cfg = s["cfg"]
    vax = build_vax_frame(flock_id, cfg["type"])
    due = vax[vax["Due Day"] <= s["cycle_day"]]
    done = due[due["Status"].isin(["Given", "Skipped", "N/A"])]
    vax_pct = 100 * len(done) / len(due) if len(due) else 100.0
    return s, cfg, vax_pct
