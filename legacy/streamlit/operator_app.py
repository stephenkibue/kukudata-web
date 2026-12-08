"""
KukuData — the operator console.

A separate app from app.py, for you and any staff. It uses the Supabase SECRET
key, which bypasses Row Level Security on purpose, so it can see every
farmer's flocks at once. That is exactly why it lives in its own file and runs
on its own port: a farmer should never be one mis-click away from a screen
that can read everyone's data.

Run it alongside the farmer app on a different port:
    streamlit run operator_app.py --server.port 8502

Access is gated by ADMIN_PIN in .streamlit/secrets.toml. Being a separate app
means you can also deploy it privately later (internal network, or simply not
deployed at all) while the farmer app is public.
"""

import pandas as pd
import streamlit as st

import db
import ui

PAGES = ["Alerts", "Farmers", "All batches", "Pilot", "Flocks", "Dashboard",
         "Profit", "FCR calculator", "Vaccination", "Bank report"]

ui.setup_page("KukuData — Operator", icon="🗂️")

OPERATOR_CSS = """
<style>
/* A visible marker that this is the staff console, not the farmer app —
   worth the pixels, given this view can read every farmer's data. */
.op-banner {
    background: #123B2E; color: #F7FAF5; border-radius: 12px;
    padding: 9px 15px; font-family: 'Hanken Grotesk', system-ui, sans-serif;
    font-size: 12.5px; font-weight: 600; letter-spacing: .04em;
    text-transform: uppercase; margin-bottom: 16px;
    display: flex; align-items: center; gap: 9px;
}
.op-banner span.dot {
    width: 8px; height: 8px; border-radius: 50%; background: #E8A400;
}
</style>
"""


def render_pin_gate():
    st.markdown(
        '<div class="brand" style="justify-content:center; padding:70px 0 6px;">'
        '<div class="brand__mark">🗂️</div>'
        '<div><div class="brand__name" style="color:var(--spruce)">KukuData</div>'
        '<div class="brand__tag" style="color:var(--muted)">Operator console</div></div></div>',
        unsafe_allow_html=True,
    )
    _, mid, _ = st.columns([1, 2, 1])
    with mid:
        pin = st.text_input("Operator PIN", type="password")
        if st.button("Enter"):
            expected = st.secrets.get("ADMIN_PIN", "")
            if expected and pin == expected:
                st.session_state["mode"] = "operator"
                st.rerun()
            else:
                st.error("Incorrect PIN.")
        st.caption("Farmers sign in through the main KukuData app, not here.")



SEVERITY = {1: ("bad", "Urgent"), 2: ("warn", "Worth a look"), 3: ("idle", "Keep an eye on")}


def render_alerts():
    """The 'who needs a phone call today' page.

    This is the reason the operator console exists as a separate app. A farmer
    opens KukuData to record what happened on their farm; an operator opens it
    to find out which farm needs attention. Reading a table of every batch and
    comparing each mortality figure against its own target is work the app
    should be doing."""
    alerts = db.operator_alerts()
    urgent = sum(1 for a in alerts if a["severity"] == 1)
    ui.page_header("Attention", "Alerts",
                   readouts=[("Total", len(alerts)), ("Urgent", urgent)],
                   live=True)

    if not alerts:
        ui.callout("Nothing needs attention right now — no flocks over their "
                   "mortality target, no overdue vaccinations, and everyone has "
                   "logged recently.", "ok")
        return

    ui.callout("Sorted most urgent first. Work down the list.", "info")

    for sev in (1, 2, 3):
        group = [a for a in alerts if a["severity"] == sev]
        if not group:
            continue
        kind, label = SEVERITY[sev]
        st.write("")
        ui.section_label(label, f"{len(group)} item{'s' if len(group) != 1 else ''}")
        for a in group:
            with st.container(border=True):
                c1, c2 = st.columns([1.1, 3])
                colour = {"bad": ui.COMB, "warn": ui.YOLK, "idle": ui.MUTED}[kind]
                c1.markdown(
                    f"<span style='color:{colour}; font-weight:700; font-size:13px'>"
                    f"{a['kind']}</span><br>"
                    f"<span style='color:var(--muted); font-size:12.5px'>{a['flock']}</span>",
                    unsafe_allow_html=True)
                c2.markdown(a["detail"])


