"""
ui.py — everything both KukuData apps draw.

There are two front ends (app.py for farmers, operator_app.py for staff) and
they share the same theme, components, and page renderers. Keeping them here
means a fix to a chart or a metric card lands in both apps at once, rather
than drifting apart in two copies — which is exactly how the FCR bug earlier
in this project managed to exist in two places with different behaviour.

This module defines things only; it must never run Streamlit commands at
import time, or whichever app imports it would render stray widgets.
"""

from datetime import date, datetime, timedelta

import pandas as pd
import streamlit as st

try:
    import altair as alt
    _HAS_ALT = True
except Exception:
    _HAS_ALT = False

import db


def flock_short(label: str) -> str:
    return label.split(" - ")[-1] if " - " in label else label


SPRUCE, BONE, PAPER = "#123B2E", "#F1F3EC", "#FBFCF8"
YOLK, SPROUT, COMB = "#E8A400", "#2F9E5B", "#C4362F"
INK, MUTED, LINE = "#17241D", "#667A6E", "#E3E7DD"
F_MONO, F_BODY = "JetBrains Mono", "Hanken Grotesk"



def setup_page(title: str, icon: str = "🐔"):
    """Each app calls this once, first thing. Streamlit requires
    set_page_config to be the first Streamlit command in a script, so this
    can't run at import time — the two apps need different titles."""
    st.set_page_config(
        page_title=title,
        page_icon=icon,
        layout="wide",
        initial_sidebar_state="expanded",
    )
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,500..800&family=Hanken+Grotesk:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;700&display=swap');
        :root {
            --spruce:#123B2E; --bone:#F1F3EC; --paper:#FBFCF8; --yolk:#E8A400;
            --sprout:#2F9E5B; --comb:#C4362F; --ink:#17241D; --muted:#667A6E; --line:#E3E7DD;
            --display:'Bricolage Grotesque', system-ui, sans-serif;
            --body:'Hanken Grotesk', system-ui, sans-serif;
            --mono:'JetBrains Mono', ui-monospace, monospace;
        }
        [data-testid="stAppViewContainer"], .main, .stApp { background: var(--bone); }
        [data-testid="stHeader"] { background: transparent; }
        .block-container { padding-top: 2.2rem; max-width: 1240px; }
        html, body, [class*="css"] { font-family: var(--body); color: var(--ink); }
        h1,h2,h3,h4 { font-family: var(--display); color: var(--ink); }
        a { color: var(--spruce); }
        section[data-testid="stSidebar"] { background: var(--spruce); }
        section[data-testid="stSidebar"] p,
        section[data-testid="stSidebar"] label,
        section[data-testid="stSidebar"] h1,
        section[data-testid="stSidebar"] h2,
        section[data-testid="stSidebar"] h3,
        section[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] { color: #D7DFD3; }
        .brand { display:flex; align-items:center; gap:12px; padding:4px 2px 6px; }
        .brand__mark { width:44px; height:44px; border-radius:12px;
            background:linear-gradient(135deg,#1B5138,#0E3325); display:grid; place-items:center;
            font-size:23px; box-shadow: inset 0 0 0 1px rgba(232,164,0,.4); }
        .brand__name { font-family:var(--display); font-weight:800; font-size:21px; color:#F6FAF4; line-height:1; }
        .brand__tag { font-family:var(--mono); font-size:10px; letter-spacing:.1em; color:var(--yolk);
            text-transform:uppercase; margin-top:4px; }
        .rail-div { height:1px; background:rgba(255,255,255,0.10); margin:14px 0; }
        .rail-label { color:#8FA598; font-family:var(--body); font-weight:700; font-size:10px;
            letter-spacing:.16em; text-transform:uppercase; margin:2px 0 6px; }
        .rail-note { background:rgba(255,255,255,0.05); border:1px solid rgba(255,255,255,0.09);
            border-radius:12px; padding:12px 14px; color:#C9D3C6; font-family:var(--body);
            font-size:12.5px; line-height:1.5; }
        .rail-note b { color:#F6FAF4; }
        section[data-testid="stSidebar"] div[role="radiogroup"] { gap:4px; }
        section[data-testid="stSidebar"] div[role="radiogroup"] > label {
            display:flex; align-items:center; width:100%; padding:10px 12px; border-radius:10px;
            cursor:pointer; color:#C9D3C6; font-family:var(--body); font-weight:600; font-size:14px;
            border:1px solid transparent; transition:background .15s, color .15s; }
        section[data-testid="stSidebar"] div[role="radiogroup"] > label > div:first-child { display:none; }
        section[data-testid="stSidebar"] div[role="radiogroup"] > label:hover {
            background:rgba(232,164,0,0.08); color:#F4F7F1; }
        section[data-testid="stSidebar"] div[role="radiogroup"] > label:has(input:checked) {
            background:rgba(232,164,0,0.14); color:#FFFFFF; border-color:rgba(232,164,0,0.35);
            box-shadow: inset 3px 0 0 var(--yolk); }
        .console { background:var(--spruce); border-radius:16px; padding:22px 24px; margin-bottom:22px;
            display:flex; justify-content:space-between; align-items:flex-end; gap:16px; flex-wrap:wrap;
            position:relative; overflow:hidden; }
        .console::after { content:''; position:absolute; right:-40px; top:-50px; width:200px; height:200px;
            background:radial-gradient(circle, rgba(232,164,0,0.20), transparent 70%); pointer-events:none; }
        .console__eyebrow { color:var(--yolk); font-family:var(--body); font-weight:700; font-size:11px;
            letter-spacing:.18em; text-transform:uppercase; }
        .console__title { color:#F7FAF5; font-family:var(--display); font-weight:700; font-size:30px;
            line-height:1.04; margin-top:6px; }
        .console__readouts { display:flex; gap:22px; align-items:center; position:relative; z-index:1; }
        .ro { display:flex; flex-direction:column; gap:2px; }
        .ro__k { color:#8FA598; font-size:10px; letter-spacing:.12em; text-transform:uppercase;
            font-family:var(--body); font-weight:600; }
        .ro__v { color:#EAF0E6; font-family:var(--mono); font-size:15px; font-weight:500; }
        .ro--live { flex-direction:row; align-items:center; gap:7px; color:#EAF0E6;
            font-family:var(--body); font-weight:700; font-size:12px; letter-spacing:.1em; }
        .livedot { width:9px; height:9px; border-radius:50%; background:var(--sprout);
            box-shadow:0 0 0 0 rgba(47,158,91,.6); animation:pulse 2.2s infinite; }
        @keyframes pulse { 0%{box-shadow:0 0 0 0 rgba(47,158,91,.5)}
            70%{box-shadow:0 0 0 9px rgba(47,158,91,0)} 100%{box-shadow:0 0 0 0 rgba(47,158,91,0)} }
        .rc { position:relative; background:var(--paper); border:1px solid var(--line); border-radius:14px;
            padding:18px 16px 14px; height:100%; overflow:hidden; transition:transform .15s, box-shadow .15s; }
        .rc:hover { transform:translateY(-2px); box-shadow:0 8px 22px rgba(18,59,46,0.08); }
        .rc__rule { position:absolute; left:0; top:0; height:4px; width:100%; background:#C7D1C4; }
        .rc--live .rc__rule{background:var(--sprout);} .rc--bad .rc__rule{background:var(--comb);}
        .rc--warn .rc__rule{background:var(--yolk);} .rc--idle .rc__rule{background:#C7D1C4;}
        .rc__eyebrow { font-family:var(--body); font-weight:700; font-size:11px; letter-spacing:.1em;
            text-transform:uppercase; color:var(--muted); }
        .rc__value { font-family:var(--mono); font-weight:700; font-size:29px; color:var(--ink);
            margin:8px 0 9px; letter-spacing:-.01em; line-height:1; }
        .rc__foot { display:flex; align-items:center; gap:8px; }
        .rc__sub { font-family:var(--body); font-size:12px; font-weight:500; color:var(--muted); }
        .rc--live .rc__sub{color:var(--sprout);} .rc--bad .rc__sub{color:var(--comb);} .rc--warn .rc__sub{color:#A87700;}
        .dot { width:8px; height:8px; border-radius:50%; background:#C7D1C4; flex:0 0 auto; }
        .rc--live .dot{background:var(--sprout);} .rc--bad .dot{background:var(--comb);} .rc--warn .dot{background:var(--yolk);}
        .sl { display:flex; align-items:center; gap:10px; margin:6px 0 12px; }
        .sl__txt { font-family:var(--display); font-weight:700; font-size:15px; letter-spacing:.02em;
            color:var(--ink); text-transform:uppercase; }
        .sl__txt::before { content:''; display:inline-block; width:8px; height:8px; background:var(--yolk);
            margin-right:10px; border-radius:2px; transform:translateY(-1px); }
        .sl__hint { font-size:12px; color:var(--muted); font-family:var(--body); }
        .callout { border-radius:12px; padding:13px 16px; font-family:var(--body); font-size:14px;
            line-height:1.5; border:1px solid var(--line); border-left:4px solid var(--muted);
            color:var(--ink); margin:6px 0; }
        .callout--info{border-left-color:var(--spruce); background:#EEF3EC;}
        .callout--ok{border-left-color:var(--sprout); background:#E9F5EE;}
        .callout--warn{border-left-color:var(--yolk); background:#FBF3DD;}
        .callout--bad{border-left-color:var(--comb); background:#F9E7E4;}
        .callout b{font-weight:700;}
        .seal-wrap { display:flex; gap:18px; align-items:center; background:var(--paper);
            border:1px solid var(--line); border-radius:16px; padding:18px 20px; }
        .seal { width:76px; height:76px; border-radius:50%; display:grid; place-items:center; flex:0 0 auto;
            background:conic-gradient(var(--seal-c) calc(var(--pct)*1%), var(--line) 0); }
        .seal__inner { width:58px; height:58px; border-radius:50%; background:var(--paper); display:grid;
            place-items:center; font-family:var(--mono); font-weight:700; font-size:16px; color:var(--ink); }
        .seal__body h4 { margin:0 0 4px; font-family:var(--display); font-size:16px; }
        .seal__body p { margin:0; color:var(--muted); font-size:13px; font-family:var(--body); line-height:1.5; }
        .stButton>button, .stDownloadButton>button, [data-testid="stFormSubmitButton"] button {
            background:var(--yolk); color:#3A2A00; font-family:var(--body); font-weight:700; border:none;
            border-radius:10px; padding:10px 18px; width:100%; transition:background .15s, transform .1s; }
        .stButton>button:hover, .stDownloadButton>button:hover,
        [data-testid="stFormSubmitButton"] button:hover { background:#CE9200; color:#2A1E00; }
        .stButton>button:active, .stDownloadButton>button:active { transform:translateY(1px); }
        .stTextInput input, .stNumberInput input, .stDateInput input { border-radius:9px; }
        .stTextInput input:focus, .stNumberInput input:focus {
            border-color:var(--yolk); box-shadow:0 0 0 2px rgba(232,164,0,.2); }
        .stTabs [data-baseweb="tab-list"] { gap:6px; border-bottom:1px solid var(--line); }
        .stTabs [data-baseweb="tab"] { font-family:var(--body); font-weight:600; color:var(--muted); }
        .stTabs [aria-selected="true"] { color:var(--spruce) !important; }
        .stTabs [data-baseweb="tab-highlight"] { background:var(--yolk) !important; }
        button:focus-visible, input:focus-visible { outline:2px solid var(--yolk); outline-offset:2px; }
        .kuku-footer { color:var(--muted); font-size:12px; text-align:center; margin-top:42px;
            padding-top:14px; border-top:1px solid var(--line); font-family:var(--body); }
        .kuku-footer b { color:var(--spruce); font-family:var(--display); }
    
    /* ---- phones ----
       Farmers use this on a phone in a chicken house, often one-handed and
       in bad light. Streamlit's default columns squeeze to unusable widths
       on a narrow screen, so below 640px they stack instead. Touch targets
       go up to 44px, which is the minimum most accessibility guidance gives
       for something you tap without looking carefully. */
    @media (max-width: 640px) {
        .block-container { padding: 1rem 0.75rem 3rem !important; }
        [data-testid="column"] {
            width: 100% !important; flex: 1 1 100% !important;
            min-width: 100% !important;
        }
        .console { padding: 16px 16px 18px; border-radius: 14px; }
        .console__title { font-size: 22px; }
        .console__readouts { gap: 14px; margin-top: 10px; }
        .rc { padding: 14px 13px 12px; }
        .rc__value { font-size: 24px; }
        .stButton > button,
        [data-testid="stFormSubmitButton"] button { min-height: 44px; }
        .stTextInput input, .stNumberInput input, .stDateInput input {
            min-height: 44px; font-size: 16px;  /* 16px stops iOS zooming on tap */
        }
        [data-testid="stDataFrame"] { font-size: 12.5px; }
        .seal-wrap { flex-direction: column; text-align: center; gap: 12px; }
    }

    @media (prefers-reduced-motion: reduce) { *{animation:none !important; transition:none !important;} }
        </style>
        """,
        unsafe_allow_html=True,
    )


def page_header(eyebrow, title, readouts=None, live=False):
    ro = ""
    for k, v in (readouts or []):
        ro += f'<div class="ro"><span class="ro__k">{k}</span><span class="ro__v">{v}</span></div>'
    if live:
        ro += '<div class="ro--live"><span class="livedot"></span>LIVE</div>'
    st.markdown(
        f'<div class="console"><div>'
        f'<div class="console__eyebrow">{eyebrow}</div>'
        f'<div class="console__title">{title}</div></div>'
        f'<div class="console__readouts">{ro}</div></div>',
        unsafe_allow_html=True,
    )


def metric_card(title, value, sub, warning=False, sub_state="ok"):
    state = "bad" if warning else {"ok": "live", "bad": "bad",
                                   "muted": "idle", "warn": "warn"}.get(sub_state, "idle")
    st.markdown(
        f'<div class="rc rc--{state}"><div class="rc__rule"></div>'
        f'<div class="rc__eyebrow">{title}</div>'
        f'<div class="rc__value">{value}</div>'
        f'<div class="rc__foot"><span class="dot"></span>'
        f'<span class="rc__sub">{sub}</span></div></div>',
        unsafe_allow_html=True,
    )


def section_label(text, hint=None):
    h = f'<span class="sl__hint">{hint}</span>' if hint else ""
    st.markdown(f'<div class="sl"><span class="sl__txt">{text}</span>{h}</div>',
                unsafe_allow_html=True)


def callout(text, kind="info"):
    st.markdown(f'<div class="callout callout--{kind}">{text}</div>', unsafe_allow_html=True)


def compliance_seal(pct, kind, title, body):
    c = {"ok": SPROUT, "warn": YOLK, "bad": COMB}[kind]
    st.markdown(
        f'<div class="seal-wrap"><div class="seal" style="--pct:{pct:.0f}; --seal-c:{c};">'
        f'<div class="seal__inner">{pct:.0f}%</div></div>'
        f'<div class="seal__body"><h4>{title}</h4><p>{body}</p></div></div>',
        unsafe_allow_html=True,
    )


def _finalize(chart):
    return (chart.properties(height=300, background="transparent")
            .configure_view(strokeWidth=0)
            .configure_axis(labelFont=F_MONO, titleFont=F_BODY, titleFontSize=11,
                            labelColor=MUTED, titleColor=INK, grid=False,
                            domainColor=LINE, tickColor=LINE)
            .configure_axisY(grid=True, gridColor=LINE, gridDash=[2, 3]))


def chart_cumulative_mortality(df, initial_birds, target_pct):
    """Deaths so far as a percentage of the birds placed, against the target.

    Daily death bars show spikes but don't answer the question a farmer
    actually has — 'am I going to end this cycle within my target?' — which is
    a running total, not a series of one-day numbers."""
    d = df.copy().sort_values("date")
    d["date"] = pd.to_datetime(d["date"])
    d["cum_pct"] = d["mortality"].cumsum() / max(1, initial_birds) * 100
    d["target"] = target_pct

    x = alt.X("date:T", axis=alt.Axis(title=None, format="%b %d"))
    band = alt.Chart(d).mark_area(opacity=0.14, color=COMB).encode(
        x=x, y=alt.Y("cum_pct:Q", axis=alt.Axis(title="Deaths so far (%)")))
    line = alt.Chart(d).mark_line(color=COMB, strokeWidth=2.5).encode(x=x, y="cum_pct:Q")
    target = alt.Chart(d).mark_line(color=MUTED, strokeWidth=1.8,
                                    strokeDash=[5, 4]).encode(x=x, y="target:Q")
    return _finalize(alt.layer(band, line, target))


def chart_eggs(df, active_birds):
    """Daily eggs collected, with the hen-day lay rate on a second axis.

    The raw count alone is misleading as a flock shrinks: 80 eggs from 100
    hens and 80 from 120 hens are very different results. The rate line is
    what actually shows whether the birds are performing."""
    d = df.copy().sort_values("date")
    d["date"] = pd.to_datetime(d["date"])
    d["rate"] = d["eggs_collected"] / max(1, active_birds) * 100

    x = alt.X("date:T", axis=alt.Axis(title=None, format="%b %d"))
    bars = alt.Chart(d).mark_bar(color=YOLK, opacity=0.75, size=5).encode(
        x=x, y=alt.Y("eggs_collected:Q", axis=alt.Axis(title="Eggs")))
    rate = alt.Chart(d).mark_line(color=SPRUCE, strokeWidth=2.5).encode(
        x=x, y=alt.Y("rate:Q", axis=alt.Axis(title="Lay rate (%)")))
    return _finalize(alt.layer(bars, rate).resolve_scale(y="independent"))


# -----------------------------------------------------------------------------
# Login gate
# -----------------------------------------------------------------------------
def render_flocks(flocks_df, flock_labels):
    is_farmer = st.session_state.get("mode") == "farmer"
    page_header("All flocks", "Flocks", readouts=[("Total flocks", len(flock_labels))])

    section_label("Add a new flock")
    with st.form("add_flock", clear_on_submit=True):
        c1, c2 = st.columns(2)
        name = c1.text_input("Flock name", placeholder="e.g. Batch D - House 3")
        ftype = c2.selectbox("Bird type", list(db.VACCINE_SCHEDULES.keys()))
        if is_farmer:
            farmer_name, farmer_phone = "", ""
        else:
            c3, c4 = st.columns(2)
            farmer_name = c3.text_input("Farmer name (optional)")
            farmer_phone = c4.text_input("Farmer phone (optional)")
        c5, c6 = st.columns(2)
        initial_birds = c5.number_input("Number of birds", min_value=1, step=10, value=500)
        start = c6.date_input("Start date (day-old arrival)", value=date.today())
        submitted = st.form_submit_button("Add flock")

    if submitted:
        clean_name = (name or "").strip()
        if not clean_name:
            st.warning("Give the flock a name before saving.")
        else:
            farmer_id = st.session_state.get("farmer_user_id") if is_farmer else None
            try:
                new_id = db.add_flock(clean_name, farmer_name.strip(), farmer_phone.strip(),
                                      ftype, initial_birds, start, farmer_id=farmer_id)
            except Exception as exc:
                # A failed save should leave the farmer looking at the form with
                # an explanation, not at a Python traceback with the useful part
                # redacted out of it.
                st.error(str(exc))
            else:
                # Practice mode ends the moment a real flock exists. Clearing the
                # cached count forces a re-check on the next run, so the demo
                # flocks disappear immediately rather than lingering for a click.
                st.session_state.pop("_real_flock_count", None)
                st.session_state.pop("_demo", None)
                st.session_state["_pending_active_flock"] = new_id
                st.toast(f"{clean_name} added", icon="🐣")
                st.rerun()

    st.write("")
    # Re-read rather than trusting the dataframe passed in: on the run where a
    # flock is added, that copy was captured before the insert, so the demo
    # would briefly appear alongside the farmer's first real flock.
    flocks_df = db.load_flocks_df()

    if flocks_df.empty:
        callout("No flocks in the database yet.", "info")
        return

    section_label("All flocks", "tap Open to jump to that flock's dashboard")
    if flocks_df.empty:
        callout("No flocks in the database yet.", "info")
        return
    for _, frow in flocks_df.iterrows():
        fid = frow["id"]
        cfg = db.get_flock(fid)
        s = db.compute_stats(fid)
        with st.container(border=True):
            c1, c2, c3, c4, c5, c6 = st.columns([2.4, 1.3, 0.9, 1.1, 1.1, 0.9])
            farmer_line = cfg["farmer_name"] or "—"
            if cfg["farmer_phone"]:
                farmer_line += f" · {cfg['farmer_phone']}"
            c1.markdown(f"**{frow['name']}**  \n<span style='color:var(--muted); font-size:12.5px'>{farmer_line}</span>",
                        unsafe_allow_html=True)
            c2.markdown(f"{cfg['type']}")
            c3.markdown(f"Day {s['cycle_day']}")
            c4.markdown(f"{s['active']:,} birds")
            over = s["mort_pct"] > cfg["target_mortality"]
            mort_color = COMB if over else SPROUT
            c5.markdown(f"<span style='color:{mort_color}; font-weight:700'>{s['mort_pct']:.1f}% mort.</span>",
                        unsafe_allow_html=True)
            if c6.button("Open", key=f"open_{fid}"):
                st.session_state["_pending_active_flock"] = fid
                st.session_state["_pending_nav_page"] = "Dashboard"
                st.rerun()

            _flock_manage(fid, cfg, frow["name"])

    _closed_batches()
    _export_button(flocks_df)


def _flock_manage(fid, cfg, name):
    """Correcting and closing a batch, tucked into an expander so the list
    stays scannable. A farmer only comes here when something's wrong, but when
    it is wrong — a mistyped bird count skewing every mortality figure — they
    need it badly."""
    with st.expander("Edit or close this batch"):
        e1, e2, e3 = st.columns(3)
        new_name = e1.text_input("Name", value=name, key=f"nm_{fid}")
        new_birds = e2.number_input(
            "Birds placed", min_value=1, step=10, value=int(cfg["initial_birds"]),
            key=f"bd_{fid}",
            help="This is what mortality is measured against, so a typo here "
                 "makes every health figure wrong.")
        new_start = e3.date_input("Start date", value=cfg["start"], key=f"sd_{fid}")
        if st.button("Save changes", key=f"sv_{fid}"):
            db.update_flock_details(fid, name=new_name.strip() or name,
                                    initial_birds=new_birds, start_date=new_start)
            st.toast("Batch updated", icon="✏️")
            st.rerun()

        st.write("")
        st.markdown("**Finished with this batch?**")
        st.caption("Closing keeps every record for your history but takes the batch "
                   "out of your active list and your farm totals. You can reopen it.")
        if st.button("Close this batch", key=f"cl_{fid}"):
            db.close_flock(fid)
            st.session_state.pop("active_flock", None)
            st.toast(f"{name} closed", icon="✅")
            st.rerun()

        # Deletion is deliberately harder to reach than closing, and needs the
        # batch name typed out. Closing is almost always what someone actually
        # wants; deleting is for a batch created by mistake.
        st.write("")
        with st.expander("Delete permanently"):
            callout("This removes the batch and every record with it. It cannot be "
                    "undone. If you've simply finished the batch, close it instead — "
                    "that keeps your history.", "bad")
            typed = st.text_input(f'Type "{name}" to confirm', key=f"dl_{fid}")
            if st.button("Delete forever", key=f"dlb_{fid}"):
                if typed.strip() == name:
                    db.delete_flock(fid)
                    st.session_state.pop("active_flock", None)
                    st.toast(f"{name} deleted", icon="🗑️")
                    st.rerun()
                else:
                    st.warning("The name doesn't match. Nothing was deleted.")


def _closed_batches():
    """Finished batches, out of the way but not gone — a farmer comparing this
    cycle to the last one needs them."""
    all_f = db.load_flocks_df(include_closed=True)
    if all_f.empty or "closed_at" not in all_f.columns:
        return
    closed = all_f[all_f["closed_at"].notna()]
    if closed.empty:
        return
    st.write("")
    with st.expander(f"Finished batches ({len(closed)})"):
        st.caption("Kept for your records. Reopen one if you closed it by mistake.")
        for _, r in closed.iterrows():
            s = db.compute_stats(r["id"])
            c1, c2, c3, c4 = st.columns([2.2, 1.2, 1.6, 1])
            c1.markdown(f"**{r['name']}**")
            c2.markdown(r["breed_type"])
            c3.markdown(f"net KSh {s['net_profit']:,.0f}")
            if c4.button("Reopen", key=f"ro_{r['id']}"):
                db.reopen_flock(r["id"])
                st.toast("Reopened", icon="↩️")
                st.rerun()


def _export_button(flocks_df):
    """A farmer's records belong to them. Being able to walk away with the data
    is part of why they'd trust putting it in here at all."""
    if flocks_df.empty:
        return
    st.write("")
    all_ids = db.load_flocks_df(include_closed=True)["id"].tolist()
    st.download_button("Download all my records (CSV)",
                       data=db.export_farmer_data(all_ids),
                       file_name="my_kukudata_records.csv", mime="text/csv")


def render_dashboard(flock_id, flock_labels):
    s = db.compute_stats(flock_id)
    cfg = s["cfg"]
    label = flock_labels.get(flock_id, str(flock_id))
    page_header("Live monitoring", "Flock overview",
                readouts=[("Flock", flock_short(label)), ("Cycle day", s["cycle_day"])],
                live=True)

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        metric_card("Active birds", f"{s['active']:,}", f"of {cfg['initial_birds']:,} placed", sub_state="muted")
    with c2:
        if cfg["type"] in db.FCR_BREEDS:
            if s["fcr"] is None:
                metric_card("Feed conversion", "—", "log feed + weight", sub_state="muted")
            else:
                good = s["fcr"] <= cfg["target_fcr"]
                metric_card("Feed conversion", f"{s['fcr']:.2f}",
                            f"target ≤ {cfg['target_fcr']:.2f} · {'on track' if good else 'above target'}",
                            warning=not good, sub_state="ok" if good else "bad")
        else:
            # FCR is meaningless for laying birds — feed becomes eggs, not body
            # weight. Cost per egg is the comparable efficiency measure.
            cpe = s["feed_cost_per_egg"]
            if cpe is None:
                metric_card("Feed cost / egg", "—", "no eggs logged yet", sub_state="muted")
            else:
                price = cfg["egg_price"]
                good = price > 0 and cpe < price
                sub = (f"egg sells for KSh {price:,.0f}" if price > 0
                       else "set an egg price to compare")
                metric_card("Feed cost / egg", f"KSh {cpe:,.1f}", sub,
                            warning=price > 0 and not good,
                            sub_state="ok" if good else ("bad" if price > 0 else "muted"))
    with c3:
        over = s["mort_pct"] > cfg["target_mortality"]
        diff = s["mort_pct"] - cfg["target_mortality"]
        metric_card("Mortality", f"{s['mort_pct']:.1f}%",
                    (f"{diff:.1f}% over target" if over else f"within {cfg['target_mortality']:.1f}% target"),
                    warning=over, sub_state="bad" if over else "ok")
    with c4:
        metric_card("Feed spend", f"KSh {s['feed_spend']:,.0f}", f"{s['total_bags']:.1f} bags used", sub_state="muted")

    st.write("")

    # The mortality history sits directly under the mortality card, collapsed.
    # Most days a farmer only needs the number; the day it looks wrong, the
    # trend is one tap away. Anything behind a tap gets seen less, which is
    # the right trade for history but would be wrong for an urgent figure —
    # hence the cards above stay always-visible.
    fl = s["logs"]
    if not fl.empty and fl["mortality"].sum() > 0:
        with st.expander("See how deaths are tracking against your target"):
            if _HAS_ALT:
                st.altair_chart(
                    chart_cumulative_mortality(fl, cfg["initial_birds"], cfg["target_mortality"]),
                    width='stretch')
                st.caption(f"Red = deaths so far as a share of the {cfg['initial_birds']:,} birds "
                           f"placed · dashed grey = your {cfg['target_mortality']:.1f}% target.")
            else:
                st.line_chart(fl.set_index("date")[["mortality"]])

    lays_eggs = cfg["type"] in db.EGG_LAYING_BREEDS
    today = date.today()
    todays = db.get_log_entry(flock_id, today)
    yday = db.get_log_entry(flock_id, today - timedelta(days=1))

    # Tell the farmer up front whether today is already done, rather than
    # letting them fill the whole form and discover afterwards that they
    # overwrote it.
    if todays:
        section_label("Today's record", "already saved — saving again will replace it")
    else:
        section_label("Today's record")

    with st.container(border=True):
        if todays:
            callout(f"You already logged today: {todays['mortality']} death(s)"
                    + (f", {todays['eggs_collected']} eggs" if lays_eggs else "")
                    + f", {todays['feed_bags']:.1f} bags of feed. "
                    "Filling this in again will replace those numbers.", "warn")

        with st.form("daily_log", clear_on_submit=True):
            entry_date = st.date_input("Date", value=today, max_value=today,
                                       help="You can't log a future day.")

            # --- deaths ---
            # Almost always 0, 1 or 2. Buttons inside a form can't update
            # other fields, so this stays a number input — but stepping by 1
            # from a default of 0 means the common case is one tap, and no
            # farmer ever accidentally records a death they didn't have.
            st.markdown("**Birds that died today**")
            birds_dead = st.number_input(
                "Deaths", min_value=0, step=1, value=0,
                label_visibility="collapsed",
                help="Leave at 0 if none died — that's the normal day.")
            if yday and yday["mortality"] > 0:
                st.caption(f"Yesterday: {yday['mortality']} died")

            # --- eggs ---
            if lays_eggs:
                st.markdown("**Eggs collected**")
                eggs = st.number_input(
                    "Eggs", min_value=0, step=1,
                    value=int(todays["eggs_collected"]) if todays else 0,
                    label_visibility="collapsed")
                if yday and yday["eggs_collected"]:
                    st.caption(f"Yesterday: {yday['eggs_collected']} eggs")
            else:
                eggs = 0

            # --- feed ---
            # Defaulted to yesterday's amount rather than a made-up 2.5,
            # because feeding is routine and yesterday is the best guess
            # anyone can make. A fixed default is a number nobody entered
            # being saved as if it were measured.
            st.markdown("**Feed used**")
            feed_default = float(yday["feed_bags"]) if yday else 0.0
            feed_bags = st.number_input(
                "Feed (50 kg bags)", min_value=0.0, step=0.5, value=feed_default,
                label_visibility="collapsed",
                help="In 50 kg bags. Half a bag is 0.5.")
            fp = cfg["feed_price_per_bag"]
            if feed_default:
                st.caption(f"Same as yesterday ({feed_default:.1f} bags "
                           f"≈ KSh {feed_default * fp:,.0f}). Change it if today was different.")
            else:
                st.caption(f"Feed for this batch costs KSh {fp:,.0f} a bag.")

            # --- weight ---
            # Deliberately optional and defaulted to 0, NOT to the target.
            # Defaulting to the target meant a farmer who didn't weigh
            # anything still silently recorded a perfect weight, which then
            # fed straight into FCR. A blank is honest; an invented
            # measurement is not.
            weighed = st.checkbox(
                "I weighed some birds today",
                value=False,
                help="Only tick this if you actually put birds on a scale. "
                     "Guessed weights make your feed-efficiency figures wrong.")
            avg_weight = st.number_input(
                "Average weight of the birds you weighed (g)",
                min_value=0, step=10, value=0)

            with st.expander("Did you sell any birds today?"):
                s1, s2 = st.columns(2)
                birds_sold = s1.number_input("Birds sold", min_value=0, step=1, value=0)
                sale_amount = s2.number_input("Total received (KSh)", min_value=0.0,
                                              step=100.0, value=0.0)

            notes = st.text_input(
                "Anything worth remembering?",
                placeholder="Gave Gumboro booster · birds looked dull · water pump broke")

            submitted = st.form_submit_button(
                "Save today's record" if not todays else "Replace today's record")

        if submitted:
            problems = []
            # Catch the mistakes that quietly poison the numbers. A death
            # count above the flock size is a typo; weight in kilos instead of
            # grams is the most common unit slip.
            if birds_dead > s["active"]:
                problems.append(
                    f"You entered {birds_dead} deaths but only {s['active']:,} birds "
                    "are alive in this batch. Check the number.")
            if lays_eggs and eggs > s["active"] * 1.05:
                problems.append(
                    f"{eggs:,} eggs from {s['active']:,} birds is more than one each — "
                    "hens can't lay more than one egg a day.")
            if weighed and avg_weight == 0:
                problems.append(
                    "You ticked that you weighed birds but left the weight at 0.")
            if weighed and 0 < avg_weight < 50:
                problems.append(
                    f"{avg_weight} g is very light for a bird — did you mean "
                    f"{avg_weight * 1000:,} g? Weight is in grams, not kilos.")
            if birds_sold > s["active"]:
                problems.append(
                    f"You can't sell {birds_sold} birds from a batch of {s['active']:,}.")
            if birds_sold > 0 and sale_amount == 0:
                problems.append("You recorded birds sold but no money received.")

            if problems:
                for p in problems:
                    st.error(p)
            else:
                was_update = db.add_log_entry(
                    flock_id, entry_date, feed_bags, birds_dead,
                    avg_weight if weighed else 0, notes,
                    eggs_collected=eggs, birds_sold=birds_sold, sale_amount=sale_amount)
                # A toast disappears. For the one action a farmer repeats every
                # day, confirm what was actually saved so they can see it landed
                # without hunting through the history.
                bits = [f"{birds_dead} death(s)"]
                if lays_eggs:
                    bits.append(f"{eggs} eggs")
                bits.append(f"{feed_bags:.1f} bags of feed")
                if weighed and avg_weight:
                    bits.append(f"{avg_weight:,} g average")
                if birds_sold:
                    bits.append(f"{birds_sold} sold for KSh {sale_amount:,.0f}")
                verb = "Replaced" if was_update else "Saved"
                st.session_state[f"_saved_{flock_id}"] = (
                    f"{verb} {entry_date.strftime('%a %d %b')}: " + ", ".join(bits))
                st.rerun()

    # Shown after the rerun so it survives the form clearing.
    if st.session_state.get(f"_saved_{flock_id}"):
        callout("✅ " + st.session_state.pop(f"_saved_{flock_id}"), "ok")

    if not fl.empty:
        with st.expander("Recent entries"):
            recent_cols = ["date", "feed_bags", "mortality", "avg_weight_g", "notes"]
            if lays_eggs:
                recent_cols.insert(2, "eggs_collected")
            st.dataframe(fl.sort_values("date", ascending=False)[recent_cols].head(8),
                         hide_index=True, width='stretch')

        # Correcting a past day used to mean guessing the date and retyping
        # everything from memory, with no way to see what was already there.
        # This loads the existing record so a farmer can fix one number.
        with st.expander("Fix an earlier day"):
            dates = sorted(fl["date"].unique(), reverse=True)[:60]
            pick = st.selectbox("Which day?", dates,
                                format_func=lambda d: d.strftime("%a %d %b %Y"),
                                key=f"fixday_{flock_id}")
            existing = db.get_log_entry(flock_id, pick)
            if existing:
                with st.form(f"fixform_{flock_id}"):
                    g1, g2 = st.columns(2)
                    x_feed = g1.number_input("Feed used (50 kg bags)", min_value=0.0,
                                             step=0.5, value=float(existing["feed_bags"]))
                    x_dead = g2.number_input("Deaths", min_value=0, step=1,
                                             value=int(existing["mortality"]))
                    g3, g4 = st.columns(2)
                    if lays_eggs:
                        x_eggs = g3.number_input("Eggs collected", min_value=0, step=1,
                                                 value=int(existing["eggs_collected"]))
                        x_wt = g4.number_input("Sample weight (g)", min_value=0, step=10,
                                               value=int(existing["avg_weight_g"] or 0))
                    else:
                        x_eggs = 0
                        x_wt = g3.number_input("Sample weight (g)", min_value=0, step=10,
                                               value=int(existing["avg_weight_g"] or 0))
                    g5, g6 = st.columns(2)
                    x_sold = g5.number_input("Birds sold", min_value=0, step=1,
                                             value=int(existing["birds_sold"]))
                    x_amt = g6.number_input("Total received (KSh)", min_value=0.0,
                                            step=100.0, value=float(existing["sale_amount"]))
                    x_notes = st.text_input("Notes", value=existing["notes"])
                    fixed = st.form_submit_button("Save correction")
                if fixed:
                    db.add_log_entry(flock_id, pick, x_feed, x_dead, x_wt, x_notes,
                                     eggs_collected=x_eggs, birds_sold=x_sold,
                                     sale_amount=x_amt)
                    st.toast(f"{pick.strftime('%d %b')} corrected", icon="✏️")
                    st.rerun()

                if st.button("Delete this day's record", key=f"deld_{flock_id}"):
                    db.delete_log_entry(flock_id, pick)
                    st.toast(f"{pick.strftime('%d %b')} removed", icon="🗑️")
                    st.rerun()

    st.write("")
    section_label("Compliance")
    comp = s["completeness"]
    kind = "ok" if comp >= 90 else "warn" if comp >= 70 else "bad"
    cc1, cc2 = st.columns([3, 1])
    with cc1:
        compliance_seal(comp, kind, "Poultry Regulations 2023 readiness",
                        f"{s['days_logged']} of {s['cycle_day']} cycle days recorded for "
                        f"{flock_short(label)}. Feed and vaccination logs are timestamped for audit review.")
    with cc2:
        st.write("")
        if st.button("Open bank report"):
            st.session_state["_pending_nav_page"] = "Bank report"
            st.rerun()


def render_profit():
    """Money, organised by how each kind of bird actually earns.

    An earlier version summed every flock into one "profit by day" line. That
    was close to useless: a broiler batch earns nothing for six weeks and then
    everything on one day, while layers trickle in daily. Added together, the
    broiler sale looks like a freak spike and the layers' steady margin
    disappears into the noise. Worse, a kienyeji farmer couldn't tell whether
    the money was coming from eggs or from meat — which is the one decision a
    dual-purpose bird actually forces you to make.

    So the page now separates by earning model:
        Layers   — eggs, judged daily
        Broilers — meat, judged per finished batch
        Kienyeji — both, with the split shown explicitly
    """
    df = db.farm_daily_profit()
    page_header("Money", "Profit",
                readouts=[("Batches", df["flock"].nunique() if not df.empty else 0)])

    if df.empty:
        callout("No records yet. Log eggs, feed and any bird sales on the "
                "Dashboard and this page will fill in.", "info")
        return

    callout("<b>What this shows:</b> revenue minus feed, batch costs (chicks, "
            "vaccines, medicine, labour) and this batch's share of housing. Set those "
            "under <b>Costs</b> below — until you do, only feed is counted and the "
            "profit shown will look better than it is.", "info")

    # ---- whole farm, one line each so nothing is hidden in a total ----
    section_label("Whole farm")
    rev = df["revenue"].sum()
    feed = df["feed_cost"].sum()

    # Costs that don't sit on a daily log line: batch costs live on the flock,
    # housing is amortised per flock. Summed here across every flock shown.
    flock_ids = df["flock_id"].unique()
    other = sum(db.get_flock(fid).get("other_costs", 0) for fid in flock_ids)
    housing = db.housing_cost_per_batch() * len(flock_ids)
    net = rev - feed - other - housing
    feed_margin = rev - feed

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        metric_card("Revenue", f"KSh {rev:,.0f}",
                    f"eggs KSh {df['egg_revenue'].sum():,.0f} · "
                    f"meat KSh {df['meat_revenue'].sum():,.0f}", sub_state="muted")
    with c2:
        metric_card("All costs", f"KSh {feed + other + housing:,.0f}",
                    f"feed {feed:,.0f} · other {other:,.0f} · housing {housing:,.0f}",
                    sub_state="muted")
    with c3:
        metric_card("Net profit", f"KSh {net:,.0f}",
                    "after every tracked cost" if net >= 0 else "you're losing money",
                    warning=net < 0, sub_state="ok" if net >= 0 else "bad")
    with c4:
        pct = (net / rev * 100) if rev > 0 else 0
        metric_card("Profit margin", f"{pct:.0f}%", "of revenue", sub_state="muted")

    # Feed margin is kept visible alongside net profit because they answer
    # different questions. Feed margin is the day-to-day one: if today's eggs
    # aren't covering today's feed, something is wrong right now. Net profit
    # is the verdict on the batch as a whole. A flock can look healthy on feed
    # margin and still lose money once chicks and labour are counted — which
    # is exactly what this page now makes visible.
    if abs(feed_margin - net) > 1:
        callout(f"<b>Feed margin is KSh {feed_margin:,.0f}</b> — that's revenue minus feed "
                f"only, and it's what to watch day to day. <b>Net profit is "
                f"KSh {net:,.0f}</b> once chicks, vaccines, labour and housing are counted. "
                "The gap between them is the money that's easy to forget.",
                "info" if net >= 0 else "warn")

    # ---- then split by what the birds are actually for ----
    for breed, blurb in [
        ("Layers", "eggs, day by day"),
        ("Broilers", "meat, per finished batch"),
        ("Kienyeji", "eggs and meat together"),
    ]:
        sub = df[df["breed"] == breed]
        if sub.empty:
            continue
        st.write("")
        section_label(breed, blurb)
        if breed == "Layers":
            _profit_layers(sub)
        elif breed == "Broilers":
            _profit_broilers(sub)
        else:
            _profit_kienyeji(sub)

    st.write("")
    with st.expander("Costs — chicks, vaccines, labour, housing"):
        st.caption("Feed is already counted from your daily records. This is "
                   "everything else.")
        names = {row["id"]: row["name"] for _, row in db.load_flocks_df().iterrows()}
        if names:
            cfid = st.selectbox("Batch", list(names.keys()),
                                format_func=lambda i: names[i], key="cost_flock")
            ccfg = db.get_flock(cfid)
            # Itemised rather than one box: a farmer could previously see the
            # margin was thin but not which cost was eating it. Chicks are a
            # one-off, labour is ongoing — they call for different responses.
            birds = ccfg["initial_birds"]
            chick_ref = {"Broilers": 105, "Layers": 150, "Kienyeji": 110}.get(ccfg["type"], 110)
            k1, k2 = st.columns(2)
            c_chicks = k1.number_input(
                "Chicks (KSh)", min_value=0.0, step=500.0,
                value=float(ccfg.get("cost_chicks", 0)),
                help=f"About KSh {birds * chick_ref:,.0f} for {birds:,} at ~{chick_ref}/chick.")
            c_vax = k2.number_input(
                "Vaccines & medicine (KSh)", min_value=0.0, step=500.0,
                value=float(ccfg.get("cost_vaccines", 0)),
                help=f"Full lifetime vaccination runs about KSh {birds * 50:,.0f} "
                     f"(~50/bird) — far less than losing birds to disease.")
            k3, k4 = st.columns(2)
            c_lab = k3.number_input(
                "Labour (KSh)", min_value=0.0, step=500.0,
                value=float(ccfg.get("cost_labour", 0)),
                help="Count your own time too, even if you don't pay yourself — "
                     "otherwise the batch looks more profitable than it is.")
            c_oth = k4.number_input(
                "Anything else (KSh)", min_value=0.0, step=500.0,
                value=float(ccfg.get("cost_other", 0)),
                help="Transport, bedding, water, electricity.")
            st.caption(f"Total beyond feed: **KSh {c_chicks + c_vax + c_lab + c_oth:,.0f}**")
            if st.button("Save batch costs"):
                db.update_flock_costs_itemised(cfid, c_chicks, c_vax, c_lab, c_oth)
                st.toast("Costs updated", icon="💰")
                st.rerun()

        st.write("")
        st.markdown("**Housing & equipment**")
        st.caption("The chicken house, feeders, drinkers and brooders are bought once "
                   "and used for many batches, so the cost is spread rather than "
                   "charged to a single flock.")
        h = db.get_housing_settings()
        if not h.get("editable", True):
            if h.get("reason") == "operator":
                callout("Housing is set by each farmer on their own account, so it "
                        "isn't editable here. Batch costs above still apply.", "info")
            else:
                callout("These are example figures for practice mode.", "info")
        h1, h2 = st.columns(2)
        hc = h1.number_input("Total spent on housing & equipment (KSh)",
                             min_value=0.0, step=5000.0,
                             value=float(h["housing_cost"]))
        hb = h2.number_input("Spread over how many batches?", min_value=1, step=1,
                             value=int(h["housing_batches"]),
                             help="How many batches you expect this housing to serve "
                                  "before it needs replacing.")
        st.caption(f"That works out at KSh {hc / max(1, hb):,.0f} charged to each batch.")
        if h.get("editable", True) and st.button("Save housing"):
            db.update_housing_settings(hc, hb)
            st.toast("Housing updated", icon="🏠")
            st.rerun()

    with st.expander("Adjust prices for a batch"):
        st.caption("Prices start from Kenyan market averages — change them to what "
                   "you actually get. Past days are recalculated automatically.")
        names = {row["id"]: row["name"] for _, row in db.load_flocks_df().iterrows()}
        if names:
            fid = st.selectbox("Batch", list(names.keys()),
                               format_func=lambda i: names[i], key="price_flock")
            fcfg = db.get_flock(fid)
            p1, p2, p3 = st.columns(3)
            egg_p = p1.number_input("Egg price (KSh)", min_value=0.0, step=1.0,
                                    value=float(fcfg["egg_price"]))
            meat_p = p2.number_input("Meat price (KSh/kg)", min_value=0.0, step=10.0,
                                     value=float(fcfg["meat_price_per_kg"]))
            feed_p = p3.number_input("Feed price (KSh/bag)", min_value=0.0, step=100.0,
                                     value=float(fcfg["feed_price_per_bag"]))
            if st.button("Save prices"):
                db.update_flock_prices(fid, egg_p, meat_p, feed_p)
                st.toast("Prices updated", icon="💰")
                st.rerun()



def _net_for(sub):
    """Net profit for the batches in this slice: revenue less feed, less each
    batch's own costs, less its share of housing."""
    rev = sub["revenue"].sum()
    feed = sub["feed_cost"].sum()
    ids = sub["flock_id"].unique()
    other = sum(db.get_flock(f).get("other_costs", 0) for f in ids)
    housing = db.housing_cost_per_batch() * len(ids)
    return rev - feed - other - housing, other, housing


def _batch_table(sub, cols, labels):
    """Per-batch summary rows, formatted as money."""
    g = sub.groupby("flock", as_index=False)[cols].sum()
    disp = g.copy()
    for c in cols:
        if c in ("eggs", "birds_sold"):
            disp[c] = disp[c].map(lambda v: f"{int(v):,}")
        else:
            disp[c] = disp[c].map(lambda v: f"KSh {v:,.0f}")
    disp.columns = ["Batch"] + labels
    st.dataframe(disp, hide_index=True, width='stretch')


def _profit_layers(sub):
    """Layers earn from eggs every day, so a daily margin line is meaningful —
    and a run of red days is a real warning worth seeing."""
    eggs = int(sub["eggs"].sum())
    rev = sub["egg_revenue"].sum() + sub["meat_revenue"].sum()
    cost = sub["feed_cost"].sum()
    per_egg_cost = cost / eggs if eggs else 0

    c1, c2, c3 = st.columns(3)
    with c1:
        metric_card("Eggs", f"{eggs:,}", "collected", sub_state="muted")
    with c2:
        metric_card("Feed cost / egg", f"KSh {per_egg_cost:,.1f}" if eggs else "—",
                    "what each egg costs to produce", sub_state="muted")
    with c3:
        net, _, _ = _net_for(sub)
        metric_card("Net profit", f"KSh {net:,.0f}",
                    f"feed margin was KSh {rev - cost:,.0f}",
                    warning=net < 0, sub_state="ok" if net >= 0 else "bad")

    daily = (sub.groupby("date", as_index=False)[["revenue", "feed_cost", "margin"]]
                .sum().sort_values("date"))
    if _HAS_ALT and len(daily) > 1:
        st.altair_chart(_margin_bars(daily), width='stretch')
        st.caption("Green = eggs covered that day's feed · red = they didn't.")
    _batch_table(sub, ["eggs", "egg_revenue", "feed_cost", "margin"],
                 ["Eggs", "Egg revenue", "Feed cost", "Margin"])
    _egg_chart_picker(sub, "layers")


def _egg_chart_picker(sub, key_suffix):
    """Lay-rate history for one batch. A drop in the rate is usually the
    earliest sign of disease, heat stress or a feed problem — and it shows up
    here before it shows up in the money."""
    names = sub[["flock_id", "flock"]].drop_duplicates()
    if names.empty:
        return
    opts = dict(zip(names["flock_id"], names["flock"]))
    with st.expander("See how laying is trending"):
        fid = st.selectbox("Batch", list(opts.keys()), format_func=lambda i: opts[i],
                           key=f"egg_chart_{key_suffix}")
        elogs = db.flock_logs(fid)
        if elogs.empty or elogs["eggs_collected"].sum() == 0:
            callout("No eggs logged for this batch yet.", "info")
            return
        active = db.compute_stats(fid)["active"]
        if _HAS_ALT and len(elogs) > 1:
            st.altair_chart(chart_eggs(elogs, active), width='stretch')
            st.caption("Gold bars = eggs collected each day · green line = lay rate "
                       "(eggs per 100 birds). The rate matters more than the count — "
                       "as a flock shrinks, fewer eggs isn't necessarily worse laying.")
        else:
            st.line_chart(elogs.set_index("date")[["eggs_collected"]])


def _profit_broilers(sub):
    """Broilers earn nothing for weeks, then everything at once. A daily margin
    chart here would be six weeks of red followed by one green spike, which
    reads as a disaster right up until it doesn't. Per-batch totals and cost
    per bird are the figures that actually answer 'did this batch work?'."""
    sold = int(sub["birds_sold"].sum())
    rev = sub["meat_revenue"].sum()
    cost = sub["feed_cost"].sum()

    c1, c2, c3 = st.columns(3)
    with c1:
        metric_card("Birds sold", f"{sold:,}", "so far", sub_state="muted")
    with c2:
        metric_card("Feed cost / bird sold", f"KSh {cost / sold:,.0f}" if sold else "—",
                    "feed spent per bird sold" if sold else "no sales logged yet",
                    sub_state="muted")
    with c3:
        net, _, _ = _net_for(sub)
        if sold == 0:
            metric_card("Net profit", f"KSh {net:,.0f}",
                        "still growing — no sales yet", sub_state="muted")
        else:
            metric_card("Net profit", f"KSh {net:,.0f}",
                        f"feed margin was KSh {rev - cost:,.0f}",
                        warning=net < 0, sub_state="ok" if net >= 0 else "bad")

    if sold == 0:
        callout("This batch hasn't been sold yet, so it's all cost so far — that's "
                "normal for broilers. The margin only makes sense once birds go out.",
                "info")
    _batch_table(sub, ["birds_sold", "meat_revenue", "feed_cost", "margin"],
                 ["Birds sold", "Meat revenue", "Feed cost", "Margin"])


def _profit_kienyeji(sub):
    """Kienyeji earn from both, so the split is the whole point: a farmer
    deciding whether to keep a bird laying or sell it needs to see which side
    is actually paying."""
    egg_rev = sub["egg_revenue"].sum()
    meat_rev = sub["meat_revenue"].sum()
    cost = sub["feed_cost"].sum()
    total = egg_rev + meat_rev

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        share = (egg_rev / total * 100) if total else 0
        metric_card("From eggs", f"KSh {egg_rev:,.0f}",
                    f"{share:.0f}% of revenue · {int(sub['eggs'].sum()):,} eggs",
                    sub_state="muted")
    with c2:
        share = (meat_rev / total * 100) if total else 0
        metric_card("From meat", f"KSh {meat_rev:,.0f}",
                    f"{share:.0f}% of revenue · {int(sub['birds_sold'].sum()):,} birds",
                    sub_state="muted")
    with c3:
        metric_card("Feed cost", f"KSh {cost:,.0f}", "for this flock", sub_state="muted")
    with c4:
        net, _, _ = _net_for(sub)
        metric_card("Net profit", f"KSh {net:,.0f}",
                    f"feed margin was KSh {total - cost:,.0f}",
                    warning=net < 0, sub_state="ok" if net >= 0 else "bad")

    daily = (sub.groupby("date", as_index=False)[["egg_revenue", "meat_revenue", "feed_cost"]]
                .sum().sort_values("date"))
    if _HAS_ALT and len(daily) > 1:
        d = daily.copy()
        d["date"] = pd.to_datetime(d["date"])
        long = d.melt(id_vars="date", value_vars=["egg_revenue", "meat_revenue"],
                      var_name="source", value_name="amount")
        long["source"] = long["source"].map({"egg_revenue": "Eggs", "meat_revenue": "Meat"})
        x = alt.X("date:T", axis=alt.Axis(title=None, format="%b %d"))
        bars = alt.Chart(long).mark_bar(size=5).encode(
            x=x, y=alt.Y("amount:Q", axis=alt.Axis(title="Revenue (KSh)"), stack=True),
            color=alt.Color("source:N", scale=alt.Scale(domain=["Eggs", "Meat"],
                                                        range=[YOLK, COMB]),
                            legend=alt.Legend(title=None, orient="top")))
        st.altair_chart(_finalize(bars), width='stretch')
        st.caption("Gold = egg revenue · red = bird sales. Eggs come in daily; "
                   "meat arrives in lumps whenever you sell.")
    _batch_table(sub, ["eggs", "egg_revenue", "birds_sold", "meat_revenue",
                       "feed_cost", "margin"],
                 ["Eggs", "Egg revenue", "Birds sold", "Meat revenue",
                  "Feed cost", "Margin"])
    _egg_chart_picker(sub, "kienyeji")


def _margin_bars(daily):
    d = daily.copy()
    d["date"] = pd.to_datetime(d["date"])
    x = alt.X("date:T", axis=alt.Axis(title=None, format="%b %d"))
    return _finalize(alt.Chart(d).mark_bar(size=6).encode(
        x=x, y=alt.Y("margin:Q", axis=alt.Axis(title="Margin (KSh)")),
        color=alt.condition(alt.datum.margin >= 0, alt.value(SPROUT), alt.value(COMB))))


def render_fcr(flock_id, flock_labels):
    s = db.compute_stats(flock_id)
    cfg = s["cfg"]
    label = flock_labels.get(flock_id, str(flock_id))

    if cfg["type"] not in db.FCR_BREEDS:
        page_header("Efficiency", "FCR calculator",
                    readouts=[("Flock", flock_short(label)), ("Type", cfg["type"])])
        callout(f"<b>FCR doesn't apply to {cfg['type']}.</b> Feed conversion ratio measures "
                "kilos of feed per kilo of <i>weight gain</i>, which only makes sense for "
                "meat birds. A hen at point of lay has largely stopped growing but still "
                "eats every day, so her FCR would look alarming while she's actually "
                "performing well — the feed is becoming eggs, not body weight.", "info")
        cpe = s["feed_cost_per_egg"]
        if cpe is not None:
            c1, c2 = st.columns(2)
            with c1:
                metric_card("Feed cost / egg", f"KSh {cpe:,.1f}",
                            f"{s['total_eggs']:,} eggs from KSh {s['feed_spend']:,.0f} feed",
                            sub_state="muted")
            with c2:
                price = cfg["egg_price"]
                if price > 0:
                    per_egg_margin = price - cpe
                    metric_card("Margin / egg", f"KSh {per_egg_margin:,.1f}",
                                f"selling at KSh {price:,.0f}",
                                warning=per_egg_margin < 0,
                                sub_state="ok" if per_egg_margin >= 0 else "bad")
                else:
                    metric_card("Margin / egg", "—", "set an egg price first", sub_state="muted")
        else:
            callout("Log some eggs on the Dashboard and this page will show your "
                    "feed cost per egg instead.", "warn")
        return

    page_header("Efficiency", "FCR calculator",
                readouts=[("Flock", flock_short(label)), ("Target", f"≤ {cfg['target_fcr']:.2f}")])

    callout("<b>FCR = feed consumed (kg) ÷ weight gain (kg).</b> Lower is better — "
            "fewer kilos of feed per kilo of growth. Most reliable when feed is logged "
            "across the whole cycle.", "info")

    mode = st.radio("Data source", ["Use logged data", "Enter manually"], horizontal=True)
    if mode == "Use logged data":
        feed_kg, birds, weight_g = s["total_feed_kg"], s["active"], s["latest_weight"]
        if feed_kg == 0 or weight_g == 0:
            callout("Not enough logged data yet. Add daily records on the dashboard, "
                    "or switch to manual entry.", "warn")
    else:
        c1, c2, c3 = st.columns(3)
        feed_kg = c1.number_input("Total feed (50 kg bags)", min_value=0.0,
                                  value=round(s["total_bags"], 1), step=0.5) * db.BAG_KG
        birds = c2.number_input("Live birds", min_value=0, value=int(s["active"]), step=10)
        weight_g = c3.number_input("Average weight (g)", min_value=0,
                                   value=int(s["latest_weight"] or cfg["target_weight_g"]), step=10)

    gain_kg = birds * max(0, weight_g - db.INITIAL_CHICK_WEIGHT_G) / 1000.0
    fcr = feed_kg / gain_kg if gain_kg > 0 else None

    st.write("")
    r1, r2, r3 = st.columns(3)
    with r1:
        metric_card("Computed FCR", f"{fcr:.2f}" if fcr else "—", f"target ≤ {cfg['target_fcr']:.2f}", sub_state="muted")
    with r2:
        metric_card("Weight gain", f"{gain_kg:,.0f} kg",
                    f"{birds:,} birds · +{max(0, weight_g - db.INITIAL_CHICK_WEIGHT_G):,.0f} g each", sub_state="muted")
    with r3:
        cost = (feed_kg / db.BAG_KG * db.FEED_PRICE_PER_BAG / gain_kg) if gain_kg > 0 else 0
        metric_card("Feed cost / kg gain", f"KSh {cost:,.0f}", "spend per kg of growth", sub_state="muted")

    st.write("")
    if fcr:
        if fcr <= cfg["target_fcr"]:
            callout(f"FCR {fcr:.2f} is at or below the {cfg['target_fcr']:.2f} target — efficient conversion.", "ok")
        elif fcr <= cfg["target_fcr"] + 0.2:
            callout(f"FCR {fcr:.2f} is a little above target. Check feed wastage, water "
                    "access, and house temperature.", "warn")
        else:
            callout(f"FCR {fcr:.2f} is well above the {cfg['target_fcr']:.2f} target. "
                    "Investigate feed quality, disease, or over-feeding.", "bad")

    with st.expander("What's a healthy FCR?"):
        st.dataframe(pd.DataFrame({
            "Bird type": ["Broilers", "Layers (grower)", "Kienyeji / indigenous"],
            "Typical FCR": ["1.5 – 1.8", "2.0 – 2.4", "2.5 – 3.2"],
        }), hide_index=True, width='stretch')


def render_vax(flock_id, flock_labels):
    cfg = db.get_flock(flock_id)
    day = db.cycle_day(flock_id)
    label = flock_labels.get(flock_id, str(flock_id))
    page_header("Compliance", "Vaccination",
                readouts=[("Flock", flock_short(label)), ("Type", cfg["type"]), ("Day", day)])

    df = db.build_vax_frame(flock_id, cfg["type"])
    overdue = df[(df["Due Day"] <= day) & (df["Status"] == "Pending")]
    due_rows = df[df["Due Day"] <= day]
    done_rows = due_rows[due_rows["Status"].isin(["Given", "Skipped", "N/A"])]
    completeness = 100 * len(done_rows) / len(due_rows) if len(due_rows) else 100.0

    m1, m2, m3 = st.columns(3)
    with m1:
        metric_card("Audit complete", f"{completeness:.0f}%", f"{len(done_rows)} of {len(due_rows)} due",
                    sub_state="ok" if completeness >= 90 else "warn")
    with m2:
        metric_card("Overdue", f"{len(overdue)}", "past due, unrecorded",
                    warning=len(overdue) > 0, sub_state="bad" if len(overdue) else "ok")
    with m3:
        metric_card("In schedule", f"{len(df)}", f"{cfg['type']} programme", sub_state="muted")

    st.write("")
    if len(overdue):
        callout("<b>Overdue:</b> " + ", ".join(overdue["Vaccine"].tolist()), "bad")

    section_label("Schedule & records", "edit status, date, and batch — then save")
    edited = st.data_editor(
        df, hide_index=True, width='stretch', key=f"vax_{flock_id}",
        column_order=["Due Day", "Vaccine", "Method", "Status", "Date Given", "Batch No"],
        column_config={
            "Due Day": st.column_config.NumberColumn("Due Day", disabled=True, width="small"),
            "Vaccine": st.column_config.TextColumn("Vaccine", disabled=True),
            "Method": st.column_config.TextColumn("Method", disabled=True),
            "Status": st.column_config.SelectboxColumn("Status", options=db.VAX_STATUS_OPTIONS),
            "Date Given": st.column_config.DateColumn("Date Given"),
            "Batch No": st.column_config.TextColumn("Batch No"),
        },
    )
    if st.button("Save vaccination records"):
        db.save_vax_records(edited, flock_id)
        st.toast("Vaccination records saved", icon="💉")
        st.rerun()


def render_report(flock_id, flock_labels):
    s, cfg, vax_pct = db.build_report_context(flock_id)
    label = flock_labels.get(flock_id, str(flock_id))
    page_header("Compliance", "Bank report",
                readouts=[("Flock", flock_short(label)), ("Completeness", f"{s['completeness']:.0f}%")])

    section_label("Dossier preview")
    # Show whichever efficiency metric actually applies to this breed.
    if cfg["type"] in db.FCR_BREEDS:
        eff_label = "Feed conversion (FCR)"
        eff_value = f"{s['fcr']:.2f}" if s["fcr"] else "N/A"
    else:
        eff_label = "Feed cost per egg"
        eff_value = (f"KSh {s['feed_cost_per_egg']:,.1f}"
                     if s["feed_cost_per_egg"] is not None else "N/A")

    prev = pd.DataFrame({
        "Metric": ["Bird type", "Cycle day", "Active birds", "Cumulative mortality",
                   eff_label, "Feed consumed", "Feed spend",
                   "Other costs (chicks, vaccines, labour)",
                   "Housing share", "Total revenue", "Net profit",
                   "Log completeness", "Vaccination completeness"],
        "Value": [cfg["type"], str(s["cycle_day"]), f"{s['active']:,}", f"{s['mort_pct']:.1f}%",
                  eff_value,
                  f"{s['total_feed_kg']:,.0f} kg ({s['total_bags']:.1f} bags)",
                  f"KSh {s['feed_spend']:,.0f}",
                  f"KSh {s['other_costs']:,.0f}",
                  f"KSh {s['housing_share']:,.0f}",
                  f"KSh {s['total_revenue']:,.0f}",
                  f"KSh {s['net_profit']:,.0f}",
                  f"{s['completeness']:.0f}%", f"{vax_pct:.0f}%"],
    })
    st.dataframe(prev, hide_index=True, width='stretch')

    st.write("")
    section_label("Download")
    c1, c2, c3 = st.columns(3)
    with c1:
        st.download_button(
            "Bank dossier (HTML)",
            data=(f"<html><body><h1>KukuData Report — {label}</h1>"
                  f"{prev.to_html(index=False)}</body></html>"),
            file_name=f"KukuData_{cfg['type']}_report.html", mime="text/html")
    fl = s["logs"]
    csv_data = (fl[["date", "feed_bags", "mortality", "avg_weight_g", "notes"]].to_csv(index=False)
                if not fl.empty else "date,feed_bags,mortality,avg_weight_g,notes\n")
    with c2:
        st.download_button("Daily logs (CSV)", data=csv_data,
                           file_name=f"KukuData_{cfg['type']}_logs.csv", mime="text/csv")
    with c3:
        st.download_button("Vaccine records (CSV)",
                           data=db.build_vax_frame(flock_id, cfg["type"]).to_csv(index=False),
                           file_name=f"KukuData_{cfg['type']}_vaccines.csv", mime="text/csv")

    st.write("")
    callout("The dossier bundles headline metrics and compliance scores. The CSV files carry "
            "the full underlying records for auditors.", "info")


# -----------------------------------------------------------------------------
# Router
