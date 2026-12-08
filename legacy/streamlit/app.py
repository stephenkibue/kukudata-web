"""
KukuData — the farmer app.

Farmers sign in here and see only their own flocks. There is deliberately no
staff or operator login on this screen: that lives in operator_app.py, run
separately. Keeping them apart means a farmer never sees controls that aren't
theirs, and the operator console can grow admin features without cluttering
the farmer experience.

Run with:
    streamlit run app.py

Requires .streamlit/secrets.toml — copy .streamlit/secrets.toml.example and
fill in your own values (never commit the real secrets.toml).
"""

from datetime import datetime

import streamlit as st

import db
import ui

PAGES = ["Flocks", "Dashboard", "Profit", "FCR calculator", "Vaccination", "Bank report"]

ui.setup_page("KukuData")

# ---------------------------------------------------------------------------
# Sign-in screen
#
# The illustrated dawn scene runs only here. Every working screen past this
# point stays on a plain background: a farmer logging mortality needs the
# numbers legible in bright sun, and a background image fights that.
# ---------------------------------------------------------------------------
LOGIN_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,500;9..144,600;9..144,700&family=Outfit:wght@400;500;600;700&display=swap');

section[data-testid="stSidebar"] { display: none; }
[data-testid="stAppViewContainer"] > .main .block-container {
    padding-top: 0 !important; padding-bottom: 0 !important;
    max-width: 100% !important;
}
[data-testid="stAppViewContainer"] { background: #FFFDF8; }

.kd-scene { position: relative; line-height: 0; margin: -1rem -1rem 0; }
.kd-scene svg { width: 100%; height: auto; display: block; }
.kd-brand {
    position: absolute; top: 16px; left: 22px;
    display: flex; align-items: center; gap: 10px; z-index: 3;
}
.kd-mark {
    width: 34px; height: 34px; border-radius: 11px;
    background: rgba(255,253,248,.93); display: grid; place-items: center;
    box-shadow: 0 2px 10px rgba(35,26,18,.18);
}
.kd-word {
    font-family: 'Fraunces', Georgia, serif; font-weight: 700; font-size: 19px;
    color: #fff; text-shadow: 0 1px 8px rgba(35,26,18,.4);
}
.kd-panel {
    margin: -30px auto 18px; max-width: 440px;
    background: #FFFDF8; border-radius: 26px 26px 0 0;
    padding: 26px 4px 4px; position: relative; z-index: 4;
}
.kd-h1 {
    font-family: 'Fraunces', Georgia, serif; font-weight: 600;
    font-size: 30px; line-height: 1.15; letter-spacing: -.015em;
    color: #231A12; margin: 0 0 6px;
}
.kd-sub { color: #6B5949; font-size: 15px; margin: 0; font-family: 'Outfit', sans-serif; }

[data-testid="stTextInput"] label {
    font-family: 'Outfit', sans-serif !important; font-size: 13.5px !important;
    font-weight: 600 !important; color: #6B5949 !important;
}
[data-testid="stTextInput"] input {
    font-family: 'Outfit', sans-serif; font-size: 16.5px;
    background: #FBF6EC; border: 1.5px solid #E8DCC9; border-radius: 14px;
    padding: 14px 16px; color: #231A12;
}
[data-testid="stTextInput"] input:focus {
    background: #FFFDF8; border-color: #C9502E;
    box-shadow: 0 0 0 4px rgba(201,80,46,.13);
}
.stButton > button {
    font-family: 'Outfit', sans-serif; font-size: 16.5px; font-weight: 700;
    color: #fff; background: #C9502E; border: 0; border-radius: 15px;
    padding: 14px; width: 100%; box-shadow: 0 3px 0 #A63E20;
    transition: transform .1s, box-shadow .1s, background .15s;
}
.stButton > button:hover { background: #A63E20; color: #fff; }
.stButton > button:active { transform: translateY(3px); box-shadow: 0 0 0 #A63E20; }
.kd-foot {
    text-align: center; font-family: 'Outfit', sans-serif; font-size: 14px;
    color: #6B5949; margin: 16px 0 6px;
}
@media (prefers-reduced-motion: reduce) { * { transition: none !important; } }
</style>
"""

SCENE_SVG = """
<div class="kd-scene">
  <div class="kd-brand">
    <div class="kd-mark">
      <svg width="21" height="21" viewBox="0 0 200 200" aria-hidden="true">
        <rect x="38" y="120" width="12" height="18" rx="4" fill="#E8A15C"/>
        <rect x="53" y="104" width="12" height="34" rx="4" fill="#E8A15C"/>
        <rect x="68" y="86" width="12" height="52" rx="4" fill="#E8A15C"/>
        <ellipse cx="98" cy="118" rx="44" ry="35" fill="#231A12"/>
        <circle cx="146" cy="90" r="21" fill="#231A12"/>
        <circle cx="133" cy="68" r="6.5" fill="#C9502E"/>
        <circle cx="144" cy="63" r="7.5" fill="#C9502E"/>
        <circle cx="155" cy="68" r="6.5" fill="#C9502E"/>
        <polygon points="165,87 180,91 165,98" fill="#E8A15C"/>
      </svg>
    </div>
    <span class="kd-word">KukuData</span>
  </div>

  <svg viewBox="0 0 900 300" preserveAspectRatio="xMidYMax slice" role="img"
       aria-label="Dawn over a poultry farm: hens and chicks feeding outside an open chicken house">
    <defs>
      <linearGradient id="kdsky" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" stop-color="#8FBFD9"/>
        <stop offset="58%" stop-color="#F2C879"/>
        <stop offset="100%" stop-color="#E8A15C"/>
      </linearGradient>
      <radialGradient id="kdsun" cx="50%" cy="50%">
        <stop offset="0%" stop-color="#FFF3D4" stop-opacity=".95"/>
        <stop offset="100%" stop-color="#FFF3D4" stop-opacity="0"/>
      </radialGradient>
    </defs>
    <rect width="900" height="300" fill="url(#kdsky)"/>
    <circle cx="700" cy="160" r="115" fill="url(#kdsun)"/>
    <circle cx="700" cy="164" r="32" fill="#FFF0CE"/>
    <path d="M0 182 Q120 144 250 176 T520 170 T760 180 T900 164 L900 300 L0 300Z" fill="#7FA36B" opacity=".55"/>
    <path d="M0 202 Q170 172 330 200 T650 194 T900 204 L900 300 L0 300Z" fill="#5E8A55" opacity=".7"/>
    <path d="M0 222 Q220 210 460 220 T900 216 L900 300 L0 300Z" fill="#B5764A"/>
    <path d="M0 244 Q240 234 470 242 T900 238 L900 300 L0 300Z" fill="#8A5636" opacity=".55"/>
    <g>
      <rect x="52" y="154" width="150" height="74" rx="5" fill="#F0E2CC"/>
      <path d="M40 156 L127 114 L214 156 Z" fill="#9C4B34"/>
      <rect x="86" y="182" width="34" height="46" rx="3" fill="#5E4632"/>
      <rect x="146" y="178" width="30" height="26" rx="3" fill="#C7B79E"/>
      <line x1="161" y1="178" x2="161" y2="204" stroke="#8A7A62" stroke-width="2"/>
      <line x1="146" y1="191" x2="176" y2="191" stroke="#8A7A62" stroke-width="2"/>
    </g>
    <g transform="translate(322,232)">
      <rect x="0" y="0" width="86" height="9" rx="4" fill="#8A6A4A"/>
      <rect x="6" y="-5" width="74" height="6" rx="3" fill="#D9B77C"/>
    </g>
    <g fill="#6B4128" opacity=".22">
      <ellipse cx="596" cy="278" rx="42" ry="7"/>
      <ellipse cx="448" cy="274" rx="32" ry="5.5"/>
      <ellipse cx="266" cy="270" rx="15" ry="3.5"/>
      <ellipse cx="304" cy="274" rx="14" ry="3.2"/>
      <ellipse cx="208" cy="276" rx="14" ry="3.2"/>
    </g>
    <g transform="translate(548,182)">
      <ellipse cx="46" cy="44" rx="44" ry="33" fill="#FBF3E4"/>
      <ellipse cx="14" cy="40" rx="20" ry="15" fill="#EFE0C9"/>
      <circle cx="88" cy="22" r="19" fill="#FBF3E4"/>
      <circle cx="77" cy="3" r="6" fill="#C9502E"/>
      <circle cx="87" cy="-1" r="7" fill="#C9502E"/>
      <circle cx="97" cy="3" r="6" fill="#C9502E"/>
      <polygon points="105,20 120,24 105,30" fill="#E8A15C"/>
      <path d="M92 36 q3 10 -3 12 q-6 -3 -3 -12Z" fill="#C9502E"/>
      <circle cx="93" cy="18" r="2.6" fill="#231A12"/>
      <path d="M38 72 l-3 16 M35 88 l-8 7 M35 88 l7 7" stroke="#8A5636" stroke-width="4.5"
            stroke-linecap="round" stroke-linejoin="round" fill="none"/>
      <path d="M60 72 l3 16 M63 88 l-7 7 M63 88 l8 7" stroke="#8A5636" stroke-width="4.5"
            stroke-linecap="round" stroke-linejoin="round" fill="none"/>
    </g>
    <g transform="translate(410,200)">
      <ellipse cx="34" cy="34" rx="33" ry="25" fill="#E7C79A"/>
      <circle cx="64" cy="42" r="14" fill="#E7C79A"/>
      <circle cx="57" cy="29" r="4.5" fill="#C9502E"/>
      <circle cx="65" cy="26" r="5" fill="#C9502E"/>
      <polygon points="76,44 87,48 76,52" fill="#E8A15C"/>
      <circle cx="69" cy="40" r="2" fill="#231A12"/>
      <path d="M28 55 l-2 11 M26 66 l-6 5 M26 66 l5 5" stroke="#8A5636" stroke-width="3.5"
            stroke-linecap="round" stroke-linejoin="round" fill="none"/>
      <path d="M44 55 l2 11 M46 66 l-5 5 M46 66 l6 5" stroke="#8A5636" stroke-width="3.5"
            stroke-linecap="round" stroke-linejoin="round" fill="none"/>
    </g>
    <g transform="translate(252,248)">
      <ellipse cx="12" cy="10" rx="12" ry="9.5" fill="#F5D77E"/>
      <circle cx="24" cy="4" r="7" fill="#F5D77E"/>
      <polygon points="30,3 36,5 30,7.5" fill="#D98B3F"/>
      <circle cx="26" cy="2.5" r="1.4" fill="#231A12"/>
      <path d="M9 19 l-1 6 M17 19 l1 6" stroke="#D98B3F" stroke-width="2.2" stroke-linecap="round"/>
    </g>
    <g transform="translate(292,254)">
      <ellipse cx="11" cy="9" rx="11" ry="8.5" fill="#F5D77E"/>
      <circle cx="21" cy="3" r="6.4" fill="#F5D77E"/>
      <polygon points="27,2 32,4 27,6" fill="#D98B3F"/>
      <circle cx="23" cy="1.6" r="1.3" fill="#231A12"/>
      <path d="M8 17 l-1 5 M15 17 l1 5" stroke="#D98B3F" stroke-width="2" stroke-linecap="round"/>
    </g>
    <g transform="translate(198,256)">
      <ellipse cx="11" cy="9" rx="11" ry="8.5" fill="#EFCB6A"/>
      <circle cx="1" cy="3" r="6.4" fill="#EFCB6A"/>
      <polygon points="-5,2 -10,4 -5,6" fill="#D98B3F"/>
      <circle cx="-1" cy="1.6" r="1.3" fill="#231A12"/>
      <path d="M8 17 l-1 5 M15 17 l1 5" stroke="#D98B3F" stroke-width="2" stroke-linecap="round"/>
    </g>
    <g fill="#D9B77C" opacity=".9">
      <circle cx="336" cy="258" r="2.2"/><circle cx="352" cy="264" r="2"/>
      <circle cx="368" cy="256" r="2.3"/><circle cx="384" cy="263" r="2"/>
      <circle cx="318" cy="265" r="2"/>
    </g>
  </svg>
</div>
"""


def greeting() -> str:
    """Greet by the actual time of day — small, but it makes the app feel like
    it knows when you're up, rather than saying the same words at 5am and 8pm."""
    h = datetime.now().hour
    if h < 12:
        return "Good morning."
    if h < 17:
        return "Good afternoon."
    return "Good evening."


def render_login():
    st.markdown(LOGIN_CSS, unsafe_allow_html=True)
    st.markdown(SCENE_SVG, unsafe_allow_html=True)

    _, mid, _ = st.columns([1, 2.4, 1])
    with mid:
        creating = st.session_state.get("_creating_account", False)

        if not creating:
            st.markdown(f'<div class="kd-panel"><div class="kd-h1">{greeting()}</div>'
                        '<div class="kd-sub">Sign in to check on your birds.</div></div>',
                        unsafe_allow_html=True)
            ident = st.text_input("Phone number or email", placeholder="0712 345 678",
                                  key="li_id")
            pwd = st.text_input("Password", type="password", key="li_pw")
            if st.button("Sign in", key="li_go"):
                if not ident.strip() or not pwd:
                    st.warning("Enter both your phone number and your password.")
                else:
                    try:
                        st.session_state["farmer_user_id"] = db.farmer_sign_in(ident, pwd)
                        st.session_state["mode"] = "farmer"
                        st.rerun()
                    except Exception:
                        # Deliberately vague — saying which half was wrong would
                        # let someone probe for which accounts exist.
                        st.error("Those details didn't match an account. "
                                 "Check them, or create an account below.")
            st.markdown('<div class="kd-foot">First time here?</div>', unsafe_allow_html=True)
            if st.button("Create an account", key="li_new"):
                st.session_state["_creating_account"] = True
                st.rerun()

        else:
            st.markdown('<div class="kd-panel"><div class="kd-h1">Let\'s get started.</div>'
                        '<div class="kd-sub">A few details and your flock is set up.</div></div>',
                        unsafe_allow_html=True)
            name = st.text_input("Your name", key="su_name")
            ident = st.text_input("Phone number or email", placeholder="0712 345 678",
                                  key="su_id")
            pwd = st.text_input("Choose a password", type="password", key="su_pw")
            pwd2 = st.text_input("Type it again", type="password", key="su_pw2")
            if st.button("Create account", key="su_go"):
                if not name.strip():
                    st.warning("Enter your name.")
                elif not ident.strip():
                    st.warning("Enter a phone number or email.")
                elif len(pwd) < 6:
                    st.warning("Use at least 6 characters for your password.")
                elif pwd != pwd2:
                    st.warning("The two passwords don't match.")
                else:
                    try:
                        st.session_state["farmer_user_id"] = db.farmer_sign_up(
                            ident, pwd, name.strip())
                        st.session_state["mode"] = "farmer"
                        st.rerun()
                    except Exception as e:
                        st.error(f"Couldn't create the account: {e}")
            st.markdown('<div class="kd-foot">Already have one?</div>', unsafe_allow_html=True)
            if st.button("Back to sign in", key="su_back"):
                st.session_state["_creating_account"] = False
                st.rerun()


# ---------------------------------------------------------------------------
# Router
# ---------------------------------------------------------------------------
if "_pending_active_flock" in st.session_state:
    st.session_state["active_flock"] = st.session_state.pop("_pending_active_flock")
if "_pending_nav_page" in st.session_state:
    st.session_state["nav_page"] = st.session_state.pop("_pending_nav_page")

if st.session_state.get("mode") != "farmer":
    render_login()
    st.stop()

flocks_df = db.load_flocks_df()
flock_labels = {row["id"]: f"{row['name']} ({row['breed_type']})"
                for _, row in flocks_df.iterrows()}

# Practice mode is on for a farmer who hasn't added a flock yet. Say so
# plainly and repeatedly — entries here are lost on refresh, and someone who
# spends ten minutes typing and then loses it would fairly conclude the app
# is broken. Better to set the expectation up front.
PRACTICE_CSS = """
<style>
.kd-practice {
    background: #FBF3DD; border: 1px solid #E8C879; border-left: 4px solid #E8A400;
    border-radius: 12px; padding: 11px 16px; margin-bottom: 16px;
    font-family: 'Hanken Grotesk', system-ui, sans-serif; font-size: 13.5px;
    color: #6B5000; line-height: 1.5;
}
.kd-practice b { color: #4A3800; }
</style>
"""
if db.demo_active():
    st.markdown(PRACTICE_CSS, unsafe_allow_html=True)
    st.markdown(
        '<div class="kd-practice"><b>Practice mode.</b> These are example flocks so '
        'you can try everything out. Anything you enter here is <b>not saved</b> — '
        'it disappears when you refresh. Add your own flock below when you\'re ready '
        'to start tracking for real.</div>',
        unsafe_allow_html=True)

with st.sidebar:
    st.markdown(
        '<div class="brand"><div class="brand__mark">🐔</div>'
        '<div><div class="brand__name">KukuData</div>'
        '<div class="brand__tag">My flock</div></div></div>',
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
        st.markdown('<div class="rail-note">No flocks yet — add one on the Flocks page.</div>',
                    unsafe_allow_html=True)

    st.markdown('<div class="rail-label">Navigate</div>', unsafe_allow_html=True)
    # FCR only applies to meat birds, so it isn't offered for laying flocks.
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
    if selected_flock:
        _fp = db.get_flock(selected_flock)["feed_price_per_bag"]
        st.markdown(f'<div class="rail-note">Feed for this batch: <b>KSh {_fp:,.0f} / 50 kg</b>. '
                    'Change it on the Profit page.</div>', unsafe_allow_html=True)
    # Somewhere to change a password after an operator has reset it — without
    # this, a farmer given a temporary password would be stuck with it.
    with st.expander("Change my password"):
        np1 = st.text_input("New password", type="password", key="np1")
        np2 = st.text_input("Type it again", type="password", key="np2")
        if st.button("Save new password"):
            if len(np1) < 6:
                st.warning("Use at least 6 characters.")
            elif np1 != np2:
                st.warning("The two don't match.")
            else:
                try:
                    db.change_own_password(np1)
                    st.success("Password changed.")
                except Exception as e:
                    st.error(f"Couldn't change it: {e}")

    if st.button("Log out"):
        for key in ["mode", "farmer_user_id", "_farmer_client", "_creating_account",
                    "active_flock", "nav_page", "_demo", "_real_flock_count"]:
            st.session_state.pop(key, None)
        st.rerun()

if active_page == "Flocks":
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

st.markdown('<div class="kuku-footer"><b>KukuData</b> · every bird, every day, tracked.</div>',
            unsafe_allow_html=True)
