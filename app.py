import streamlit as st
import pandas as pd
import requests
from datetime import date
from urllib.parse import quote
from google import genai

st.set_page_config(page_title="Nexora Leads — Nexora Suite", page_icon="💜", layout="wide")

st.markdown("""
    <style>
    .nexora-banner {
        background: linear-gradient(135deg, #260024 0%, #4E004B 55%, #6B0068 100%);
        padding: 22px 26px;
        border-radius: 16px;
        color: #FFFFFF;
        margin-bottom: 18px;
        box-shadow: 0 8px 24px rgba(78, 0, 75, 0.22);
    }
    .nexora-banner h2 {
        margin: 0 0 6px 0;
        font-size: 1.7rem;
    }
    .nexora-banner p {
        margin: 0;
        opacity: 0.92;
        font-size: 0.95rem;
    }
    .kpi-card {
        background: #FAF5FA;
        border: 1px solid #E5CCE4;
        border-left: 5px solid #4E004B;
        border-radius: 12px;
        padding: 14px 16px;
    }
    .kpi-label {
        font-size: 0.82rem;
        color: #5A3A58;
        font-weight: 600;
        margin-bottom: 4px;
    }
    .kpi-value {
        font-size: 1.5rem;
        font-weight: 800;
        color: #4E004B;
    }
    .stButton>button {
        background: linear-gradient(135deg, #4E004B 0%, #6B0068 100%);
        color: #FFFFFF;
        font-weight: 700;
        border-radius: 10px;
        border: none;
        padding: 0.55rem 1rem;
    }
    .nexora-footer {
        margin-top: 28px;
        padding: 14px 18px;
        border-top: 1px solid #E5CCE4;
        text-align: center;
        color: #5A3A58;
        font-size: 0.86rem;
    }
    </style>
""", unsafe_allow_html=True)

SINDH_CITIES = [
    "Nawabshah", "Hyderabad", "Karachi", "Sukkur", "Larkana",
    "Mirpurkhas", "Khairpur", "Jacobabad", "Shikarpur", "Dadu",
    "Tando Adam", "Tando Allahyar", "Sanghar", "Badin", "Thatta",
    "Umerkot", "Ghotki", "Kandhkot", "Jamshoro", "Moro"
]

OFFERS = [
    "Restaurant Ordering App",
    "Nexora Clinic System",
    "SmartStock Inventory & POS"
]

STATUS_OPTIONS = ["New", "Pitch Sent", "Replied", "Demo Booked", "Closed Won", "Not Interested"]
DAILY_LIMIT = 25

# Session state initialization
if "leads_df" not in st.session_state:
    st.session_state.leads_df = pd.DataFrame()
if "wa_count_date" not in st.session_state or st.session_state.wa_count_date != str(date.today()):
    st.session_state.wa_count_date = str(date.today())
    st.session_state.wa_sent_today = 0

def get_secret(key_name: str) -> str:
    try:
        return str(st.secrets.get(key_name, "")).strip()
    except Exception:
        return ""

def clean_pk_phone(raw: str) -> str:
    digits = "".join(c for c in str(raw or "") if c.isdigit())
    if digits.startswith("0092"):
        digits = digits[2:]
    if digits.startswith("03") and len(digits) == 11:
        digits = "92" + digits[1:]
    elif digits.startswith("3") and len(digits) == 10:
        digits = "92" + digits
    return digits if digits.startswith("923") and len(digits) == 12 else (digits or "N/A")

def fetch_places(serper_key: str, query_text: str) -> tuple[list, str | None]:
    try:
        resp = requests.post(
            "https://google.serper.dev/places",
            headers={"X-API-KEY": serper_key.strip(), "Content-Type": "application/json"},
            json={"q": query_text, "gl": "pk", "hl": "en"},
            timeout=20,
        )
        if resp.status_code in (401, 403):
            return [], "Serper.dev API key invalid ya unauthorized hai. Sidebar ya Secrets mein sahi key check karein."
        resp.raise_for_status()
        return resp.json().get("places", []), None
    except requests.RequestException as exc:
        return [], f"Serper API connection error: {exc}"