def render_farmers():
    """One row per farmer rather than per flock. Days quiet is the column that
    matters most during a pilot — high mortality means someone is still trying,
    while silence usually means they've stopped."""
    fs = db.farmers_summary()
    ui.page_header("People", "Farmers",
                   readouts=[("Signed up", int((fs["farmer_id"].notna()).sum()) if not fs.empty else 0)])

    if fs.empty:
        ui.callout("No farmers have signed up yet.", "info")
        return

    real = fs[fs["farmer_id"].notna()]
    quiet = int(real["days_quiet"].apply(
        lambda v: v is not None and not pd.isna(v) and v >= db.QUIET_DAYS).sum()) if not real.empty else 0
    c1, c2, c3 = st.columns(3)
    with c1:
        ui.metric_card("Farmers", f"{len(real)}", "with their own account", sub_state="muted")
    with c2:
        ui.metric_card("Gone quiet", f"{quiet}",
                       f"no records for {db.QUIET_DAYS}+ days",
                       warning=quiet > 0, sub_state="bad" if quiet else "ok")
    with c3:
        ui.metric_card("Birds tracked", f"{int(fs['birds'].sum()):,}",
                       "across everyone", sub_state="muted")

    st.write("")
    ui.section_label("Everyone", "quietest first — those are the ones to call")
    disp = fs.copy()
    disp["Last record"] = disp.apply(
        lambda r: "never" if r["last_log"] is None or pd.isna(r["days_quiet"])
        else "today" if int(r["days_quiet"]) == 0
        else f"{int(r['days_quiet'])}d ago", axis=1)
    # Never-logged sorts to the very top: a farmer who signed up and never
    # used the app is the most urgent conversation of all.
    disp["_sort"] = disp["days_quiet"].apply(
        lambda v: 99999 if v is None or pd.isna(v) else float(v))
    disp = disp.sort_values("_sort", ascending=False)
    out = pd.DataFrame({
        "Farmer": disp["name"],
        "Phone": disp["phone"],
        "Joined": disp["joined"].apply(lambda d: d.strftime("%d %b %Y") if pd.notna(d) else "—"),
        "Batches": disp["batches"],
        "Birds": disp["birds"].map(lambda v: f"{int(v):,}"),
        "Revenue": disp["revenue"].map(lambda v: f"KSh {v:,.0f}"),
        "Net profit": disp["net_profit"].map(lambda v: f"KSh {v:,.0f}"),
        "Last record": disp["Last record"],
    })
    st.dataframe(out, hide_index=True, width='stretch')
    st.download_button("Download farmer list (CSV)", data=out.to_csv(index=False),
                       file_name="kukudata_farmers.csv", mime="text/csv")

    _password_reset(real)


def _password_reset(real):
    """Reset a farmer's password when they ring up locked out.

    Most farmers sign up with a phone number, which becomes a synthetic email
    that can't receive Supabase's reset link — so there's no self-service path
    for them. At pilot scale that's fine: they call, and you read out a
    temporary password. It also means you get to ask how they're getting on.

    This breaks somewhere around fifty or a hundred farmers, when you can't be
    the reset mechanism any more. Worth revisiting then, not before."""
    with st.expander("Reset a farmer's password"):
        if real.empty:
            ui.callout("No farmers with accounts yet.", "info")
            return

        ui.callout("Use this when a farmer calls saying they can't get in. You'll get "
                   "a temporary password to read out to them — ask them to change it "
                   "once they're logged in.", "info")

        opts = {r["farmer_id"]: f"{r['name']} · {r['phone']}" for _, r in real.iterrows()}
        pick = st.selectbox("Which farmer?", list(opts.keys()),
                            format_func=lambda i: opts[i], key="reset_pick")

        # Confirmation before acting: this immediately locks the farmer out of
        # whatever password they had, so a mis-click on the wrong name in a
        # list of similar ones would cause a second support call.
        confirm = st.checkbox(f"Yes, reset the password for {opts[pick]}",
                              key="reset_confirm")
        if st.button("Reset password", key="reset_go"):
            if not confirm:
                st.warning("Tick the box to confirm which farmer you mean.")
            else:
                try:
                    temp = db.reset_farmer_password(pick)
                    st.session_state["_reset_result"] = (opts[pick], temp)
                    st.rerun()
                except Exception as e:
                    st.error(f"Couldn't reset it: {e}")

        # Shown after the rerun, and only once — refreshing the page clears it,
        # so a temporary password isn't left sitting on screen indefinitely.
        if st.session_state.get("_reset_result"):
            who, temp = st.session_state.pop("_reset_result")
            st.success(f"Password reset for **{who}**")
            st.markdown(
                f"<div style='font-family:var(--mono); font-size:26px; font-weight:700; "
                f"letter-spacing:.06em; background:#F4EDE1; border-radius:12px; "
                f"padding:16px 20px; text-align:center; color:#231A12; margin:8px 0;'>"
                f"{temp}</div>", unsafe_allow_html=True)
            st.caption("Read this out to the farmer. It's shown once — if you lose it, "
                       "just reset again. Ask them to change it after logging in.")


