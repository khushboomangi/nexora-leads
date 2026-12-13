import streamlit as st
import pandas as pd
import requests
from urllib.parse import quote
from google import genai

st.set_page_config(page_title="Nexora Leads — Nexora Suite", page_icon="💜", layout="wide")

st.markdown("""
    <style>
    .nexora-banner {
        background: linear-gradient(135deg, #260024 0%, #4E004B 55%, #6B0068 100%);
        padding: 20px 24px;
        border-radius: 16px;
        color: #FFFFFF;
        margin-bottom: 18px;
    }
    .stButton>button {
        background: linear-gradient(135deg, #4E004B 0%, #6B0068 100%);
        color: #FFFFFF;
        font-weight: 700;
        border-radius: 10px;
        border: none;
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

def clean_pk_phone(raw: str) -> str:
    digits = "".join(c for c in str(raw or "") if c.isdigit())
    if digits.startswith("0092"):
        digits = digits[2:]
    if digits.startswith("03") and len(digits) == 11:
        digits = "92" + digits[1:]
    elif digits.startswith("3") and len(digits) == 10:
        digits = "92" + digits
    return digits or "N/A"

def fetch_places(serper_key: str, query_text: str) -> list:
    resp = requests.post(
        "https://google.serper.dev/places",
        headers={"X-API-KEY": serper_key, "Content-Type": "application/json"},
        json={"q": query_text, "gl": "pk", "hl": "en"},
        timeout=20,
    )
    resp.raise_for_status()
    return resp.json().get("places", [])

def build_pitch(gemini_key: str, name: str, city: str, offer: str, has_site: bool) -> str:
    gap = "No Website" if not has_site else "Has Website"
    if not gemini_key:
        return f"Assalam-o-Alaikum {name} team! {city} mein aapke liye {offer} ({gap}) ka free demo available hai."
    client = genai.Client(api_key=gemini_key)
    prompt = (
        f"Write a short WhatsApp outreach message (under 60 words) in Roman Urdu + English "
        f"for {name} in {city}, Sindh. Offer: {offer}. Online status: {gap}. "
        f"Start with Assalam-o-Alaikum and ask if they want a quick demo."
    )
    return client.models.generate_content(model="gemini-2.5-flash", contents=prompt).text.strip()

st.markdown("""
    <div class="nexora-banner">
        <h2>Nexora Leads • Nexora Suite (Sindh 20 Cities)</h2>
        <p>Safe daily WhatsApp limit: 25/day • Serper.dev Google Maps + Gemini AI</p>
    </div>
""", unsafe_allow_html=True)

with st.sidebar:
    serper_key = st.text_input("Serper.dev API Key", type="password")
    gemini_key = st.text_input("Gemini API Key", type="password")
    offer = st.selectbox("Nexora Offer Preset", OFFERS)

col1, col2, col3 = st.columns([2, 2, 1])
with col1:
    city = st.selectbox("Sindh City", SINDH_CITIES)
with col2:
    keyword = st.text_input("Category / Keyword", value="restaurants")
with col3:
    st.write("")
    run = st.button("Scrape Leads", use_container_width=True)

if run and serper_key:
    places = fetch_places(serper_key, f"{keyword} in {city}, Sindh, Pakistan")
    rows = []
    for p in places:
        phone = clean_pk_phone(p.get("phoneNumber", ""))
        has_site = bool(p.get("website"))
        pitch = build_pitch(gemini_key, p.get("title", "Business"), city, offer, has_site)
        wa_url = f"https://wa.me/{phone}?text={quote(pitch)}" if phone != "N/A" else ""
        rows.append({
            "Business Name": p.get("title", ""),
            "City": city,
            "Phone (923...)": phone,
            "Online Gap": "No Website" if not has_site else "Has Website",
            "WhatsApp Pitch": pitch,
            "WhatsApp Link": wa_url,
        })
    df = pd.DataFrame(rows)
    st.dataframe(df, use_container_width=True)
    st.download_button("Export CSV", df.to_csv(index=False).encode("utf-8-sig"), f"nexora_leads_{city.lower()}.csv", "text/csv")