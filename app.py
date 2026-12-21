import re
import sqlite3
from datetime import date, datetime
from urllib.parse import quote, urlparse

import pandas as pd
import requests
import streamlit as st
from google import genai

st.set_page_config(page_title="Nexora Leads — Bento CRM", page_icon="💜", layout="wide")

DB_PATH = "nexora_leads.db"

# ---------------- COMPACT DARK-GLASS SAAS CSS (NO SIDEBAR) ----------------
st.markdown("""
<style>
    [data-testid="stSidebar"] { display: none; }
    [data-testid="collapsedControl"] { display: none; }
    .stApp {
        background: radial-gradient(circle at 12% 0%, #2B062A 0%, #140915 42%, #0D0B10 100%);
        color: #F5EEF8;
    }
    .block-container {
        padding-top: 1.15rem;
        padding-bottom: 2.5rem;
        max-width: 1380px;
    }
    .glass-bento {
        background: linear-gradient(145deg, rgba(78, 0, 75, 0.42), rgba(24, 14, 28, 0.85));
        backdrop-filter: blur(14px);
        border: 1px solid rgba(216, 140, 214, 0.22);
        border-radius: 22px;
        padding: 20px 24px;
        margin-bottom: 14px;
        box-shadow: 0 18px 40px rgba(0, 0, 0, 0.45);
    }
    .bento-title {
        font-size: 1.65rem;
        font-weight: 800;
        margin: 0;
        letter-spacing: -0.3px;
        color: #FFFFFF;
    }
    .bento-sub {
        color: #D8B8D8;
        font-size: 0.86rem;
        margin: 3px 0 0 0;
    }
    .pill-live {
        display: inline-flex;
        align-items: center;
        gap: 6px;
        padding: 4px 12px;
        border-radius: 999px;
        font-size: 0.74rem;
        font-weight: 700;
        background: rgba(16, 185, 129, 0.16);
        border: 1px solid rgba(52, 211, 153, 0.45);
        color: #A7F3D0;
    }
    .stat-tile {
        background: rgba(255, 255, 255, 0.05);
        border: 1px solid rgba(255, 255, 255, 0.11);
        border-radius: 16px;
        padding: 13px 16px;
    }
    .stat-label { font-size: 0.74rem; color: #C9A9C9; font-weight: 600; text-transform: uppercase; letter-spacing: 0.4px; }
    .stat-val { font-size: 1.55rem; font-weight: 800; color: #FFFFFF; line-height: 1.15; margin: 4px 0 2px 0; }
    .stat-hint { font-size: 0.72rem; color: #9F82A1; }
    .wa-track {
        width: 100%;
        height: 8px;
        border-radius: 999px;
        background: rgba(255, 255, 255, 0.1);
        overflow: hidden;
        margin-top: 8px;
    }
    .wa-fill {
        height: 100%;
        border-radius: 999px;
        background: linear-gradient(90deg, #C026D3, #34D399);
    }
    .offer-bar {
        background: rgba(78, 0, 75, 0.25);
        border: 1px solid rgba(216, 140, 214, 0.22);
        border-radius: 14px;
        padding: 10px 16px;
        margin: 8px 0 14px 0;
        display: flex;
        justify-content: space-between;
        align-items: center;
        flex-wrap: wrap;
        gap: 10px;
        font-size: 0.85rem;
        color: #F3D9F2;
    }
    .lead-card {
        background: rgba(26, 17, 31, 0.88);
        border: 1px solid rgba(255, 255, 255, 0.1);
        border-radius: 16px;
        padding: 14px 18px;
        margin-bottom: 10px;
        transition: border-color 0.15s ease;
    }
    .lead-card:hover { border-color: rgba(217, 70, 239, 0.55); }
    .chip {
        display: inline-block;
        padding: 3px 9px;
        border-radius: 999px;
        font-size: 0.72rem;
        font-weight: 700;
        margin-right: 5px;
    }
    .chip-cat { background: rgba(168, 85, 247, 0.2); color: #E9D5FF; border: 1px solid rgba(192, 132, 252, 0.35); }
    .chip-hot { background: rgba(245, 158, 11, 0.18); color: #FDE68A; border: 1px solid rgba(251, 191, 36, 0.35); }
    .chip-web { background: rgba(14, 165, 233, 0.18); color: #BAE6FD; border: 1px solid rgba(56, 189, 248, 0.35); }
    .chip-ph  { background: rgba(16, 185, 129, 0.16); color: #A7F3D0; border: 1px solid rgba(52, 211, 153, 0.32); }
    .chip-ll  { background: rgba(148, 163, 184, 0.16); color: #CBD5E1; border: 1px solid rgba(148, 163, 184, 0.3); }
    .meta-line { font-size: 0.78rem; color: #B49AB6; margin-top: 4px; }
    .meta-line a { color: #E879F9; text-decoration: none; font-weight: 600; }
    .stButton>button {
        background: linear-gradient(135deg, #6B0F68 0%, #93188E 100%);
        color: #FFFFFF;
        border: 1px solid rgba(255, 255, 255, 0.14);
        border-radius: 11px;
        font-weight: 700;
    }
    .stButton>button:hover {
        background: linear-gradient(135deg, #8E1B8A 0%, #B829B2 100%);
        color: #FFFFFF;
    }
    div[data-testid="stTextInput"] input,
    div[data-testid="stSelectbox"] > div > div,
    div[data-testid="stDateInput"] input,
    div[data-testid="stTextArea"] textarea {
        background-color: rgba(255, 255, 255, 0.06) !important;
        color: #FFFFFF !important;
        border-color: rgba(255, 255, 255, 0.16) !important;
        border-radius: 10px !important;
    }
    .saas-foot {
        text-align: center;
        color: #8E7390;
        font-size: 0.8rem;
        margin-top: 24px;
        padding-top: 14px;
        border-top: 1px solid rgba(255, 255, 255, 0.09);
    }
</style>
""", unsafe_allow_html=True)

