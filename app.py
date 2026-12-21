import re
import sqlite3
from datetime import date, datetime
from urllib.parse import quote, urlparse

import pandas as pd
import requests
import streamlit as st
from google import genai

st.set_page_config(page_title="Nexora Leads — Split Inbox", page_icon="💜", layout="wide")

DB_PATH = "nexora_leads.db"

# ---------------- SPLIT-VIEW SAAS CSS (NO SIDEBAR) ----------------
st.markdown("""
<style>
    [data-testid="stSidebar"] { display: none; }
    [data-testid="collapsedControl"] { display: none; }
    .block-container {
        padding-top: 0.9rem;
        padding-bottom: 1.6rem;
        max-width: 1440px;
    }
    .topbar {
        background: linear-gradient(125deg, #220020 0%, #4E004B 55%, #750071 100%);
        border-radius: 18px;
        padding: 16px 22px;
        color: #FFFFFF;
        margin-bottom: 12px;
        box-shadow: 0 10px 26px rgba(78, 0, 75, 0.22);
    }
    .topbar-row {
        display: flex; justify-content: space-between; align-items: center;
        flex-wrap: wrap; gap: 12px; margin-bottom: 12px;
    }
    .brand-title { font-size: 1.45rem; font-weight: 800; margin: 0; }
    .pill {
        background: rgba(255,255,255,0.16); border: 1px solid rgba(255,255,255,0.26);
        padding: 3px 10px; border-radius: 999px; font-size: 0.72rem; font-weight: 700;
    }
    .kpi-strip {
        display: grid; grid-template-columns: repeat(5, minmax(120px, 1fr)); gap: 10px;
    }
    .kpi-box {
        background: rgba(255,255,255,0.09); border: 1px solid rgba(255,255,255,0.16);
        border-radius: 12px; padding: 9px 12px;
    }
    .kpi-lbl { font-size: 0.72rem; opacity: 0.85; font-weight: 600; }
    .kpi-val { font-size: 1.35rem; font-weight: 800; line-height: 1.15; }
    .pane-header {
        background: #FAF5FA; border: 1px solid #E6CCE5; border-radius: 12px;
        padding: 10px 14px; margin-bottom: 10px;
        display: flex; justify-content: space-between; align-items: center;
    }
    .detail-card {
        background: #FFFFFF; border: 1px solid #E6CCE5; border-radius: 16px;
        padding: 18px 20px; box-shadow: 0 4px 16px rgba(78, 0, 75, 0.05);
    }
    .badge-cat {
        background: #F3E5F2; color: #4E004B; padding: 3px 9px;
        border-radius: 999px; font-size: 0.73rem; font-weight: 700; display: inline-block;
    }
    .badge-hot {
        background: #FEF3C7; color: #92400E; border: 1px solid #FDE68A;
        padding: 3px 9px; border-radius: 999px; font-size: 0.73rem; font-weight: 700; display: inline-block;
    }
    .badge-web {
        background: #E0F2FE; color: #075985; border: 1px solid #BAE6FD;
        padding: 3px 9px; border-radius: 999px; font-size: 0.73rem; font-weight: 700; display: inline-block;
    }
    .badge-phone {
        background: #F5F3FF; color: #4C1D95; border: 1px solid #DDD6FE;
        padding: 4px 10px; border-radius: 999px; font-size: 0.8rem; font-weight: 700; display: inline-block;
    }
    .stButton>button {
        background: linear-gradient(135deg, #4E004B 0%, #6E006A 100%);
        color: #FFFFFF; border: none; border-radius: 10px; font-weight: 700;
    }
    .stButton>button:hover {
        background: linear-gradient(135deg, #6E006A 0%, #4E004B 100%);
        color: #FFFFFF;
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

# ---------------- SQLITE HELPERS ----------------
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
            seed = [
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
            """, seed)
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

# ---------------- DOMAIN & SCRAPER HELPERS ----------------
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
        if any(host == d or host.endswith("." + d) for d in BLOCKED_DOMAINS):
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
    clean_dom = re.sub(r"[^a-z0-9]", "", domain.split(".")[0].lower())
    words = brand_keywords(title)
    return bool(words) and any(w in clean_dom for w in words)