def fallback_pitch(name: str, city: str, offer: str, has_site: bool) -> str:
    if not has_site:
        return (
            f"Assalam-o-Alaikum {name} team! {city} mein aapka business Google Maps par dekha, "
            f"lekin abhi aapki apni website/system live nahi hai. Hum {offer} ka ready-to-use setup "
            f"de rahe hain jisse orders aur records aasan ho jate hain. Kya aap 2-minute free demo dekhna chahenge?"
        )
    return (
        f"Assalam-o-Alaikum {name} team! {city} mein aapke business ke liye humara {offer} "
        f"daily operations aur customer handling ko mazeed fast aur error-free banata hai. "
        f"Kya main aapko iska chota sa live demo link bhej doon?"
    )

def build_pitch(gemini_key: str, name: str, city: str, offer: str, has_site: bool) -> tuple[str, bool]:
    clean_key = gemini_key.strip()
    if not clean_key:
        return fallback_pitch(name, city, offer, has_site), False
    gap = "No Website" if not has_site else "Has Website"
    try:
        client = genai.Client(api_key=clean_key)
        prompt = (
            f"Write a short, polite B2B WhatsApp outreach message (under 55 words) in natural Roman Urdu + English "
            f"for '{name}' in {city}, Sindh. Product: {offer}. Online status: {gap}. "
            f"Start with 'Assalam-o-Alaikum', highlight saving time & reducing manual mistakes, and ask for a quick demo."
        )
        response = client.models.generate_content(model="gemini-2.5-flash", contents=prompt)
        text = (response.text or "").strip()
        if text:
            return text, True
        return fallback_pitch(name, city, offer, has_site), False
    except Exception:
        return fallback_pitch(name, city, offer, has_site), False

# Header Banner
st.markdown("""
    <div class="nexora-banner">
        <h2>💜 Nexora Leads • Nexora Suite (Sindh 20 Cities)</h2>
        <p>Automated B2B Lead Finder & Personalized WhatsApp Outreach • Safe Daily Limit: 25/day</p>
    </div>
""", unsafe_allow_html=True)

# Sidebar Configuration
default_serper = get_secret("SERPER_API_KEY")
default_gemini = get_secret("GEMINI_API_KEY")

with st.sidebar:
    st.subheader("🔑 API & Offer Settings")
    serper_key = st.text_input("Serper.dev API Key", value=default_serper, type="password")
    gemini_key = st.text_input("Gemini API Key (Optional)", value=default_gemini, type="password")
    offer = st.selectbox("Nexora Offer Preset", OFFERS)

    st.divider()
    st.subheader("📲 Daily Outreach Guardrail")
    remaining = max(0, DAILY_LIMIT - st.session_state.wa_sent_today)
    st.progress(min(1.0, st.session_state.wa_sent_today / DAILY_LIMIT))
    st.caption(f"Sent Today: **{st.session_state.wa_sent_today} / {DAILY_LIMIT}** • Remaining: **{remaining}**")

    c_a, c_b = st.columns(2)
    with c_a:
        if st.button("+1 Sent", use_container_width=True):
            st.session_state.wa_sent_today += 1
            st.rerun()
    with c_b:
        if st.button("Reset", use_container_width=True):
            st.session_state.wa_sent_today = 0
            st.rerun()

# Search Controls
col1, col2, col3, col4 = st.columns([2, 2, 1.3, 1.2])
with col1:
    city = st.selectbox("Sindh City", SINDH_CITIES)
with col2:
    keyword = st.text_input("Category / Keyword", value="restaurants", placeholder="e.g. restaurants, clinics, pharmacies")
with col3:
    only_no_site = st.checkbox("Only No-Website Leads", value=False)
with col4:
    st.write("")
    run = st.button("Scrape Leads", use_container_width=True)