# ---------------- CONSTANTS ----------------
SINDH_CITIES = [
    "Nawabshah", "Hyderabad", "Karachi", "Sukkur", "Larkana",
    "Mirpurkhas", "Khairpur", "Jacobabad", "Shikarpur", "Dadu",
    "Tando Adam", "Tando Allahyar", "Sanghar", "Badin", "Thatta",
    "Umerkot", "Ghotki", "Kandhkot", "Jamshoro", "Moro"
]

CATEGORY_CONFIG = {
    "Restaurant": {
        "keyword": "restaurants",
        "offer": "Restaurant Ordering App",
        "desc": "Branded online ordering + WhatsApp alerts with zero commission.",
    },
    "Bakery & Cafe": {
        "keyword": "bakery cafe",
        "offer": "Bakery Pre-Order Suite",
        "desc": "Custom cake bookings, daily menu & pre-order slots.",
    },
    "Clinic": {
        "keyword": "private clinics",
        "offer": "Nexora Clinic System",
        "desc": "12-hr slots, live token queue, reports & instant PDF Rx.",
    },
    "Pharmacy / Mart": {
        "keyword": "pharmacy medical store",
        "offer": "SmartStock Inventory & POS",
        "desc": "Fast billing, expiry alerts & daily profit tracking.",
    },
}

CATEGORIES = list(CATEGORY_CONFIG.keys())
STATUS_OPTIONS = ["New", "Pitch Sent", "Replied", "Demo Booked", "Closed / Won", "Not Interested"]

BLOCKED_DOMAINS = (
    "facebook.com", "fb.com", "fb.watch", "instagram.com", "foodpanda.pk",
    "foodpanda.com", "tiktok.com", "wa.me", "whatsapp.com", "youtube.com",
    "youtu.be", "linkedin.com", "twitter.com", "x.com", "linktr.ee",
    "bit.ly", "tinyurl.com", "google.com", "maps.google.com", "goo.gl",
    "yelp.com", "tripadvisor.com", "zomato.com", "daraz.pk", "olx.com.pk",
    "justdial.com", "hamariweb.com", "pakbiz.com", "lookup.pk"
)

STOP_WORDS = {
    "restaurant", "restaurants", "hotel", "cafe", "bakery", "bakers", "baker",
    "sweets", "sweet", "cake", "cakes", "custom", "clinic", "hospital",
    "pharmacy", "medical", "store", "mart", "center", "centre", "food", "foods",
    "nawabshah", "hyderabad", "karachi", "sukkur", "larkana", "sindh", "pakistan",
    "zero", "point", "vip", "road", "main", "branch", "the", "and", "of", "by", "new"
}

DAILY_LIMIT = 25

# ---------------- SQLITE DATABASE ----------------
def get_conn():
    return sqlite3.connect(DB_PATH, check_same_thread=False)

