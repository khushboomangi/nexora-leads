import re
import sqlite3
from datetime import date, datetime
from urllib.parse import quote, urlparse

import pandas as pd
import requests
import streamlit as st
from google import genai

st.set_page_config(page_title="Nexora Leads — Split Inbox CRM", page_icon="💜", layout="wide")

DB_PATH = "nexora_leads.db"
DAILY_LIMIT = 25

# ---------------- CUSTOM CSS (NO SIDEBAR, SPLIT-VIEW SAAS CRM) ----------------
st.markdown("""
<style>
    [data-testid="stSidebar"] { display: none; }
    [data-testid="collapsedControl"] { display: none; }
    .block-container {
        padding-top: 1rem;
        padding-bottom: 2rem;
        max-width: 1440px;
    }
    .nexora-topbar {
        background: linear-gradient(135deg, #240022 0%, #4E004B 55%, #750071 100%);
        border-radius: 18px;
        padding: 18px 24px;
        color: #FFFFFF;
        margin-bottom: 14px;
        box-shadow: 0 12px 28px rgba(78, 0, 75, 0.22);
        display: flex;
        justify-content: space-between;
        align-items: center;
        flex-wrap: wrap;
        gap: 14px;
    }
    .brand-row { display: flex; align-items: center; gap: 12px; }
    .brand-box {
        width: 42px; height: 42px; border-radius: 12px;
        background: rgba(255,255,255,0.16);
        border: 1px solid rgba(255,255,255,0.28);
        display: flex; align-items: center; justify-content: center;
        font-size: 20px;
    }
    .brand-title { font-size: 1.55rem; font-weight: 800; margin: 0; line-height: 1.1; }
    .brand-sub { font-size: 0.84rem; opacity: 0.88; margin-top: 3px; }
    .stat-strip {
        display: flex; gap: 10px; flex-wrap: wrap; align-items: center;
    }
    .stat-pill {
        background: rgba(255,255,255,0.13);
        border: 1px solid rgba(255,255,255,0.24);
        border-radius: 999px;
        padding: 6px 13px;
        font-size: 0.78rem;
        font-weight: 700;
    }
    .pane-card {
        background: #FFFFFF;
        border: 1px solid #EAD7E9;
        border-radius: 16px;
        padding: 16px;
        box-shadow: 0 4px 16px rgba(78, 0, 75, 0.05);
    }
    .detail-header {
        background: #FAF4FA;
        border: 1px solid #E6CCE5;
        border-radius: 14px;
        padding: 14px 18px;
        margin-bottom: 14px;
    }
    .badge-cat {
        background: #F3E5F2; color: #4E004B; padding: 3px 10px;
        border-radius: 999px; font-size: 0.74rem; font-weight: 700; display: inline-block;
    }
    .badge-hot {
        background: #FEF3C7; color: #92400E; border: 1px solid #FDE68A;
        padding: 3px 10px; border-radius: 999px; font-size: 0.74rem; font-weight: 700; display: inline-block;
    }
    .badge-web {
        background: #E0F2FE; color: #075985; border: 1px solid #BAE6FD;
        padding: 3px 10px; border-radius: 999px; font-size: 0.74rem; font-weight: 700; display: inline-block;
    }
    .kanban-col {
        background: #FAF5FA;
        border: 1px solid #E6CCE5;
        border-radius: 14px;
        padding: 12px;
        min-height: 260px;
    }
    .kanban-card {
        background: #FFFFFF;
        border: 1px solid #EAD7E9;
        border-radius: 10px;
        padding: 10px 12px;
        margin-bottom: 8px;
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
        margin-top: 22px; padding: 12px; border-top: 1px solid #E6CCE5;
        text-align: center; color: #5C3A5A; font-size: 0.82rem;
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
                    4.4, 85, build_maps_url("Mohsin Medicare Center", "Nawabshah"), ""
                ),
                (
                    "Zaiqa Biryani & BBQ House", "Nawabshah", "Restaurant",
                    "923013815237", "", "🔥 No Website", "Pitch Sent", "Sakrand Road branch",
                    fallback_pitch("Zaiqa Biryani & BBQ House", "Nawabshah", "Restaurant", False),
                    4.2, 64, build_maps_url("Zaiqa Biryani & BBQ House", "Nawabshah"), str(date.today())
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

def delete_lead(lead_id: int):
    with get_conn() as conn:
        conn.execute("DELETE FROM leads WHERE id = ?", (lead_id,))
        conn.commit()

def clear_all_leads():
    with get_conn() as conn:
        conn.execute("DELETE FROM leads")
        conn.commit()

# ---------------- SERPER SCRAPER ----------------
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

# ---------------- INIT ----------------
init_db()
if "selected_lead_id" not in st.session_state:
    st.session_state.selected_lead_id = None
if "serper_key_val" not in st.session_state:
    st.session_state.serper_key_val = get_secret("SERPER_API_KEY")
if "gemini_key_val" not in st.session_state:
    st.session_state.gemini_key_val = get_secret("GEMINI_API_KEY")

all_leads = fetch_all_leads()
wa_sent_today = get_wa_today()
today_str = str(date.today())
hot_count = sum(1 for x in all_leads if "No Website" in x["gap"])
due_today_count = sum(1 for x in all_leads if x.get("follow_up") == today_str)
won_count = sum(1 for x in all_leads if x["status"] == "Closed / Won")

# ---------------- TOP HEADER & DAILY PROGRESS ----------------
st.markdown(f"""
<div class="nexora-topbar">
    <div class="brand-row">
        <div class="brand-box">💜</div>
        <div>
            <h1 class="brand-title">Nexora Leads</h1>
            <div class="brand-sub">Split-View B2B Outreach CRM • 20 Sindh Cities • SQLite Persistent</div>
        </div>
    </div>
    <div class="stat-strip">
        <span class="stat-pill">🗄️ {len(all_leads)} Leads</span>
        <span class="stat-pill">🔥 {hot_count} Hot</span>
        <span class="stat-pill">📅 {due_today_count} Due Today</span>
        <span class="stat-pill">🏆 {won_count} Won</span>
        <span class="stat-pill">🛡️ WA {wa_sent_today}/{DAILY_LIMIT}</span>
    </div>
</div>
""", unsafe_allow_html=True)

st.progress(min(wa_sent_today / DAILY_LIMIT, 1.0), text=f"Daily WhatsApp Safety Quota: {wa_sent_today} / {DAILY_LIMIT} sent today")

# ---------------- 3 TOP-NAV TABS ----------------
tab_inbox, tab_scraper, tab_pipeline = st.tabs([
    "📥 Outreach Inbox (Split View)",
    "🔍 Lead Scraper & Manual Add",
    "📋 Pipeline (Kanban)",
])

# ================= TAB 1: SPLIT-VIEW INBOX =================
with tab_inbox:
    f1, f2, f3, f4, f5 = st.columns([1.4, 1.3, 1.3, 1.3, 2.2])
    cat_f = f1.selectbox("Category", ["All Categories"] + CATEGORIES, key="in_cat")
    city_f = f2.selectbox("City", ["All 20 Cities"] + SINDH_CITIES, key="in_city")
    gap_f = f3.selectbox("Website", ["All Leads", "🔥 No Website Only", "🌐 Has Website Only"], key="in_gap")
    due_f = f4.selectbox("Follow-Up", ["All Dates", "📅 Due Today", "⏰ Overdue / Today"], key="in_due")
    q_f = f5.text_input("Search lead", placeholder="Business name, phone, city...", key="in_q")

    filtered = []
    ql = q_f.strip().lower()
    for lead in all_leads:
        if cat_f != "All Categories" and lead["category"] != cat_f:
            continue
        if city_f != "All 20 Cities" and lead["city"] != city_f:
            continue
        if gap_f == "🔥 No Website Only" and "No Website" not in lead["gap"]:
            continue
        if gap_f == "🌐 Has Website Only" and "Has Website" not in lead["gap"]:
            continue
        if due_f == "📅 Due Today" and lead.get("follow_up") != today_str:
            continue
        if due_f == "⏰ Overdue / Today":
            fd = parse_date_safe(lead.get("follow_up", ""))
            if not fd or fd > date.today():
                continue
        if ql:
            blob = f"{lead['name']} {lead['city']} {lead['category']} {lead['phone']} {lead.get('domain', '')} {lead['note']}".lower()
            if ql not in blob:
                continue
        filtered.append(lead)

    if not filtered:
        st.info("Is filter ke mutabiq koi lead nahi mili. **Lead Scraper** tab se nayi leads add karein.")
    else:
        if st.session_state.selected_lead_id not in {x["id"] for x in filtered}:
            st.session_state.selected_lead_id = filtered[0]["id"]

        left_col, right_col = st.columns([1.15, 1.85], gap="large")

        with left_col:
            st.markdown(f"**Leads ({len(filtered)})**")
            with st.container(height=580, border=True):
                for lead in filtered:
                    is_sel = lead["id"] == st.session_state.selected_lead_id
                    prefix = "🟣 " if is_sel else "▫️ "
                    badge = "🔥" if "No Website" in lead["gap"] else "🌐"
                    label = f"{prefix}{lead['name']}  •  {badge} {lead['status']}"
                    if st.button(label, key=f"sel_{lead['id']}", use_container_width=True):
                        st.session_state.selected_lead_id = lead["id"]
                        st.rerun()
                    st.caption(f"📍 {lead['city']} | {lead['category']} | {lead['phone']}")

        with right_col:
            lead = next((x for x in filtered if x["id"] == st.session_state.selected_lead_id), filtered[0])
            rating_txt = f"⭐ {lead['rating']:.1f} ({lead['reviews']})" if lead.get("rating") and lead.get("reviews") else "Unrated"
            maps_href = lead.get("maps_url") or build_maps_url(lead["name"], lead["city"])
            gap_badge = "<span class='badge-web'>🌐 Has Website</span>" if "Has Website" in lead["gap"] else "<span class='badge-hot'>🔥 No Website</span>"

            st.markdown(f"""
            <div class="detail-header">
                <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
                    <h3 style="margin:0; color:#240022;">{lead['name']}</h3>
                    <div>
                        <span class="badge-cat">{lead['category']}</span>
                        {gap_badge}
                    </div>
                </div>
                <div style="margin-top:8px; font-size:0.86rem; color:#5C3A5A;">
                    📍 {lead['city']}, Sindh &nbsp;•&nbsp; {rating_txt} &nbsp;•&nbsp;
                    <a href="{maps_href}" target="_blank">Open Google Maps ↗</a>
                    {f" &nbsp;•&nbsp; 🌐 <strong>{lead['domain']}</strong>" if lead.get("domain") else ""}
                </div>
            </div>
            """, unsafe_allow_html=True)

            d1, d2, d3 = st.columns([1.2, 1.2, 1.2])
            new_st = d1.selectbox("Pipeline Status", STATUS_OPTIONS, index=STATUS_OPTIONS.index(lead["status"]) if lead["status"] in STATUS_OPTIONS else 0, key=f"d_st_{lead['id']}")
            if new_st != lead["status"]:
                update_lead_field(lead["id"], "status", new_st)
                st.rerun()

            cur_dt = parse_date_safe(lead.get("follow_up", ""))
            new_dt = d2.date_input("Follow-Up Date", value=cur_dt, key=f"d_dt_{lead['id']}")
            new_dt_str = str(new_dt) if new_dt else ""
            if new_dt_str != (lead.get("follow_up") or ""):
                update_lead_field(lead["id"], "follow_up", new_dt_str)

            new_ph_in = d3.text_input("Phone (923...)", value=lead["phone"], key=f"d_ph_{lead['id']}")
            if new_ph_in != lead["phone"]:
                update_lead_field(lead["id"], "phone", clean_pk_phone(new_ph_in))

            e1, e2 = st.columns([2.4, 1])
            new_dom_in = e1.text_input("Website Domain (blank = No Website)", value=lead.get("domain", ""), key=f"d_dom_{lead['id']}")
            if e2.button("💾 Save Site", key=f"save_dom_{lead['id']}", use_container_width=True):
                cd = extract_clean_domain(new_dom_in)
                update_lead_field(lead["id"], "domain", cd)
                update_lead_field(lead["id"], "gap", "🌐 Has Website" if cd else "🔥 No Website")
                st.rerun()

            new_note = st.text_input("CRM Note", value=lead["note"], placeholder="Owner name, call timing, objections...", key=f"d_nt_{lead['id']}")
            if new_note != lead["note"]:
                update_lead_field(lead["id"], "note", new_note)

            st.markdown("**✨ Outreach Pitch**")
            pitch_val = st.text_area("Pitch message", value=lead["pitch"], height=110, key=f"d_pi_{lead['id']}", label_visibility="collapsed")
            if pitch_val != lead["pitch"]:
                update_lead_field(lead["id"], "pitch", pitch_val)

            a1, a2, a3, a4 = st.columns([1.2, 1.2, 1.2, 0.8])
            if a1.button("🤖 Gemini Pitch", key=f"gen_{lead['id']}", use_container_width=True):
                np = generate_ai_pitch(st.session_state.gemini_key_val, lead["name"], lead["city"], lead["category"], lead["gap"])
                update_lead_field(lead["id"], "pitch", np)
                st.rerun()

            if a2.button("✅ Sent (+1 WA)", key=f"sent_{lead['id']}", use_container_width=True):
                update_lead_field(lead["id"], "status", "Pitch Sent")
                set_wa_today(wa_sent_today + 1)
                st.rerun()

            if is_whatsapp_mobile(lead["phone"]):
                wa_url = f"https://wa.me/{lead['phone']}?text={quote(pitch_val)}"
                a3.link_button("💬 WhatsApp ↗", wa_url, use_container_width=True)
            else:
                a3.button("No WA", disabled=True, use_container_width=True)

            if a4.button("🗑️", key=f"del_{lead['id']}", help="Delete lead", use_container_width=True):
                delete_lead(lead["id"])
                st.session_state.selected_lead_id = None
                st.rerun()

# ================= TAB 2: SCRAPER & MANUAL ADD =================
with tab_scraper:
    st.markdown('<div class="pane-card">', unsafe_allow_html=True)
    st.subheader("🔑 API Keys & Quota Controls")
    k1, k2, k3, k4 = st.columns([2.2, 2.2, 1, 1])
    st.session_state.serper_key_val = k1.text_input("Serper.dev API Key", value=st.session_state.serper_key_val, type="password")
    st.session_state.gemini_key_val = k2.text_input("Gemini API Key (Optional)", value=st.session_state.gemini_key_val, type="password")
    with k3:
        st.write("")
        if st.button("➕ 1 WA", use_container_width=True):
            set_wa_today(wa_sent_today + 1)
            st.rerun()
    with k4:
        st.write("")
        if st.button("↺ Reset WA", use_container_width=True):
            set_wa_today(0)
            st.rerun()

    st.divider()
    st.subheader("🚀 Run Google Maps Scraper")
    s1, s2, s3, s4 = st.columns([1.4, 1.5, 2.2, 1.2])
    sc_city = s1.selectbox("City", SINDH_CITIES, index=0)
    sc_cat = s2.selectbox("Category", CATEGORIES, index=0)
    sc_kw = s3.text_input("Search Keyword", value=CATEGORY_CONFIG[sc_cat]["keyword"])
    sc_enrich = s4.checkbox("Deep lookup", value=True)

    if st.button("🚀 Scrape & Save to SQLite", use_container_width=False):
        if not st.session_state.serper_key_val.strip():
            st.warning("Pehle Serper.dev API Key daalein.")
        else:
            with st.spinner(f"{sc_city} mein '{sc_cat}' scan ho raha hai..."):
                places, err = fetch_serper_places(st.session_state.serper_key_val, f"{sc_kw.strip()} in {sc_city}, Sindh, Pakistan")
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
                    dom = extract_clean_domain(p.get("website", ""))
                    if dom and not domain_matches_brand(dom, title):
                        dom = ""
                    if sc_enrich and (phone == "Not Listed" or not is_whatsapp_mobile(phone) or not dom):
                        ep, ed = enrich_business_info(st.session_state.serper_key_val, title, sc_city)
                        if is_whatsapp_mobile(ep) or (phone == "Not Listed" and ep != "Not Listed"):
                            phone = ep
                        if not dom and ed:
                            dom = ed
                    has_site = bool(dom)
                    insert_lead({
                        "name": title,
                        "city": sc_city,
                        "category": sc_cat,
                        "phone": phone,
                        "domain": dom,
                        "gap": "🌐 Has Website" if has_site else "🔥 No Website",
                        "status": "New",
                        "note": "Maps + Search verified" if sc_enrich else "Maps listing",
                        "pitch": fallback_pitch(title, sc_city, sc_cat, has_site),
                        "rating": float(p["rating"]) if p.get("rating") is not None else None,
                        "reviews": int(p["ratingCount"]) if p.get("ratingCount") is not None else None,
                        "maps_url": build_maps_url(title, sc_city, p),
                        "follow_up": "",
                    })
                    existing.add(title.lower())
                    added += 1
                sync_branch_domains_db()
                st.success(f"{added} nayi leads save ho gayi hain!")
                st.rerun()

    st.divider()
    st.subheader("➕ Add Manual Lead")
    with st.form("manual_form", clear_on_submit=True):
        m1, m2, m3, m4, m5 = st.columns([2, 1.2, 1.3, 1.3, 1.2])
        mn = m1.text_input("Business Name")
        mc = m2.selectbox("City", SINDH_CITIES, key="m_city")
        mcat = m3.selectbox("Category", CATEGORIES, key="m_cat")
        mp = m4.text_input("Phone", placeholder="03013815237")
        md = m5.text_input("Domain (optional)", placeholder="example.pk")
        if st.form_submit_button("Save Manual Lead") and mn.strip():
            cd = extract_clean_domain(md)
            insert_lead({
                "name": mn.strip(),
                "city": mc,
                "category": mcat,
                "phone": clean_pk_phone(mp),
                "domain": cd,
                "gap": "🌐 Has Website" if cd else "🔥 No Website",
                "status": "New",
                "note": "Manual entry",
                "pitch": fallback_pitch(mn.strip(), mc, mcat, bool(cd)),
                "maps_url": build_maps_url(mn.strip(), mc),
                "follow_up": "",
            })
            sync_branch_domains_db()
            st.rerun()

    c_exp, c_clr = st.columns([1, 1])
    df_exp = pd.DataFrame(all_leads)
    c_exp.download_button(
        "📥 Export CSV",
        data=df_exp.to_csv(index=False).encode("utf-8-sig") if not df_exp.empty else b"",
        file_name=f"nexora_leads_{today_str}.csv",
        mime="text/csv",
    )
    if c_clr.button("🗑️ Reset SQLite Database"):
        clear_all_leads()
        st.session_state.selected_lead_id = None
        st.rerun()
    st.markdown('</div>', unsafe_allow_html=True)

# ================= TAB 3: PIPELINE (KANBAN) =================
with tab_pipeline:
    cols = st.columns(len(STATUS_OPTIONS))
    for idx, st_name in enumerate(STATUS_OPTIONS):
        with cols[idx]:
            group = [x for x in all_leads if x["status"] == st_name]
            st.markdown(f'<div class="kanban-col"><strong>{st_name} ({len(group)})</strong><br><br>', unsafe_allow_html=True)
            for item in group[:15]:
                st.markdown(f"""
                <div class="kanban-card">
                    <strong>{item['name']}</strong><br>
                    <span style="font-size:0.76rem; color:#5C3A5A;">📍 {item['city']} • {item['category']}</span><br>
                    <span style="font-size:0.75rem;">📞 {item['phone']}</span>
                </div>
                """, unsafe_allow_html=True)
            st.markdown('</div>', unsafe_allow_html=True)

st.markdown("""
<div class="nexora-footer">
    <strong>Nexora Suite</strong> • Split-View B2B Outreach CRM • Safe WhatsApp Limit: 25/Day
</div>
""", unsafe_allow_html=True)
