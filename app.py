import re
import sqlite3
from datetime import date, datetime
from urllib.parse import quote, urlparse

import pandas as pd
import requests
import streamlit as st
from google import genai

st.set_page_config(page_title="Nexora Leads — Nexora Suite", page_icon="💜", layout="wide")

DB_PATH = "nexora_leads.db"

# ---------------- CUSTOM CSS (NEXORA #4E004B CRM THEME, NO SIDEBAR) ----------------
st.markdown("""
<style>
    [data-testid="stSidebar"] { display: none; }
    [data-testid="collapsedControl"] { display: none; }
    .block-container {
        padding-top: 1.1rem;
        padding-bottom: 2rem;
        max-width: 1420px;
    }
    .nexora-hero {
        background: linear-gradient(135deg, #240022 0%, #4E004B 52%, #750071 100%);
        border-radius: 20px;
        padding: 22px 26px;
        color: #FFFFFF;
        margin-bottom: 16px;
        box-shadow: 0 12px 30px rgba(78, 0, 75, 0.25);
    }
    .hero-top {
        display: flex;
        justify-content: space-between;
        align-items: flex-start;
        flex-wrap: wrap;
        gap: 14px;
        margin-bottom: 16px;
    }
    .hero-title-row { display: flex; align-items: center; gap: 12px; }
    .hero-icon {
        width: 44px; height: 44px; border-radius: 12px;
        background: rgba(255, 255, 255, 0.14);
        border: 1px solid rgba(255, 255, 255, 0.25);
        display: flex; align-items: center; justify-content: center;
        font-size: 22px;
    }
    .hero-title { font-size: 1.7rem; font-weight: 800; margin: 0; line-height: 1.15; }
    .hero-pill {
        background: rgba(255, 255, 255, 0.16);
        border: 1px solid rgba(255, 255, 255, 0.28);
        padding: 4px 10px; border-radius: 999px;
        font-size: 0.72rem; font-weight: 700; letter-spacing: 0.5px;
    }
    .hero-sub { margin: 4px 0 6px 0; font-size: 0.88rem; opacity: 0.9; }
    .mode-badge {
        display: inline-block;
        background: rgba(16, 185, 129, 0.18);
        border: 1px solid rgba(52, 211, 153, 0.5);
        color: #A7F3D0; padding: 3px 10px; border-radius: 999px;
        font-size: 0.75rem; font-weight: 700;
    }
    .kpi-grid {
        display: grid;
        grid-template-columns: repeat(5, minmax(145px, 1fr));
        gap: 12px;
    }
    .kpi-glass {
        background: rgba(255, 255, 255, 0.09);
        border: 1px solid rgba(255, 255, 255, 0.18);
        border-radius: 14px; padding: 13px 15px;
    }
    .kpi-top {
        display: flex; justify-content: space-between;
        font-size: 0.78rem; opacity: 0.9; margin-bottom: 5px; font-weight: 600;
    }
    .kpi-num { font-size: 1.65rem; font-weight: 800; line-height: 1.1; margin-bottom: 3px; }
    .kpi-foot { font-size: 0.73rem; opacity: 0.8; }
    .offer-strip {
        background: #FAF5FA; border: 1px solid #E6CCE5; border-radius: 12px;
        padding: 10px 16px; margin: 8px 0 12px 0;
        display: flex; justify-content: space-between; align-items: center;
        flex-wrap: wrap; gap: 8px; font-size: 0.88rem; color: #3D183B;
    }
    .table-head {
        background: #3B0038; color: #FFFFFF;
        padding: 11px 14px; border-radius: 12px 12px 0 0;
        font-size: 0.73rem; font-weight: 700; letter-spacing: 0.4px; text-transform: uppercase;
    }
    .badge-cat {
        background: #F3E5F2; color: #4E004B; padding: 3px 9px;
        border-radius: 999px; font-size: 0.74rem; font-weight: 700; display: inline-block;
    }
    .badge-phone {
        background: #F5F3FF; color: #4C1D95; border: 1px solid #DDD6FE;
        padding: 3px 8px; border-radius: 999px; font-size: 0.74rem; font-weight: 700; display: inline-block;
    }
    .badge-landline {
        background: #F1F5F9; color: #334155; border: 1px solid #CBD5E1;
        padding: 3px 8px; border-radius: 999px; font-size: 0.73rem; font-weight: 700; display: inline-block;
    }
    .badge-hot {
        background: #FEF3C7; color: #92400E; border: 1px solid #FDE68A;
        padding: 3px 9px; border-radius: 999px; font-size: 0.74rem; font-weight: 700; display: inline-block;
    }
    .badge-web {
        background: #E0F2FE; color: #075985; border: 1px solid #BAE6FD;
        padding: 3px 9px; border-radius: 999px; font-size: 0.74rem; font-weight: 700; display: inline-block;
    }
    .stButton>button {
        background: linear-gradient(135deg, #4E004B 0%, #6E006A 100%);
        color: #FFFFFF; border: none; border-radius: 10px; font-weight: 700;
    }
    .stButton>button:hover {
        background: linear-gradient(135deg, #6E006A 0%, #4E004B 100%);
        color: #FFFFFF;
    }
    .nexora-footer {
        margin-top: 24px; padding: 14px; border-top: 1px solid #E6CCE5;
        text-align: center; color: #5C3A5A; font-size: 0.84rem;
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
        "desc": "Custom branded online ordering website + WhatsApp order alerts with zero commission fees.",
    },
    "Bakery & Cafe": {
        "keyword": "bakery cafe",
        "offer": "Bakery & Cafe Pre-Order App",
        "desc": "Custom cake orders, daily fresh menu, pre-booking slots & WhatsApp order alerts.",
    },
    "Clinic": {
        "keyword": "private clinics",
        "offer": "Nexora Clinic System",
        "desc": "12-hour appointment slots, live token queue, patient reports & instant PDF prescriptions.",
    },
    "Pharmacy / Mart": {
        "keyword": "pharmacy medical store",
        "offer": "SmartStock Inventory & POS",
        "desc": "Fast billing, stock & expiry alerts, and daily profit tracking for shops, marts & pharmacies.",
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

# ---------------- SQLITE DATABASE HELPERS ----------------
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
        conn.execute("""
            CREATE TABLE IF NOT EXISTS meta (
                key TEXT PRIMARY KEY,
                val TEXT
            )
        """)
        count = conn.execute("SELECT COUNT(*) FROM leads").fetchone()[0]
        if count == 0:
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
        rows = conn.execute("SELECT * FROM leads ORDER BY id DESC").fetchall()
        return [dict(r) for r in rows]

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

# ---------------- HELPER FUNCTIONS ----------------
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
        parsed = urlparse(raw)
        host = (parsed.netloc or "").lower().strip()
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
    return [
        w for w in re.findall(r"[a-z0-9]+", str(title or "").lower())
        if w not in STOP_WORDS and len(w) >= 2
    ]

def domain_matches_brand(domain: str, title: str) -> bool:
    if not domain or not title:
        return False
    base_host = domain.split(".")[0].lower()
    clean_dom = re.sub(r"[^a-z0-9]", "", base_host)
    words = brand_keywords(title)
    if not words:
        return False
    return any(w in clean_dom for w in words)

def fallback_pitch(name: str, city: str, category: str, has_site: bool) -> str:
    if category == "Bakery & Cafe":
        if not has_site:
            return (
                f"Assalam-o-Alaikum {name} team! {city} mein aapki bakery Google par dekhi — "
                f"abhi aapki apni pre-order website live nahi hai. Humara Bakery Ordering App custom cake orders "
                f"aur daily menu ko seedha WhatsApp par manage karta hai. Kya 2-min demo dekhna chahenge?"
            )
        return (
            f"Assalam-o-Alaikum {name} team! {city} mein custom cake orders aur daily pre-bookings ko "
            f"fast aur error-free banane ke liye humara Bakery Ordering System madad karta hai. Demo link bhej doon?"
        )
    offer = CATEGORY_CONFIG.get(category, CATEGORY_CONFIG["Restaurant"])["offer"]
    if not has_site:
        return (
            f"Assalam-o-Alaikum {name} team! {city} mein aapka business Google Maps par dekha — "
            f"abhi aapki apni website/system live nahi hai. Humara {offer} aapke daily records aur orders ko "
            f"fast aur error-free banata hai. Kya aap 2-minute free demo dekhna chahenge?"
        )
    return (
        f"Assalam-o-Alaikum {name} team! {city} mein aapke business ke liye humara {offer} "
        f"staff ka time bachata hai aur customer handling ko mazeed professional banata hai. "
        f"Kya main aapko chota sa live demo link bhej doon?"
    )

def generate_ai_pitch(gemini_key: str, name: str, city: str, category: str, gap: str) -> str:
    key = gemini_key.strip()
    has_site = "Has Website" in gap
    if not key:
        return fallback_pitch(name, city, category, has_site)
    offer = CATEGORY_CONFIG.get(category, CATEGORY_CONFIG["Restaurant"])["offer"]
    extra_hint = "Mention custom cake orders & pre-order website." if category == "Bakery & Cafe" else "Mention saving time and reducing manual errors."
    try:
        client = genai.Client(api_key=key)
        prompt = (
            f"Write a short, polite B2B WhatsApp outreach message (under 55 words) in natural Roman Urdu + English "
            f"for '{name}' ({category}) in {city}, Sindh. Product: {offer}. Online status: {gap}. "
            f"Start with 'Assalam-o-Alaikum', {extra_hint} Ask for a quick demo."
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
    found_phone = "Not Listed"
    found_domain = ""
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
    if raw_place and raw_place.get("website") and "google.com/maps" in str(raw_place.get("website")):
        return str(raw_place["website"])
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

# ---------------- INIT DB & SESSION STATE ----------------
init_db()

if "active_pitch_id" not in st.session_state:
    st.session_state.active_pitch_id = None
if "edit_domain_id" not in st.session_state:
    st.session_state.edit_domain_id = None
if "serper_key_val" not in st.session_state:
    st.session_state.serper_key_val = get_secret("SERPER_API_KEY")
if "gemini_key_val" not in st.session_state:
    st.session_state.gemini_key_val = get_secret("GEMINI_API_KEY")

all_leads = fetch_all_leads()
wa_sent_today = get_wa_today()
today_str = str(date.today())

total_count = len(all_leads)
hot_count = sum(1 for x in all_leads if "No Website" in x["gap"])
due_today_count = sum(1 for x in all_leads if x.get("follow_up") == today_str)
won_count = sum(1 for x in all_leads if x["status"] == "Closed / Won")
mode_text = "🟢 SQLite Saved + Live API" if st.session_state.serper_key_val.strip() else "🟡 SQLite Saved (Add API Key Below)"

# ---------------- HERO BANNER + 5 KPI CARDS ----------------
st.markdown(f"""
<div class="nexora-hero">
    <div class="hero-top">
        <div>
            <div class="hero-title-row">
                <div class="hero-icon">💬</div>
                <div>
                    <div style="display:flex; align-items:center; gap:10px; flex-wrap:wrap;">
                        <h1 class="hero-title">Nexora Leads</h1>
                        <span class="hero-pill">NEXORA SUITE — SINDH B2B CRM</span>
                    </div>
                    <p class="hero-sub">Restaurants • Bakeries &amp; Cafes • Clinics • Pharmacies (Permanent SQLite DB)</p>
                </div>
            </div>
            <span class="mode-badge">{mode_text}</span>
        </div>
        <div style="text-align:right;">
            <span class="hero-pill">🛡️ WhatsApp: {wa_sent_today}/{DAILY_LIMIT} today</span>
        </div>
    </div>
    <div class="kpi-grid">
        <div class="kpi-glass">
            <div class="kpi-top"><span>Total Leads</span><span>🗄️</span></div>
            <div class="kpi-num">{total_count}</div>
            <div class="kpi-foot">Saved in SQLite DB</div>
        </div>
        <div class="kpi-glass">
            <div class="kpi-top"><span>Hot Leads</span><span>🔥</span></div>
            <div class="kpi-num" style="color:#FDE68A;">{hot_count}</div>
            <div class="kpi-foot">No Website (Priority)</div>
        </div>
        <div class="kpi-glass">
            <div class="kpi-top"><span>Due Today</span><span>📅</span></div>
            <div class="kpi-num">{due_today_count}</div>
            <div class="kpi-foot">Follow-ups scheduled</div>
        </div>
        <div class="kpi-glass">
            <div class="kpi-top"><span>WhatsApp Sent</span><span>📲</span></div>
            <div class="kpi-num">{wa_sent_today}</div>
            <div class="kpi-foot">Safe cap: 25/day</div>
        </div>
        <div class="kpi-glass">
            <div class="kpi-top"><span>Closed / Won</span><span>🏆</span></div>
            <div class="kpi-num">{won_count}</div>
            <div class="kpi-foot">Converted B2B clients</div>
        </div>
    </div>
</div>
""", unsafe_allow_html=True)

# ---------------- IN-PAGE API & ADVANCED SCRAPER SETTINGS (NO DUPLICATES) ----------------
with st.expander("🔑 API Keys, Keyword & 25/Day WhatsApp Counter", expanded=not bool(st.session_state.serper_key_val.strip())):
    k1, k2, k3, k4 = st.columns([2, 2, 1, 1])
    st.session_state.serper_key_val = k1.text_input("Serper.dev API Key", value=st.session_state.serper_key_val, type="password")
    st.session_state.gemini_key_val = k2.text_input("Gemini API Key (Optional)", value=st.session_state.gemini_key_val, type="password")
    with k3:
        st.write("")
        if st.button("➕ 1 WA Sent", use_container_width=True):
            set_wa_today(wa_sent_today + 1)
            st.rerun()
    with k4:
        st.write("")
        if st.button("↺ Reset WA", use_container_width=True):
            set_wa_today(0)
            st.rerun()

    t1, t2 = st.columns([3, 1.3])
    custom_keyword = t1.text_input(
        "Custom Scrape Keyword (optional — blank rakhein to Category ka default keyword use hoga)",
        placeholder="e.g. restaurants, bakery cafe, private clinics, pharmacy medical store",
    )
    auto_enrich = t2.checkbox("Deep lookup (Phone + Site)", value=True)

# ---------------- SINGLE SOURCE FILTER & SCRAPE CONTROLS ----------------
f1, f2, f3, f4, f5 = st.columns([1.5, 1.3, 1.3, 1.2, 1.2])
with f1:
    cat_filter = st.selectbox("Category", ["All Categories"] + CATEGORIES)
with f2:
    city_filter = st.selectbox("Sindh City", ["All 20 Cities"] + SINDH_CITIES)
with f3:
    gap_filter = st.selectbox("Website Filter", ["All Leads", "🔥 No Website Only", "🌐 Has Website Only"])
with f4:
    status_filter = st.selectbox("Status Filter", ["All"] + STATUS_OPTIONS)
with f5:
    due_filter = st.selectbox("Follow-Up Filter", ["All Dates", "📅 Due Today", "⏰ Overdue / Today"])

s1, s2, a1, a2, a3 = st.columns([2.6, 1.2, 1.7, 1.2, 1.1])
with s1:
    search_q = st.text_input("Search Business, City, Phone, Domain or Note", value="", placeholder="Clear to see all leads...")
with s2:
    st.write("")
    only_valid_phone = st.checkbox("Has Phone Only", value=False)
with a1:
    st.write("")
    run_scrape = st.button("🚀 Run Scraper / Add Leads", use_container_width=True)
with a2:
    st.write("")
    show_manual = st.toggle("➕ Add Manual", value=False)
with a3:
    st.write("")
    export_df = pd.DataFrame(all_leads)
    st.download_button(
        "📥 CSV",
        data=export_df.to_csv(index=False).encode("utf-8-sig") if not export_df.empty else b"",
        file_name=f"nexora_leads_{date.today()}.csv",
        mime="text/csv",
        use_container_width=True,
    )

target_category = cat_filter if cat_filter != "All Categories" else "Restaurant"
target_city = city_filter if city_filter != "All 20 Cities" else "Nawabshah"
scrape_keyword = custom_keyword.strip() or CATEGORY_CONFIG[target_category]["keyword"]

# ---------------- RUN SERPER SCRAPER ----------------
if run_scrape:
    if not st.session_state.serper_key_val.strip():
        st.warning("Upar **API Keys** section mein apni **Serper.dev API Key** daalein.")
    else:
        q_str = f"{scrape_keyword} in {target_city}, Sindh, Pakistan"
        with st.spinner(f"{target_city} mein '{target_category}' ({scrape_keyword}) scan ho raha hai..."):
            places, err = fetch_serper_places(st.session_state.serper_key_val, q_str)

        if err:
            st.error(err)
        elif not places:
            st.info("Koi naye results nahi mile. Keyword, city ya category change karke try karein.")
        else:
            existing_names = {x["name"].strip().lower() for x in all_leads}
            added = 0
            for p in places:
                title = (p.get("title") or "").strip()
                if not title or title.lower() in existing_names:
                    continue

                raw_phone = p.get("phoneNumber") or p.get("phone") or ""
                phone = clean_pk_phone(raw_phone)
                if phone == "Not Listed":
                    phone = find_phone_in_text(f"{p.get('address', '')} {p.get('snippet', '')}")

                clean_domain = extract_clean_domain(p.get("website", ""))
                if clean_domain and not domain_matches_brand(clean_domain, title):
                    clean_domain = ""

                if auto_enrich and (phone == "Not Listed" or not is_whatsapp_mobile(phone) or not clean_domain):
                    extra_phone, extra_domain = enrich_business_info(st.session_state.serper_key_val, title, target_city)
                    if is_whatsapp_mobile(extra_phone) or (phone == "Not Listed" and extra_phone != "Not Listed"):
                        phone = extra_phone
                    if not clean_domain and extra_domain:
                        clean_domain = extra_domain

                has_site = bool(clean_domain)
                gap_label = "🌐 Has Website" if has_site else "🔥 No Website"
                rating = p.get("rating")
                reviews = p.get("ratingCount") or p.get("reviews")
                maps_url = build_maps_url(title, target_city, p)

                insert_lead({
                    "name": title,
                    "city": target_city,
                    "category": target_category,
                    "phone": phone,
                    "domain": clean_domain,
                    "gap": gap_label,
                    "status": "New",
                    "note": "Maps + Search verified" if auto_enrich else "Maps listing",
                    "pitch": fallback_pitch(title, target_city, target_category, has_site),
                    "rating": float(rating) if rating is not None else None,
                    "reviews": int(reviews) if reviews is not None else None,
                    "maps_url": maps_url,
                    "follow_up": "",
                })
                existing_names.add(title.lower())
                added += 1

            sync_branch_domains_db()
            st.success(f"{added} nayi {target_category} leads ({target_city}) SQLite DB mein save ho gayi hain!")
            st.rerun()

# ---------------- MANUAL LEAD FORM ----------------
if show_manual:
    with st.form("manual_lead_form", clear_on_submit=True):
        st.markdown("**➕ Nayi Manual Lead Add Karein**")
        mc1, mc2, mc3, mc4, mc5 = st.columns([2, 1.2, 1.3, 1.3, 1.2])
        m_name = mc1.text_input("Business Name", placeholder="e.g. Black & Brown Bakery")
        m_city = mc2.selectbox("City", SINDH_CITIES, index=SINDH_CITIES.index(target_city))
        m_cat = mc3.selectbox("Category", CATEGORIES, index=CATEGORIES.index(target_category))
        m_phone = mc4.text_input("Phone (03... or landline)", placeholder="03122666212")
        m_dom = mc5.text_input("Website (Optional)", placeholder="e.g. piatto.com.pk")
        m_note = st.text_input("Follow-up Note", placeholder="e.g. Owner se sham 5 baje baat karni hai")
        if st.form_submit_button("Save Lead"):
            if m_name.strip():
                clean_p = clean_pk_phone(m_phone)
                clean_d = extract_clean_domain(m_dom)
                has_site_m = bool(clean_d)
                gap_m = "🌐 Has Website" if has_site_m else "🔥 No Website"
                insert_lead({
                    "name": m_name.strip(),
                    "city": m_city,
                    "category": m_cat,
                    "phone": clean_p,
                    "domain": clean_d,
                    "gap": gap_m,
                    "status": "New",
                    "note": m_note.strip(),
                    "pitch": fallback_pitch(m_name.strip(), m_city, m_cat, has_site_m),
                    "maps_url": build_maps_url(m_name.strip(), m_city),
                    "follow_up": "",
                })
                sync_branch_domains_db()
                st.rerun()

# ---------------- FILTER LEADS ----------------
filtered_leads = []
q = search_q.strip().lower()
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
    if q:
        blob = f"{lead['name']} {lead['city']} {lead['category']} {lead['phone']} {lead.get('domain', '')} {lead['note']}".lower()
        if q not in blob:
            continue
    filtered_leads.append(lead)

# ---------------- ACTIVE OFFER STRIP ----------------
active_cfg = CATEGORY_CONFIG[target_category]
st.markdown(f"""
<div class="offer-strip">
    <div><strong>Active Pitch Focus ({active_cfg['offer']}):</strong> {active_cfg['desc']}</div>
    <div><span class="badge-cat">Showing {len(filtered_leads)} of {len(all_leads)} leads</span></div>
</div>
""", unsafe_allow_html=True)

# ---------------- AI PITCH EDITOR PANEL ----------------
if st.session_state.active_pitch_id is not None:
    target = next((x for x in all_leads if x["id"] == st.session_state.active_pitch_id), None)
    if target:
        with st.container(border=True):
            p_top1, p_top2 = st.columns([4, 1])
            p_top1.markdown(f"### ✨ AI Pitch Generator — {target['name']} ({target['category']} • {target['city']})")
            if p_top2.button("✖ Close Pitch", use_container_width=True):
                st.session_state.active_pitch_id = None
                st.rerun()

            b_gen, b_mark, b_wa = st.columns([1.3, 1.3, 1.4])
            if b_gen.button("🔄 Regenerate with Gemini AI", use_container_width=True):
                new_p = generate_ai_pitch(st.session_state.gemini_key_val, target["name"], target["city"], target["category"], target["gap"])
                update_lead_field(target["id"], "pitch", new_p)
                st.rerun()

            if b_mark.button("✅ Mark Pitch Sent (+1 WA)", use_container_width=True):
                update_lead_field(target["id"], "status", "Pitch Sent")
                set_wa_today(wa_sent_today + 1)
                st.rerun()

            edited_pitch = st.text_area("Edit Roman Urdu / English Pitch:", value=target["pitch"], height=95)
            if edited_pitch != target["pitch"]:
                update_lead_field(target["id"], "pitch", edited_pitch)

            if is_whatsapp_mobile(target["phone"]):
                wa_direct = f"https://wa.me/{target['phone']}?text={quote(edited_pitch)}"
                b_wa.link_button("💬 Send on WhatsApp ↗", wa_direct, use_container_width=True)

# ---------------- MANUAL WEBSITE OVERRIDE PANEL ----------------
if st.session_state.edit_domain_id is not None:
    target_d = next((x for x in all_leads if x["id"] == st.session_state.edit_domain_id), None)
    if target_d:
        with st.container(border=True):
            d_top1, d_top2 = st.columns([4, 1])
            d_top1.markdown(f"### ✏️ Edit Website — {target_d['name']}")
            if d_top2.button("✖ Close", use_container_width=True):
                st.session_state.edit_domain_id = None
                st.rerun()
            ec1, ec2, ec3 = st.columns([2.2, 1.3, 1])
            new_dom_in = ec1.text_input("Website Domain (leave blank for No Website)", value=target_d.get("domain", ""))
            new_phone_in = ec2.text_input("Phone (923...)", value=target_d.get("phone", ""))
            if ec3.button("💾 Save", use_container_width=True):
                cleaned_dom = extract_clean_domain(new_dom_in)
                cleaned_ph = clean_pk_phone(new_phone_in)
                new_gap = "🌐 Has Website" if cleaned_dom else "🔥 No Website"
                update_lead_field(target_d["id"], "domain", cleaned_dom)
                update_lead_field(target_d["id"], "gap", new_gap)
                update_lead_field(target_d["id"], "phone", cleaned_ph)
                st.session_state.edit_domain_id = None
                st.rerun()

# ---------------- CRM TABLE HEADER ----------------
st.markdown("""
<div class="table-head">
    <div style="display:grid; grid-template-columns: 2.2fr 0.9fr 1.15fr 1.45fr 1.2fr 1.2fr 1.9fr; gap:8px;">
        <div>Business Name, Rating &amp; Maps</div>
        <div>Category</div>
        <div>Phone</div>
        <div>Website Status</div>
        <div>Status</div>
        <div>Follow-Up &amp; Note</div>
        <div>Outreach Actions</div>
    </div>
</div>
""", unsafe_allow_html=True)

# ---------------- CRM ROWS ----------------
if not filtered_leads:
    st.info("Is filter ke mutabiq koi lead nahi mili. Filters reset karein ya nayi leads scrape karein.")
else:
    for lead in filtered_leads:
        with st.container(border=True):
            c1, c2, c3, c4, c5, c6, c7 = st.columns([2.2, 0.9, 1.15, 1.45, 1.2, 1.2, 1.9])
            with c1:
                st.markdown(f"**{lead['name']}**")
                rating_txt = f"⭐ {lead['rating']:.1f} ({lead['reviews']})" if lead.get("rating") and lead.get("reviews") else (f"⭐ {lead['rating']:.1f}" if lead.get("rating") else "No rating")
                maps_href = lead.get("maps_url") or build_maps_url(lead["name"], lead["city"])
                st.markdown(f"<span style='font-size:0.78rem; color:#5C3A5A;'>📍 {lead['city']} • {rating_txt} • <a href='{maps_href}' target='_blank'>Maps ↗</a></span>", unsafe_allow_html=True)
            with c2:
                st.markdown(f"<span class='badge-cat'>{lead['category']}</span>", unsafe_allow_html=True)
            with c3:
                if is_whatsapp_mobile(lead["phone"]):
                    st.markdown(f"<span class='badge-phone'>{lead['phone']}</span>", unsafe_allow_html=True)
                elif lead["phone"] != "Not Listed":
                    st.markdown(f"<span class='badge-landline'>☎️ {lead['phone']}</span>", unsafe_allow_html=True)
                else:
                    st.caption("Not Listed")
            with c4:
                has_w = "Has Website" in lead["gap"]
                badge_cls = "badge-web" if has_w else "badge-hot"
                st.markdown(f"<span class='{badge_cls}'>{lead['gap']}</span>", unsafe_allow_html=True)
                if has_w and lead.get("domain"):
                    st.caption(lead["domain"])
            with c5:
                new_status = st.selectbox(
                    "Status",
                    STATUS_OPTIONS,
                    index=STATUS_OPTIONS.index(lead["status"]) if lead["status"] in STATUS_OPTIONS else 0,
                    key=f"st_{lead['id']}",
                    label_visibility="collapsed",
                )
                if new_status != lead["status"]:
                    update_lead_field(lead["id"], "status", new_status)
                    st.rerun()
            with c6:
                cur_dt = parse_date_safe(lead.get("follow_up", ""))
                new_dt = st.date_input("Follow-up", value=cur_dt, key=f"dt_{lead['id']}", label_visibility="collapsed")
                new_dt_str = str(new_dt) if new_dt else ""
                if new_dt_str != (lead.get("follow_up") or ""):
                    update_lead_field(lead["id"], "follow_up", new_dt_str)
                new_note = st.text_input("Note", value=lead["note"], key=f"nt_{lead['id']}", label_visibility="collapsed", placeholder="Add note...")
                if new_note != lead["note"]:
                    update_lead_field(lead["id"], "note", new_note)
            with c7:
                act1, act2, act3, act4 = st.columns([1, 1, 0.55, 0.55])
                if act1.button("✨", key=f"ai_{lead['id']}", help="AI Pitch", use_container_width=True):
                    st.session_state.active_pitch_id = lead["id"]
                    st.rerun()
                if is_whatsapp_mobile(lead["phone"]):
                    wa_link = f"https://wa.me/{lead['phone']}?text={quote(lead['pitch'])}"
                    act2.link_button("💬", wa_link, help="Open WhatsApp", use_container_width=True)
                else:
                    act2.caption("—")
                if act3.button("✏️", key=f"ed_{lead['id']}", help="Edit website/phone", use_container_width=True):
                    st.session_state.edit_domain_id = lead["id"]
                    st.rerun()
                if act4.button("🔄", key=f"rf_{lead['id']}", help="Re-check Google", use_container_width=True):
                    if st.session_state.serper_key_val.strip():
                        ep, ed = enrich_business_info(st.session_state.serper_key_val, lead["name"], lead["city"])
                        if ep != "Not Listed":
                            update_lead_field(lead["id"], "phone", ep)
                        if ed:
                            update_lead_field(lead["id"], "domain", ed)
                            update_lead_field(lead["id"], "gap", "🌐 Has Website")
                        else:
                            update_lead_field(lead["id"], "domain", "")
                            update_lead_field(lead["id"], "gap", "🔥 No Website")
                        sync_branch_domains_db()
                        st.rerun()

# ---------------- CLEAR DB UTILITY ----------------
st.write("")
if st.button("🗑️ Clear All Leads (Reset SQLite DB)"):
    clear_all_leads()
    st.rerun()

st.markdown("""
<div class="nexora-footer">
    <strong>Nexora Suite</strong> • 20 Sindh Cities B2B Lead Generation &amp; SQLite CRM • Safe Limit: 25 Messages/Day
</div>
""", unsafe_allow_html=True)