def init_db():
    with get_conn() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS leads (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                city TEXT NOT NULL,
                category TEXT NOT NULL,
                phone TEXT DEFAULT 'Not Listed',
                domain TEXT DEFAULT '',
                gap TEXT DEFAULT '🔥 No Website',
                status TEXT DEFAULT 'New',
                note TEXT DEFAULT '',
                pitch TEXT DEFAULT '',
                rating REAL,
                reviews INTEGER,
                maps_url TEXT DEFAULT '',
                follow_up TEXT DEFAULT ''
            )
        """)
        conn.execute("CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, val TEXT)")
        if conn.execute("SELECT COUNT(*) FROM leads").fetchone()[0] == 0:
            seed_rows = [
                (
                    "Mohsin Medicare Center Nawabshah", "Nawabshah", "Clinic",
                    "923173611146", "", "🔥 No Website", "New", "Seed lead",
                    fallback_pitch("Mohsin Medicare Center", "Nawabshah", "Clinic", False),
                    4.4, 85, "https://www.google.com/maps/search/?api=1&query=Mohsin+Medicare+Center+Nawabshah", ""
                ),
                (
                    "Zaiqa Biryani & BBQ House", "Nawabshah", "Restaurant",
                    "923013815237", "", "🔥 No Website", "Pitch Sent", "Sakrand Road branch",
                    fallback_pitch("Zaiqa Biryani & BBQ House", "Nawabshah", "Restaurant", False),
                    4.2, 64, "https://www.google.com/maps/search/?api=1&query=Zaiqa+Biryani+Nawabshah", str(date.today())
                ),
            ]
            conn.executemany("""
                INSERT INTO leads (name, city, category, phone, domain, gap, status, note, pitch, rating, reviews, maps_url, follow_up)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, seed_rows)
        conn.commit()

def get_meta(key: str, default: str = "") -> str:
    with get_conn() as conn:
        row = conn.execute("SELECT val FROM meta WHERE key = ?", (key,)).fetchone()
        return row[0] if row else default

def set_meta(key: str, val: str):
    with get_conn() as conn:
        conn.execute("INSERT OR REPLACE INTO meta (key, val) VALUES (?, ?)", (key, str(val)))
        conn.commit()

def get_wa_today() -> int:
    today_s = str(date.today())
    if get_meta("wa_date") != today_s:
        set_meta("wa_date", today_s)
        set_meta("wa_sent_today", "0")
        return 0
    try:
        return int(get_meta("wa_sent_today", "0"))
    except ValueError:
        return 0

def set_wa_today(count: int):
    set_meta("wa_date", str(date.today()))
    set_meta("wa_sent_today", str(max(0, count)))

def fetch_all_leads() -> list[dict]:
    with get_conn() as conn:
        conn.row_factory = sqlite3.Row
        return [dict(r) for r in conn.execute("SELECT * FROM leads ORDER BY id DESC").fetchall()]