def fallback_pitch(name: str, city: str, category: str, has_site: bool) -> str:
    if category == "Bakery & Cafe":
        return (
            f"Assalam-o-Alaikum {name} team! {city} mein custom cake orders aur daily pre-bookings ko "
            f"fast aur error-free banane ke liye humara Bakery Pre-Order System madad karta hai. Demo link bhej doon?"
            if has_site else
            f"Assalam-o-Alaikum {name} team! {city} mein aapki bakery Google par dekhi — "
            f"abhi aapki apni pre-order website live nahi hai. Humara Bakery Pre-Order App custom cake orders "
            f"aur daily menu ko seedha WhatsApp par manage karta hai. Kya 2-min demo dekhna chahenge?"
        )
    offer = CATEGORY_CONFIG.get(category, CATEGORY_CONFIG["Restaurant"])["offer"]
    return (
        f"Assalam-o-Alaikum {name} team! {city} mein aapke business ke liye humara {offer} "
        f"staff ka time bachata hai. Kya main aapko chota sa live demo link bhej doon?"
        if has_site else
        f"Assalam-o-Alaikum {name} team! {city} mein aapka business Google Maps par dekha — "
        f"abhi aapki apni website/system live nahi hai. Humara {offer} aapke daily records aur orders ko "
        f"fast aur error-free banata hai. Kya aap 2-minute free demo dekhna chahenge?"
    )