def render_pilot():
    """How the pilot itself is going. At this stage adoption matters more than
    any farm metric — an app nobody opens can't help anyone, however good its
    mortality tracking is."""
    m = db.pilot_metrics()
    ui.page_header("Pilot", "How it's going",
                   readouts=[("Farmers", m["total_farmers"]), ("Batches", m["total_flocks"])])

    if m["total_farmers"] == 0:
        ui.callout("No farmers have signed up yet. Once they do, this page shows "
                   "how many are actually still using it.", "info")
        return

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        ui.metric_card("Signed up", f"{m['total_farmers']}", "total accounts", sub_state="muted")
    with c2:
        rate = m["active"] / m["total_farmers"] * 100 if m["total_farmers"] else 0
        ui.metric_card("Still active", f"{m['active']}",
                       f"{rate:.0f}% logged in the last {db.QUIET_DAYS} days",
                       sub_state="ok" if rate >= 60 else "warn")
    with c3:
        ui.metric_card("Gone quiet", f"{m['quiet']}",
                       f"no records for {db.QUIET_DAYS}+ days",
                       warning=m["quiet"] > 0, sub_state="bad" if m["quiet"] else "ok")
    with c4:
        ui.metric_card("Never logged", f"{m['never_logged']}",
                       "signed up but never used it",
                       warning=m["never_logged"] > 0,
                       sub_state="bad" if m["never_logged"] else "ok")

    if m["never_logged"] > 0:
        ui.callout(f"<b>{m['never_logged']} farmer(s) signed up but never logged anything.</b> "
                   "That usually points at onboarding rather than the farming — worth "
                   "asking them what stopped them.", "warn")

    signups = m["signups"]
    if not signups.empty and len(signups) > 1:
        st.write("")
        ui.section_label("Signups over time")
        s = signups.copy()
        s["joined"] = pd.to_datetime(s["joined"])
        counts = s.groupby("joined").size().reset_index(name="new")
        counts["total"] = counts["new"].cumsum()
        if ui._HAS_ALT:
            import altair as alt
            x = alt.X("joined:T", axis=alt.Axis(title=None, format="%d %b"))
            line = alt.Chart(counts).mark_line(color=ui.SPRUCE, strokeWidth=2.5,
                                               point=True).encode(
                x=x, y=alt.Y("total:Q", axis=alt.Axis(title="Farmers")))
            st.altair_chart(ui._finalize(line), width='stretch')
        else:
            st.line_chart(counts.set_index("joined")[["total"]])


def render_all_batches():
    """Every batch across every farmer, in one table."""
    flocks = db.load_flocks_df()
    ui.page_header("Overview", "All batches",
                   readouts=[("Flocks", len(flocks)),
                             ("Farmers", flocks["farmer_id"].nunique() if not flocks.empty else 0)])

    if flocks.empty:
        ui.callout("No flocks in the database yet.", "info")
        return

    rows = []
    for _, f in flocks.iterrows():
        s = db.compute_stats(f["id"])
        cfg = s["cfg"]
        owner = f.get("farmer_name") or ""
        if not owner:
            owner = "(farmer account)" if f.get("farmer_id") else "—"
        rows.append({
            "Farmer": owner,
            "Batch": f["name"],
            "Type": f["breed_type"],
            "Day": s["cycle_day"],
            "Birds": f"{s['active']:,}",
            "Mortality": f"{s['mort_pct']:.1f}%",
            "Eggs": f"{s['total_eggs']:,}",
            "Revenue": f"KSh {s['total_revenue']:,.0f}",
            "All costs": f"KSh {s['total_costs']:,.0f}",
            # Net, not feed margin — the farmer app moved to net profit and
            # the console showing a different number for the same flock would
            # be worse than showing nothing.
            "Net profit": f"KSh {s['net_profit']:,.0f}",
            "_margin_raw": s["net_profit"],
            "_mort_raw": s["mort_pct"],
            "_target_mort": cfg["target_mortality"],
        })
    df = pd.DataFrame(rows)

    total_margin = df["_margin_raw"].sum()
    over_target = int((df["_mort_raw"] > df["_target_mort"]).sum())
    c1, c2, c3 = st.columns(3)
    with c1:
        ui.metric_card("Batches tracked", f"{len(df)}", "across all farmers", sub_state="muted")
    with c2:
        ui.metric_card("Combined net profit", f"KSh {total_margin:,.0f}",
                       "after every tracked cost", warning=total_margin < 0,
                       sub_state="ok" if total_margin >= 0 else "bad")
    with c3:
        ui.metric_card("Above mortality target", f"{over_target}",
                       "batches needing attention",
                       warning=over_target > 0, sub_state="bad" if over_target else "ok")

    st.write("")
    ui.section_label("Every batch", "sorted by margin")
    display = df.drop(columns=["_margin_raw", "_mort_raw", "_target_mort"])
    st.dataframe(display, hide_index=True, width='stretch')

    st.write("")
    st.download_button("Download everything (CSV)",
                       data=display.to_csv(index=False),
                       file_name="kukudata_all_farmers.csv", mime="text/csv")