def insert_lead(row: dict):
    with get_conn() as conn:
        conn.execute("""
            INSERT INTO leads (name, city, category, phone, domain, gap, status, note, pitch, rating, reviews, maps_url, follow_up)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            row["name"], row["city"], row["category"], row.get("phone", "Not Listed"),
            row.get("domain", ""), row.get("gap", "🔥 No Website"), row.get("status", "New"),
            row.get("note", ""), row.get("pitch", ""), row.get("rating"), row.get("reviews"),
            row.get("maps_url", ""), row.get("follow_up", "")
        ))
        conn.commit()

def update_lead_field(lead_id: int, field: str, value):
    allowed = {"phone", "domain", "gap", "status", "note", "pitch", "follow_up", "category"}
    if field not in allowed:
        return
    with get_conn() as conn:
        conn.execute(f"UPDATE leads SET {field} = ? WHERE id = ?", (value, lead_id))
        conn.commit()

def clear_all_leads():
    with get_conn() as conn:
        conn.execute("DELETE FROM leads")
        conn.commit()

# ---------------- HELPERS ----------------
def get_secret(name: str) -> str:
    try:
        return str(st.secrets.get(name, "")).strip()
    except Exception:
        return ""

def clean_pk_phone(raw: str) -> str:
    digits = "".join(c for c in str(raw or "") if c.isdigit())
    if not digits:
        return "Not Listed"
    if digits.startswith("0092"):
        digits = digits[2:]
    if digits.startswith("03") and len(digits) == 11:
        return "92" + digits[1:]
    if digits.startswith("3") and len(digits) == 10:
        return "92" + digits
    if digits.startswith("923") and len(digits) == 12:
        return digits
    if digits.startswith("0") and 9 <= len(digits) <= 11:
        return digits
    if digits.startswith("92") and 10 <= len(digits) <= 12:
        return "0" + digits[2:]
    return "Not Listed"

def is_whatsapp_mobile(phone: str) -> bool:
    return bool(phone and phone.startswith("923") and len(phone) == 12 and phone.isdigit())

def find_phone_in_text(text: str) -> str:
    mob = re.search(r"(?:\+?92|0092|0)?\s*3\d{2}[-\s]?\d{7}", text or "")
    if mob:
        res = clean_pk_phone(mob.group(0))
        if is_whatsapp_mobile(res):
            return res
    land = re.search(r"\b0\d{2,3}[-\s]?\d{6,8}\b", text or "")
    if land:
        return clean_pk_phone(land.group(0))
    return "Not Listed"

def extract_clean_domain(url: str) -> str:
    raw = str(url or "").strip()
    if not raw:
        return ""
    if not raw.startswith(("http://", "https://")):
        raw = "https://" + raw
    try:
        host = (urlparse(raw).netloc or "").lower().strip()
        if host.startswith("www."):
            host = host[4:]
        if not host or "." not in host:
            return ""
        if any(host == dom or host.endswith("." + dom) for dom in BLOCKED_DOMAINS):
            return ""
        return host
    except Exception:
        return ""

def brand_keywords(title: str) -> list[str]:
    return [w for w in re.findall(r"[a-z0-9]+", str(title or "").lower()) if w not in STOP_WORDS and len(w) >= 2]

def domain_matches_brand(domain: str, title: str) -> bool:
    if not domain or not title:
        return False
    clean_dom = re.sub(r"[^a-z0-9]", "", domain.split(".")[0].lower())
    words = brand_keywords(title)
    return bool(words) and any(w in clean_dom for w in words)

def fallback_pitch(name: str, city: str, category: str, has_site: bool) -> str:
    if category == "Bakery & Cafe":
        if not has_site:
            return (
                f"Assalam-o-Alaikum {name} team! {city} mein aapki bakery dekhi — abhi apni pre-order website live nahi hai. "
                f"Humara Bakery Suite custom cake orders aur daily menu ko WhatsApp par manage karta hai. 2-min demo bhej doon?"
            )
        return f"Assalam-o-Alaikum {name} team! {city} mein custom cake orders aur daily pre-bookings fast karne ke liye demo link bhej doon?"
    offer = CATEGORY_CONFIG.get(category, CATEGORY_CONFIG["Restaurant"])["offer"]
    if not has_site:
        return (
            f"Assalam-o-Alaikum {name} team! {city} mein aapka business Google Maps par dekha — "
            f"humara {offer} orders/records fast aur error-free banata hai. 2-minute free demo dekhna chahenge?"
        )
    return f"Assalam-o-Alaikum {name} team! {city} mein aapke liye humara {offer} staff ka time bachata hai. Live demo link bhej doon?"

def generate_ai_pitch(gemini_key: str, name: str, city: str, category: str, gap: str) -> str:
    key = gemini_key.strip()
    has_site = "Has Website" in gap
    if not key:
        return fallback_pitch(name, city, category, has_site)
    offer = CATEGORY_CONFIG.get(category, CATEGORY_CONFIG["Restaurant"])["offer"]
    hint = "Mention custom cake orders & pre-order website." if category == "Bakery & Cafe" else "Mention saving time and reducing manual errors."
    try:
        client = genai.Client(api_key=key)
        prompt = (
            f"Write a short B2B WhatsApp pitch (under 55 words) in natural Roman Urdu + English for '{name}' ({category}) "
            f"in {city}, Sindh. Product: {offer}. Status: {gap}. Start with 'Assalam-o-Alaikum', {hint} Ask for a quick demo."
        )
        res = client.models.generate_content(model="gemini-2.5-flash", contents=prompt)
        return (res.text or "").strip() or fallback_pitch(name, city, category, has_site)
    except Exception:
        return fallback_pitch(name, city, category, has_site)

def fetch_serper_places(serper_key: str, query_text: str) -> tuple[list, str | None]:
    try:
        resp = requests.post(
            "https://google.serper.dev/places",
            headers={"X-API-KEY": serper_key.strip(), "Content-Type": "application/json"},
            json={"q": query_text, "gl": "pk", "hl": "en"},
            timeout=20,
        )
        if resp.status_code in (401, 403):
            return [], "Serper.dev API key invalid ya unauthorized hai."
        resp.raise_for_status()
        return resp.json().get("places", []), None
    except requests.RequestException as exc:
        return [], f"Serper Places API error: {exc}"

def enrich_business_info(serper_key: str, title: str, city: str) -> tuple[str, str]:
    found_phone, found_domain = "Not Listed", ""
    try:
        resp = requests.post(
            "https://google.serper.dev/search",
            headers={"X-API-KEY": serper_key.strip(), "Content-Type": "application/json"},
            json={"q": f"{title} {city}", "gl": "pk", "hl": "en", "num": 6},
            timeout=15,
        )
        if resp.status_code == 200:
            data = resp.json()
            kg = data.get("knowledgeGraph") or {}
            if kg.get("phoneNumber"):
                p = clean_pk_phone(kg["phoneNumber"])
                if p != "Not Listed":
                    found_phone = p
            if kg.get("website"):
                d = extract_clean_domain(kg["website"])
                if d and domain_matches_brand(d, title):
                    found_domain = d
            for item in data.get("organic", []):
                snippet = f"{item.get('title', '')} {item.get('snippet', '')}"
                if found_phone == "Not Listed" or not is_whatsapp_mobile(found_phone):
                    p = find_phone_in_text(snippet)
                    if is_whatsapp_mobile(p) or (found_phone == "Not Listed" and p != "Not Listed"):
                        found_phone = p
                if not found_domain:
                    d = extract_clean_domain(item.get("link", ""))
                    if d and domain_matches_brand(d, title):
                        found_domain = d
        if not found_domain:
            resp2 = requests.post(
                "https://google.serper.dev/search",
                headers={"X-API-KEY": serper_key.strip(), "Content-Type": "application/json"},
                json={"q": f"{title} official website pakistan", "gl": "pk", "hl": "en", "num": 4},
                timeout=15,
            )
            if resp2.status_code == 200:
                for item in resp2.json().get("organic", []):
                    d = extract_clean_domain(item.get("link", ""))
                    if d and domain_matches_brand(d, title):
                        found_domain = d
                        break
        return found_phone, found_domain
    except Exception:
        return found_phone, found_domain

def sync_branch_domains_db():
    leads = fetch_all_leads()
    brand_domains: dict[str, str] = {}
    for item in leads:
        if item.get("domain"):
            for k in brand_keywords(item["name"]):
                brand_domains.setdefault(k, item["domain"])
    for item in leads:
        if not item.get("domain"):
            for k in brand_keywords(item["name"]):
                if k in brand_domains:
                    update_lead_field(item["id"], "domain", brand_domains[k])
                    update_lead_field(item["id"], "gap", "🌐 Has Website")
                    break

def build_maps_url(title: str, city: str, raw_place: dict | None = None) -> str:
    if raw_place and raw_place.get("cid"):
        return f"https://www.google.com/maps?cid={raw_place['cid']}"
    return f"https://www.google.com/maps/search/?api=1&query={quote(f'{title} {city}')}"

def parse_date_safe(date_str: str):
    if not date_str:
        return None
    try:
        return datetime.strptime(date_str, "%Y-%m-%d").date()
    except ValueError:
        return None

# ---------------- MODALS (@st.dialog) ----------------
@st.dialog("🔑 API Keys, Keyword & WA Cap")
def open_settings_dialog(wa_today: int):
    st.session_state.serper_key_val = st.text_input("Serper.dev API Key", value=st.session_state.serper_key_val, type="password")
    st.session_state.gemini_key_val = st.text_input("Gemini API Key (Optional)", value=st.session_state.gemini_key_val, type="password")
    st.session_state.custom_keyword = st.text_input(
        "Custom Scrape Keyword (blank = Category default)",
        value=st.session_state.custom_keyword,
        placeholder="e.g. restaurants, bakery cafe, private clinics",
    )
    st.session_state.auto_enrich = st.checkbox("Deep lookup (Phone + Brand Website)", value=st.session_state.auto_enrich)
    c1, c2 = st.columns(2)
    if c1.button("➕ 1 WA Sent", use_container_width=True):
        set_wa_today(wa_today + 1)
        st.rerun()
    if c2.button("↺ Reset WA", use_container_width=True):
        set_wa_today(0)
        st.rerun()
    if st.button("Save & Close", use_container_width=True):
        st.rerun()

@st.dialog("➕ Add Manual Lead")
def open_manual_dialog(default_city: str, default_cat: str):
    m_name = st.text_input("Business Name", placeholder="e.g. Black & Brown Bakery")
    c1, c2 = st.columns(2)
    m_city = c1.selectbox("City", SINDH_CITIES, index=SINDH_CITIES.index(default_city))
    m_cat = c2.selectbox("Category", CATEGORIES, index=CATEGORIES.index(default_cat))
    c3, c4 = st.columns(2)
    m_phone = c3.text_input("Phone (03... or landline)", placeholder="03122666212")
    m_dom = c4.text_input("Website (Optional)", placeholder="piatto.com.pk")
    m_note = st.text_input("Follow-up Note", placeholder="Owner se shaam 5 baje baat karni hai")
    if st.button("Save Lead", use_container_width=True) and m_name.strip():
        clean_p = clean_pk_phone(m_phone)
        clean_d = extract_clean_domain(m_dom)
        has_site = bool(clean_d)
        insert_lead({
            "name": m_name.strip(),
            "city": m_city,
            "category": m_cat,
            "phone": clean_p,
            "domain": clean_d,
            "gap": "🌐 Has Website" if has_site else "🔥 No Website",
            "status": "New",
            "note": m_note.strip(),
            "pitch": fallback_pitch(m_name.strip(), m_city, m_cat, has_site),
            "maps_url": build_maps_url(m_name.strip(), m_city),
            "follow_up": "",
        })
        sync_branch_domains_db()
        st.rerun()

@st.dialog("✨ AI WhatsApp Pitch")
def open_pitch_dialog(lead: dict, wa_today: int):
    st.caption(f"{lead['name']} • {lead['category']} • {lead['city']}")
    edited = st.text_area("Message (Roman Urdu / English)", value=lead["pitch"], height=120)
    if edited != lead["pitch"]:
        update_lead_field(lead["id"], "pitch", edited)
    c1, c2 = st.columns(2)
    if c1.button("🔄 Gemini Rewrite", use_container_width=True):
        new_p = generate_ai_pitch(st.session_state.gemini_key_val, lead["name"], lead["city"], lead["category"], lead["gap"])
        update_lead_field(lead["id"], "pitch", new_p)
        st.rerun()
    if c2.button("✅ Mark Sent (+1 WA)", use_container_width=True):
        update_lead_field(lead["id"], "status", "Pitch Sent")
        set_wa_today(wa_today + 1)
        st.rerun()
    if is_whatsapp_mobile(lead["phone"]):
        st.link_button("💬 Open WhatsApp ↗", f"https://wa.me/{lead['phone']}?text={quote(edited)}", use_container_width=True)

@st.dialog("✏️ Edit Contact & Website")
def open_edit_dialog(lead: dict):
    st.caption(lead["name"])
    new_dom = st.text_input("Website Domain (blank = No Website)", value=lead.get("domain", ""))
    new_ph = st.text_input("Phone (923... or landline)", value=lead.get("phone", ""))
    if st.button("Save Changes", use_container_width=True):
        cleaned_dom = extract_clean_domain(new_dom)
        cleaned_ph = clean_pk_phone(new_ph)
        update_lead_field(lead["id"], "domain", cleaned_dom)
        update_lead_field(lead["id"], "gap", "🌐 Has Website" if cleaned_dom else "🔥 No Website")
        update_lead_field(lead["id"], "phone", cleaned_ph)
        st.rerun()

# ---------------- INIT ----------------
init_db()
st.session_state.setdefault("serper_key_val", get_secret("SERPER_API_KEY"))
st.session_state.setdefault("gemini_key_val", get_secret("GEMINI_API_KEY"))
st.session_state.setdefault("custom_keyword", "")
st.session_state.setdefault("auto_enrich", True)

all_leads = fetch_all_leads()
wa_sent_today = get_wa_today()
today_str = str(date.today())
wa_pct = min(100, int((wa_sent_today / DAILY_LIMIT) * 100))

total_count = len(all_leads)
hot_count = sum(1 for x in all_leads if "No Website" in x["gap"])
due_today_count = sum(1 for x in all_leads if x.get("follow_up") == today_str)
won_count = sum(1 for x in all_leads if x["status"] == "Closed / Won")
api_ok = bool(st.session_state.serper_key_val.strip())

# ---------------- DARK-GLASS BENTO HEADER ----------------
st.markdown(f"""
<div class="glass-bento">
    <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:12px; margin-bottom:14px;">
        <div>
            <div style="display:flex; align-items:center; gap:10px; flex-wrap:wrap;">
                <h1 class="bento-title">Nexora Leads</h1>
                <span class="pill-live">{"● Live Serper + SQLite" if api_ok else "● SQLite Ready (Set API Key)"}</span>
            </div>
            <p class="bento-sub">Sindh B2B Outreach Cockpit • 20 Cities • Compact Glass CRM</p>
        </div>
        <div style="min-width:210px;">
            <div style="display:flex; justify-content:space-between; font-size:0.78rem; color:#E8D5E8; font-weight:700;">
                <span>Daily WA Cap</span><span>{wa_sent_today}/{DAILY_LIMIT}</span>
            </div>
            <div class="wa-track"><div class="wa-fill" style="width:{wa_pct}%;"></div></div>
        </div>
    </div>
    <div style="display:grid; grid-template-columns:repeat(4, minmax(140px, 1fr)); gap:10px;">
        <div class="stat-tile"><div class="stat-label">Total Leads</div><div class="stat-val">{total_count}</div><div class="stat-hint">SQLite persisted</div></div>
        <div class="stat-tile"><div class="stat-label">Hot Leads</div><div class="stat-val" style="color:#FDE68A;">{hot_count}</div><div class="stat-hint">No website gap</div></div>
        <div class="stat-tile"><div class="stat-label">Due Today</div><div class="stat-val" style="color:#E879F9;">{due_today_count}</div><div class="stat-hint">Follow-ups</div></div>
        <div class="stat-tile"><div class="stat-label">Closed / Won</div><div class="stat-val" style="color:#6EE7B7;">{won_count}</div><div class="stat-hint">Converted clients</div></div>
    </div>
</div>
""", unsafe_allow_html=True)

# ---------------- SINGLE-SOURCE CONTROLS ----------------
f1, f2, f3, f4, f5 = st.columns([1.4, 1.3, 1.3, 1.2, 1.2])
cat_filter = f1.selectbox("Category", ["All Categories"] + CATEGORIES)
city_filter = f2.selectbox("Sindh City", ["All 20 Cities"] + SINDH_CITIES)
gap_filter = f3.selectbox("Website", ["All Leads", "🔥 No Website Only", "🌐 Has Website Only"])
status_filter = f4.selectbox("Status", ["All"] + STATUS_OPTIONS)
due_filter = f5.selectbox("Follow-Up", ["All Dates", "📅 Due Today", "⏰ Overdue / Today"])

s1, s2, b1, b2, b3, b4 = st.columns([2.5, 1.1, 1.5, 1.0, 0.9, 0.8])
search_q = s1.text_input("Search", value="", placeholder="Search name, city, phone, domain...", label_visibility="collapsed")
only_valid_phone = s2.checkbox("Has Phone", value=False)
run_scrape = b1.button("🚀 Scrape", use_container_width=True)
if b2.button("➕ Add", use_container_width=True):
    open_manual_dialog(
        city_filter if city_filter != "All 20 Cities" else "Nawabshah",
        cat_filter if cat_filter != "All Categories" else "Restaurant",
    )
if b3.button("⚙️ API", use_container_width=True):
    open_settings_dialog(wa_sent_today)
export_df = pd.DataFrame(all_leads)
b4.download_button(
    "CSV",
    data=export_df.to_csv(index=False).encode("utf-8-sig") if not export_df.empty else b"",
    file_name=f"nexora_leads_{date.today()}.csv",
    mime="text/csv",
    use_container_width=True,
)

target_category = cat_filter if cat_filter != "All Categories" else "Restaurant"
target_city = city_filter if city_filter != "All 20 Cities" else "Nawabshah"
scrape_keyword = st.session_state.custom_keyword.strip() or CATEGORY_CONFIG[target_category]["keyword"]

# ---------------- SCRAPER EXECUTION ----------------
if run_scrape:
    if not api_ok:
        st.warning("⚙️ API button se Serper.dev API Key set karein.")
    else:
        q_str = f"{scrape_keyword} in {target_city}, Sindh, Pakistan"
        with st.spinner(f"Scanning {target_city} ({target_category})..."):
            places, err = fetch_serper_places(st.session_state.serper_key_val, q_str)
        if err:
            st.error(err)
        elif not places:
            st.info("Koi naye results nahi mile.")
        else:
            existing = {x["name"].strip().lower() for x in all_leads}
            added = 0
            for p in places:
                title = (p.get("title") or "").strip()
                if not title or title.lower() in existing:
                    continue
                phone = clean_pk_phone(p.get("phoneNumber") or p.get("phone") or "")
                if phone == "Not Listed":
                    phone = find_phone_in_text(f"{p.get('address', '')} {p.get('snippet', '')}")
                clean_domain = extract_clean_domain(p.get("website", ""))
                if clean_domain and not domain_matches_brand(clean_domain, title):
                    clean_domain = ""
                if st.session_state.auto_enrich and (phone == "Not Listed" or not is_whatsapp_mobile(phone) or not clean_domain):
                    ep, ed = enrich_business_info(st.session_state.serper_key_val, title, target_city)
                    if is_whatsapp_mobile(ep) or (phone == "Not Listed" and ep != "Not Listed"):
                        phone = ep
                    if not clean_domain and ed:
                        clean_domain = ed
                has_site = bool(clean_domain)
                insert_lead({
                    "name": title,
                    "city": target_city,
                    "category": target_category,
                    "phone": phone,
                    "domain": clean_domain,
                    "gap": "🌐 Has Website" if has_site else "🔥 No Website",
                    "status": "New",
                    "note": "Verified" if st.session_state.auto_enrich else "Maps",
                    "pitch": fallback_pitch(title, target_city, target_category, has_site),
                    "rating": float(p["rating"]) if p.get("rating") is not None else None,
                    "reviews": int(p.get("ratingCount") or p.get("reviews") or 0) or None,
                    "maps_url": build_maps_url(title, target_city, p),
                    "follow_up": "",
                })
                existing.add(title.lower())
                added += 1
            sync_branch_domains_db()
            st.success(f"{added} leads added to SQLite.")
            st.rerun()

# ---------------- FILTER ----------------
q = search_q.strip().lower()
filtered_leads = []
for lead in all_leads:
    if cat_filter != "All Categories" and lead["category"] != cat_filter:
        continue
    if city_filter != "All 20 Cities" and lead["city"] != city_filter:
        continue
    if gap_filter == "🔥 No Website Only" and "No Website" not in lead["gap"]:
        continue
    if gap_filter == "🌐 Has Website Only" and "Has Website" not in lead["gap"]:
        continue
    if status_filter != "All" and lead["status"] != status_filter:
        continue
    if only_valid_phone and lead["phone"] == "Not Listed":
        continue
    if due_filter == "📅 Due Today" and lead.get("follow_up") != today_str:
        continue
    if due_filter == "⏰ Overdue / Today":
        fd = parse_date_safe(lead.get("follow_up", ""))
        if not fd or fd > date.today():
            continue
    if q and q not in f"{lead['name']} {lead['city']} {lead['category']} {lead['phone']} {lead.get('domain', '')} {lead['note']}".lower():
        continue
    filtered_leads.append(lead)

cfg = CATEGORY_CONFIG[target_category]
st.markdown(f"""
<div class="offer-bar">
    <div><strong>{cfg['offer']}</strong> — {cfg['desc']}</div>
    <div><span class="chip chip-cat">{len(filtered_leads)} / {len(all_leads)} leads</span></div>
</div>
""", unsafe_allow_html=True)

# ---------------- COMPACT SAAS LEAD CARDS ----------------
if not filtered_leads:
    st.info("No leads match the current filters.")
else:
    for lead in filtered_leads:
        st.markdown('<div class="lead-card">', unsafe_allow_html=True)
        c1, c2, c3, c4, c5 = st.columns([2.5, 1.25, 1.2, 1.35, 1.6])
        with c1:
            rating_s = f"⭐ {lead['rating']:.1f}" + (f" ({lead['reviews']})" if lead.get("reviews") else "")
            maps_u = lead.get("maps_url") or build_maps_url(lead["name"], lead["city"])
            gap_cls = "chip-web" if "Has Website" in lead["gap"] else "chip-hot"
            dom_txt = f" • {lead['domain']}" if lead.get("domain") else ""
            st.markdown(f"<div style='font-weight:700; font-size:0.98rem; color:#FFFFFF;'>{lead['name']}</div>", unsafe_allow_html=True)
            st.markdown(
                f"<div class='meta-line'>"
                f"<span class='chip chip-cat'>{lead['category']}</span>"
                f"<span class='chip {gap_cls}'>{lead['gap']}{dom_txt}</span>"
                f"📍 {lead['city']} • {rating_s} • <a href='{maps_u}' target='_blank'>Maps ↗</a>"
                f"</div>",
                unsafe_allow_html=True,
            )
        with c2:
            if is_whatsapp_mobile(lead["phone"]):
                st.markdown(f"<span class='chip chip-ph'>📲 {lead['phone']}</span>", unsafe_allow_html=True)
            elif lead["phone"] != "Not Listed":
                st.markdown(f"<span class='chip chip-ll'>☎️ {lead['phone']}</span>", unsafe_allow_html=True)
            else:
                st.caption("No phone")
            new_st = st.selectbox(
                "st", STATUS_OPTIONS,
                index=STATUS_OPTIONS.index(lead["status"]) if lead["status"] in STATUS_OPTIONS else 0,
                key=f"st_{lead['id']}", label_visibility="collapsed",
            )
            if new_st != lead["status"]:
                update_lead_field(lead["id"], "status", new_st)
                st.rerun()
        with c3:
            cur_dt = parse_date_safe(lead.get("follow_up", ""))
            new_dt = st.date_input("dt", value=cur_dt, key=f"dt_{lead['id']}", label_visibility="collapsed")
            new_dt_s = str(new_dt) if new_dt else ""
            if new_dt_s != (lead.get("follow_up") or ""):
                update_lead_field(lead["id"], "follow_up", new_dt_s)
        with c4:
            new_nt = st.text_input("nt", value=lead["note"], key=f"nt_{lead['id']}", placeholder="Note...", label_visibility="collapsed")
            if new_nt != lead["note"]:
                update_lead_field(lead["id"], "note", new_nt)
        with c5:
            a1, a2, a3, a4 = st.columns(4)
            if a1.button("✨", key=f"p_{lead['id']}", help="AI Pitch", use_container_width=True):
                open_pitch_dialog(lead, wa_sent_today)
            if is_whatsapp_mobile(lead["phone"]):
                a2.link_button("💬", f"https://wa.me/{lead['phone']}?text={quote(lead['pitch'])}", use_container_width=True)
            else:
                a2.caption("—")
            if a3.button("✏️", key=f"e_{lead['id']}", help="Edit", use_container_width=True):
                open_edit_dialog(lead)
            if a4.button("🔄", key=f"r_{lead['id']}", help="Re-check", use_container_width=True):
                if api_ok:
                    ep, ed = enrich_business_info(st.session_state.serper_key_val, lead["name"], lead["city"])
                    if ep != "Not Listed":
                        update_lead_field(lead["id"], "phone", ep)
                    update_lead_field(lead["id"], "domain", ed)
                    update_lead_field(lead["id"], "gap", "🌐 Has Website" if ed else "🔥 No Website")
                    sync_branch_domains_db()
                    st.rerun()
        st.markdown('</div>', unsafe_allow_html=True)

st.write("")
if st.button("🗑️ Reset SQLite Database"):
    clear_all_leads()
    st.rerun()

st.markdown('<div class="saas-foot">Nexora Suite • Dark-Glass B2B CRM • Safe Limit: 25 WhatsApp/Day</div>', unsafe_allow_html=True)