if run:
    if not serper_key.strip():
        st.warning("Pehle left sidebar mein apni **Serper.dev API Key** daalein (ya Streamlit Secrets mein save karein).")
    else:
        with st.spinner(f"{city} mein '{keyword}' search ho raha hai..."):
            places, err = fetch_places(serper_key, f"{keyword} in {city}, Sindh, Pakistan")
        if err:
            st.error(err)
        elif not places:
            st.info("Is city aur keyword ke liye koi results nahi mile. Koi aur category try karein.")
        else:
            rows = []
            ai_used = False
            for p in places:
                phone = clean_pk_phone(p.get("phoneNumber", ""))
                has_site = bool(p.get("website"))
                if only_no_site and has_site:
                    continue
                pitch, used_gemini = build_pitch(gemini_key, p.get("title", "Business"), city, offer, has_site)
                ai_used = ai_used or used_gemini
                wa_url = f"https://wa.me/{phone}?text={quote(pitch)}" if phone.startswith("923") else ""
                rows.append({
                    "Business Name": p.get("title", ""),
                    "City": city,
                    "Phone": phone,
                    "Address": p.get("address", ""),
                    "Online Gap": "No Website" if not has_site else "Has Website",
                    "Status": "New",
                    "WhatsApp Link": wa_url,
                    "WhatsApp Pitch": pitch,
                    "Notes": "",
                })
            st.session_state.leads_df = pd.DataFrame(rows)
            if gemini_key.strip() and not ai_used:
                st.warning("Gemini API key par quota/error ki wajah se built-in Roman Urdu pitch template use ki gayi hai.")

# Dashboard Metrics & Editable Lead Table
df = st.session_state.leads_df
if not df.empty:
    total_leads = len(df)
    no_site_count = int((df["Online Gap"] == "No Website").sum())
    wa_ready_count = int(df["WhatsApp Link"].astype(str).str.startswith("https://wa.me/").sum())
    sent_count = int((df["Status"] != "New").sum())

    m1, m2, m3, m4 = st.columns(4)
    with m1:
        st.markdown(f'<div class="kpi-card"><div class="kpi-label">Total Leads Found</div><div class="kpi-value">{total_leads}</div></div>', unsafe_allow_html=True)
    with m2:
        st.markdown(f'<div class="kpi-card"><div class="kpi-label">No Website (Hot Leads)</div><div class="kpi-value">{no_site_count}</div></div>', unsafe_allow_html=True)
    with m3:
        st.markdown(f'<div class="kpi-card"><div class="kpi-label">Valid WhatsApp Numbers</div><div class="kpi-value">{wa_ready_count}</div></div>', unsafe_allow_html=True)
    with m4:
        st.markdown(f'<div class="kpi-card"><div class="kpi-label">Contacted / Updated</div><div class="kpi-value">{sent_count}</div></div>', unsafe_allow_html=True)

    st.write("")
    st.subheader("📋 Leads & Outreach Tracker")
    st.caption("WhatsApp Link par click karke chat kholein, aur Status / Notes yahin update karein.")

    edited_df = st.data_editor(
        df,
        use_container_width=True,
        hide_index=True,
        column_config={
            "WhatsApp Link": st.column_config.LinkColumn("WhatsApp Action", display_text="Open WhatsApp ↗"),
            "Status": st.column_config.SelectboxColumn("Status", options=STATUS_OPTIONS, required=True),
            "WhatsApp Pitch": st.column_config.TextColumn("WhatsApp Pitch", width="large"),
            "Notes": st.column_config.TextColumn("Notes", width="medium"),
        },
        disabled=["Business Name", "City", "Phone", "Address", "Online Gap", "WhatsApp Link"],
    )
    st.session_state.leads_df = edited_df

    st.download_button(
        label="⬇️ Export Leads CSV",
        data=edited_df.to_csv(index=False).encode("utf-8-sig"),
        file_name=f"nexora_leads_{city.lower()}_{date.today()}.csv",
        mime="text/csv",
    )
else:
    st.info("Upar se **Sindh City** aur **Category / Keyword** chunein aur **Scrape Leads** par click karein.")

st.markdown("""
    <div class="nexora-footer">
        <strong>Nexora Suite</strong> • Built for Sindh B2B Software Outreach • Safe Limit: Max 25 WhatsApp Messages/Day
    </div>
""", unsafe_allow_html=True)