# ---------------------------------------------------------------------------
# Router
# ---------------------------------------------------------------------------
if "_pending_active_flock" in st.session_state:
    st.session_state["active_flock"] = st.session_state.pop("_pending_active_flock")
if "_pending_nav_page" in st.session_state:
    st.session_state["nav_page"] = st.session_state.pop("_pending_nav_page")

if st.session_state.get("mode") != "operator":
    render_pin_gate()
    st.stop()

st.markdown(OPERATOR_CSS, unsafe_allow_html=True)
st.markdown('<div class="op-banner"><span class="dot"></span>'
            'Operator console · you are seeing every farmer\'s data</div>',
            unsafe_allow_html=True)

flocks_df = db.load_flocks_df()
flock_labels = {row["id"]: f"{row['name']} ({row['breed_type']})"
                for _, row in flocks_df.iterrows()}

with st.sidebar:
    st.markdown(
        '<div class="brand"><div class="brand__mark">🗂️</div>'
        '<div><div class="brand__name">KukuData</div>'
        '<div class="brand__tag">Operator</div></div></div>',
        unsafe_allow_html=True,
    )
    st.markdown('<div class="rail-div"></div>', unsafe_allow_html=True)
    st.markdown('<div class="rail-label">Active flock</div>', unsafe_allow_html=True)
    flock_options = list(flock_labels.keys())
    if flock_options:
        selected_flock = st.selectbox("Active flock", flock_options, key="active_flock",
                                      format_func=lambda fid: flock_labels.get(fid, fid),
                                      label_visibility="collapsed")
    else:
        selected_flock = None
        st.markdown('<div class="rail-note">No flocks in the database yet.</div>',
                    unsafe_allow_html=True)

    st.markdown('<div class="rail-label">Navigate</div>', unsafe_allow_html=True)
    visible_pages = [
        p for p in PAGES
        if p != "FCR calculator"
        or (selected_flock and db.get_flock(selected_flock)["type"] in db.FCR_BREEDS)
    ]
    if st.session_state.get("nav_page") not in visible_pages:
        st.session_state["nav_page"] = visible_pages[0]
    active_page = st.radio("Navigate", visible_pages, key="nav_page",
                           label_visibility="collapsed")

    st.markdown('<div class="rail-div"></div>', unsafe_allow_html=True)
    if selected_flock and db.flock_logs(selected_flock).empty:
        if st.button("Fill with sample data (testing)"):
            db.seed_demo_data(selected_flock)
            st.rerun()
    if st.button("Log out"):
        for key in ["mode", "active_flock", "nav_page"]:
            st.session_state.pop(key, None)
        st.rerun()

if active_page == "Alerts":
    render_alerts()
elif active_page == "Farmers":
    render_farmers()
elif active_page == "Pilot":
    render_pilot()
elif active_page == "All batches":
    render_all_batches()
elif active_page == "Flocks":
    ui.render_flocks(flocks_df, flock_labels)
elif active_page == "Profit":
    ui.render_profit()
elif not selected_flock:
    st.info("Add a flock on the Flocks page to get started.")
elif active_page == "Dashboard":
    ui.render_dashboard(selected_flock, flock_labels)
elif active_page == "FCR calculator":
    ui.render_fcr(selected_flock, flock_labels)
elif active_page == "Vaccination":
    ui.render_vax(selected_flock, flock_labels)
elif active_page == "Bank report":
    ui.render_report(selected_flock, flock_labels)

st.markdown('<div class="kuku-footer"><b>KukuData</b> · operator console</div>',
            unsafe_allow_html=True)