def generate_ai_pitch(gemini_key: str, name: str, city: str, category: str, gap: str) -> str:
    key = gemini_key.strip()
    has_site = "Has Website" in gap
    if not key:
        return fallback_pitch(name, city, category, has_site)
    offer = CATEGORY_CONFIG.get(category, CATEGORY_CONFIG["Restaurant"])["offer"]
    try:
        client = genai.Client(api_key=key)
        prompt = (
            f"Write a short, polite B2B WhatsApp outreach message (under 55 words) in natural Roman Urdu + English "
            f"for '{name}' ({category}) in {city}, Sindh. Product: {offer}. Online status: {gap}. "
            f"Start with 'Assalam-o-Alaikum' and ask for a quick demo."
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

total_count = len(all_leads)
hot_count = sum(1 for x in all_leads if "No Website" in x["gap"])
due_today_count = sum(1 for x in all_leads if x.get("follow_up") == today_str)
won_count = sum(1 for x in all_leads if x["status"] == "Closed / Won")

# ---------------- TOP HEADER + KPIs + WA PROGRESS ----------------
st.markdown(f"""
<div class="topbar">
    <div class="topbar-row">
        <div style="display:flex; align-items:center; gap:10px; flex-wrap:wrap;">
            <span style="font-size:1.5rem;">💬</span>
            <h1 class="brand-title">Nexora Leads</h1>
            <span class="pill">SPLIT INBOX CRM</span>
            <span class="pill">SQLite Persistent</span>
        </div>
        <div style="min-width:220px;">
            <div style="display:flex; justify-content:space-between; font-size:0.78rem; font-weight:700; margin-bottom:4px;">
                <span>Daily WhatsApp Quota</span>
                <span>{wa_sent_today} / {DAILY_LIMIT}</span>
            </div>
        </div>
    </div>
    <div class="kpi-strip">
        <div class="kpi-box"><div class="kpi-lbl">Total Leads</div><div class="kpi-val">{total_count}</div></div>
        <div class="kpi-box"><div class="kpi-lbl">Hot (No Web)</div><div class="kpi-val" style="color:#FDE68A;">{hot_count}</div></div>
        <div class="kpi-box"><div class="kpi-lbl">Due Today</div><div class="kpi-val">{due_today_count}</div></div>
        <div class="kpi-box"><div class="kpi-lbl">WA Sent</div><div class="kpi-val">{wa_sent_today}</div></div>
        <div class="kpi-box"><div class="kpi-lbl">Closed / Won</div><div class="kpi-val">{won_count}</div></div>
    </div>
</div>
""", unsafe_allow_html=True)
st.progress(min(wa_sent_today / DAILY_LIMIT, 1.0))

# ---------------- COMPACT SCRAPER & MANUAL DRAWER ----------------
with st.expander("⚡ Scraper, API Keys & Add Lead", expanded=not bool(st.session_state.serper_key_val.strip())):
    k1, k2, k3, k4 = st.columns([2, 2, 0.9, 0.9])
    st.session_state.serper_key_val = k1.text_input("Serper.dev API Key", value=st.session_state.serper_key_val, type="password")
    st.session_state.gemini_key_val = k2.text_input("Gemini API Key (Optional)", value=st.session_state.gemini_key_val, type="password")
    with k3:
        st.write("")
        if st.button("+1 WA", use_container_width=True):
            set_wa_today(wa_sent_today + 1)
            st.rerun()
    with k4:
        st.write("")
        if st.button("Reset WA", use_container_width=True):
            set_wa_today(0)
            st.rerun()

    s_city, s_cat, s_kw, s_enrich, s_btn = st.columns([1.2, 1.3, 2, 1.1, 1.4])
    scrape_city = s_city.selectbox("City", SINDH_CITIES, key="sc_city")
    scrape_cat = s_cat.selectbox("Category", CATEGORIES, key="sc_cat")
    scrape_kw = s_kw.text_input("Keyword (optional)", placeholder=CATEGORY_CONFIG[scrape_cat]["keyword"])
    auto_enrich = s_enrich.checkbox("Deep lookup", value=True)
    with s_btn:
        st.write("")
        run_scrape = st.button("🚀 Scrape Leads", use_container_width=True)

    if run_scrape:
        if not st.session_state.serper_key_val.strip():
            st.warning("Serper.dev API key daalein.")
        else:
            kw = scrape_kw.strip() or CATEGORY_CONFIG[scrape_cat]["keyword"]
            with st.spinner(f"{scrape_city} mein '{scrape_cat}' scan ho raha hai..."):
                places, err = fetch_serper_places(st.session_state.serper_key_val, f"{kw} in {scrape_city}, Sindh, Pakistan")
            if err:
                st.error(err)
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
                    if auto_enrich and (phone == "Not Listed" or not is_whatsapp_mobile(phone) or not dom):
                        ep, ed = enrich_business_info(st.session_state.serper_key_val, title, scrape_city)
                        if is_whatsapp_mobile(ep) or (phone == "Not Listed" and ep != "Not Listed"):
                            phone = ep
                        if not dom and ed:
                            dom = ed
                    has_site = bool(dom)
                    insert_lead({
                        "name": title, "city": scrape_city, "category": scrape_cat,
                        "phone": phone, "domain": dom,
                        "gap": "🌐 Has Website" if has_site else "🔥 No Website",
                        "status": "New", "note": "Maps + Search verified" if auto_enrich else "Maps listing",
                        "pitch": fallback_pitch(title, scrape_city, scrape_cat, has_site),
                        "rating": float(p["rating"]) if p.get("rating") is not None else None,
                        "reviews": int(p["ratingCount"]) if p.get("ratingCount") is not None else None,
                        "maps_url": build_maps_url(title, scrape_city, p),
                        "follow_up": "",
                    })
                    existing.add(title.lower())
                    added += 1
                sync_branch_domains_db()
                st.success(f"{added} nayi leads add ho gayi hain!")
                st.rerun()

    with st.form("quick_manual_form", clear_on_submit=True):
        m1, m2, m3, m4, m5 = st.columns([2, 1.1, 1.2, 1.2, 1.2])
        mn = m1.text_input("Manual Business Name", placeholder="e.g. Black & Brown Bakery")
        mc = m2.selectbox("City", SINDH_CITIES, key="m_city")
        mk = m3.selectbox("Category", CATEGORIES, key="m_cat")
        mp = m4.text_input("Phone", placeholder="03122666212")
        md = m5.text_input("Domain (optional)", placeholder="piatto.com.pk")
        if st.form_submit_button("➕ Save Manual Lead"):
            if mn.strip():
                cd = extract_clean_domain(md)
                has_s = bool(cd)
                insert_lead({
                    "name": mn.strip(), "city": mc, "category": mk,
                    "phone": clean_pk_phone(mp), "domain": cd,
                    "gap": "🌐 Has Website" if has_s else "🔥 No Website",
                    "status": "New", "note": "Manual entry",
                    "pitch": fallback_pitch(mn.strip(), mc, mk, has_s),
                    "maps_url": build_maps_url(mn.strip(), mc), "follow_up": "",
                })
                sync_branch_domains_db()
                st.rerun()

# ---------------- FILTER BAR ----------------
f1, f2, f3, f4, f5 = st.columns([2.1, 1.2, 1.2, 1.2, 1.0])
search_q = f1.text_input("Search", value="", placeholder="Search name, city, phone, note...", label_visibility="collapsed")
f_cat = f2.selectbox("Category Filter", ["All Categories"] + CATEGORIES, label_visibility="collapsed")
f_city = f3.selectbox("City Filter", ["All Cities"] + SINDH_CITIES, label_visibility="collapsed")
f_gap = f4.selectbox("Website Filter", ["All", "🔥 No Website", "🌐 Has Website"], label_visibility="collapsed")
f_due = f5.selectbox("Due Filter", ["All Dates", "📅 Due Today"], label_visibility="collapsed")

q = search_q.strip().lower()
filtered = []
for x in all_leads:
    if f_cat != "All Categories" and x["category"] != f_cat:
        continue
    if f_city != "All Cities" and x["city"] != f_city:
        continue
    if f_gap != "All" and f_gap not in x["gap"]:
        continue
    if f_due == "📅 Due Today" and x.get("follow_up") != today_str:
        continue
    if q and q not in f"{x['name']} {x['city']} {x['category']} {x['phone']} {x.get('domain','')} {x['note']}".lower():
        continue
    filtered.append(x)

if filtered and st.session_state.selected_lead_id not in {x["id"] for x in filtered}:
    st.session_state.selected_lead_id = filtered[0]["id"]

# ---------------- SPLIT-VIEW INBOX (LEFT LIST / RIGHT DETAIL) ----------------
left_col, right_col = st.columns([1.05, 1.55], gap="medium")

with left_col:
    st.markdown(f"<div class='pane-header'><strong>Inbox ({len(filtered)})</strong><span class='badge-cat'>Click to open</span></div>", unsafe_allow_html=True)
    if not filtered:
        st.info("Koi lead match nahi hui.")
    else:
        with st.container(height=620):
            for lead in filtered:
                is_sel = lead["id"] == st.session_state.selected_lead_id
                rt = f"⭐ {lead['rating']:.1f}" if lead.get("rating") else ""
                lbl = f"{'▶ ' if is_sel else ''}{lead['name']}  •  {lead['city']} {rt}"
                if st.button(lbl, key=f"sel_{lead['id']}", use_container_width=True):
                    st.session_state.selected_lead_id = lead["id"]
                    st.rerun()
                st.caption(f"{lead['category']}  |  {lead['gap']}  |  {lead['status']}")
                st.divider()

with right_col:
    selected = next((x for x in filtered if x["id"] == st.session_state.selected_lead_id), None)
    if not selected:
        st.info("Left list mein se koi lead select karein.")
    else:
        rt_txt = f"⭐ {selected['rating']:.1f} ({selected['reviews']} reviews)" if selected.get("rating") and selected.get("reviews") else (f"⭐ {selected['rating']:.1f}" if selected.get("rating") else "No rating")
        gap_cls = "badge-web" if "Has Website" in selected["gap"] else "badge-hot"
        maps_href = selected.get("maps_url") or build_maps_url(selected["name"], selected["city"])

        st.markdown(f"""
        <div class="detail-card">
            <div style="display:flex; justify-content:space-between; align-items:flex-start; gap:10px; flex-wrap:wrap;">
                <div>
                    <h2 style="margin:0; font-size:1.35rem; color:#240022;">{selected['name']}</h2>
                    <div style="font-size:0.84rem; color:#5C3A5A; margin-top:3px;">
                        📍 {selected['city']}, Sindh • {rt_txt} • <a href="{maps_href}" target="_blank">Open Maps ↗</a>
                    </div>
                </div>
                <div style="display:flex; gap:6px; align-items:center;">
                    <span class="badge-cat">{selected['category']}</span>
                    <span class="{gap_cls}">{selected['gap']}</span>
                </div>
            </div>
            <div style="margin-top:10px;">
                <span class="badge-phone">📞 {selected['phone']}</span>
                {f"<span style='margin-left:8px; font-size:0.84rem; color:#075985;'>🌐 {selected['domain']}</span>" if selected.get('domain') else ""}
            </div>
        </div>
        """, unsafe_allow_html=True)

        st.write("")
        d1, d2, d3 = st.columns([1.2, 1.2, 1.6])
        new_st = d1.selectbox("Status", STATUS_OPTIONS, index=STATUS_OPTIONS.index(selected["status"]) if selected["status"] in STATUS_OPTIONS else 0, key=f"dst_{selected['id']}")
        if new_st != selected["status"]:
            update_lead_field(selected["id"], "status", new_st)
            st.rerun()

        cur_dt = parse_date_safe(selected.get("follow_up", ""))
        new_dt = d2.date_input("Follow-Up Date", value=cur_dt, key=f"ddt_{selected['id']}")
        new_dt_str = str(new_dt) if new_dt else ""
        if new_dt_str != (selected.get("follow_up") or ""):
            update_lead_field(selected["id"], "follow_up", new_dt_str)

        new_nt = d3.text_input("Follow-Up Note", value=selected["note"], key=f"dnt_{selected['id']}")
        if new_nt != selected["note"]:
            update_lead_field(selected["id"], "note", new_nt)

        with st.expander("✏️ Edit Website / Phone Override"):
            e1, e2, e3 = st.columns([2, 1.3, 1])
            ed_dom = e1.text_input("Domain (blank = No Website)", value=selected.get("domain", ""), key=f"edom_{selected['id']}")
            ed_ph = e2.text_input("Phone", value=selected.get("phone", ""), key=f"eph_{selected['id']}")
            with e3:
                st.write("")
                if st.button("Save", key=f"esave_{selected['id']}", use_container_width=True):
                    cd = extract_clean_domain(ed_dom)
                    update_lead_field(selected["id"], "domain", cd)
                    update_lead_field(selected["id"], "gap", "🌐 Has Website" if cd else "🔥 No Website")
                    update_lead_field(selected["id"], "phone", clean_pk_phone(ed_ph))
                    st.rerun()

        st.markdown("#### ✨ WhatsApp Pitch")
        pitch_txt = st.text_area("Message", value=selected["pitch"], height=105, label_visibility="collapsed", key=f"pt_{selected['id']}")
        if pitch_txt != selected["pitch"]:
            update_lead_field(selected["id"], "pitch", pitch_txt)

        a1, a2, a3, a4 = st.columns([1.2, 1.2, 1.2, 0.8])
        if a1.button("🔄 AI Rewrite", use_container_width=True):
            np = generate_ai_pitch(st.session_state.gemini_key_val, selected["name"], selected["city"], selected["category"], selected["gap"])
            update_lead_field(selected["id"], "pitch", np)
            st.rerun()
        if a2.button("✅ Pitch Sent", use_container_width=True):
            update_lead_field(selected["id"], "status", "Pitch Sent")
            set_wa_today(wa_sent_today + 1)
            st.rerun()
        if is_whatsapp_mobile(selected["phone"]):
            a3.link_button("💬 Open WA ↗", f"https://wa.me/{selected['phone']}?text={quote(pitch_txt)}", use_container_width=True)
        else:
            a3.button("No WA", disabled=True, use_container_width=True)
        if a4.button("🔍", help="Re-check Google", use_container_width=True):
            if st.session_state.serper_key_val.strip():
                ep, ed = enrich_business_info(st.session_state.serper_key_val, selected["name"], selected["city"])
                if ep != "Not Listed":
                    update_lead_field(selected["id"], "phone", ep)
                update_lead_field(selected["id"], "domain", ed)
                update_lead_field(selected["id"], "gap", "🌐 Has Website" if ed else "🔥 No Website")
                sync_branch_domains_db()
                st.rerun()

        st.write("")
        b_del, b_exp, b_clr = st.columns([1, 1, 1.2])
        if b_del.button("🗑️ Delete Lead", use_container_width=True):
            delete_lead(selected["id"])
            st.session_state.selected_lead_id = None
            st.rerun()
        df_csv = pd.DataFrame(all_leads)
        b_exp.download_button(
            "📥 Export CSV",
            data=df_csv.to_csv(index=False).encode("utf-8-sig") if not df_csv.empty else b"",
            file_name=f"nexora_leads_{date.today()}.csv",
            mime="text/csv",
            use_container_width=True,
        )
        if b_clr.button("⚠️ Reset All DB", use_container_width=True):
            clear_all_leads()
            st.session_state.selected_lead_id = None
            st.rerun()
