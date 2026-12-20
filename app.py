import re
from datetime import date
from urllib.parse import quote, urlparse

import pandas as pd
import requests
import streamlit as st
from google import genai

st.set_page_config(page_title="Nexora Leads — Nexora Suite", page_icon="💜", layout="wide")

# ---------------- CUSTOM CSS (NEXORA #4E004B CRM THEME, NO SIDEBAR) ----------------
st.markdown("""
<style>
    [data-testid="stSidebar"] { display: none; }
    [data-testid="collapsedControl"] { display: none; }
    .block-container {
        padding-top: 1.1rem;
        padding-bottom: 2rem;
        max-width: 1400px;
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
        font-size: 0.74rem; font-weight: 700; letter-spacing: 0.4px; text-transform: uppercase;
    }
    .badge-cat {
        background: #F3E5F2; color: #4E004B; padding: 4px 10px;
        border-radius: 999px; font-size: 0.76rem; font-weight: 700; display: inline-block;
    }
    .badge-phone {
        background: #F5F3FF; color: #4C1D95; border: 1px solid #DDD6FE;
        padding: 4px 9px; border-radius: 999px; font-size: 0.76rem; font-weight: 700; display: inline-block;
    }
    .badge-landline {
        background: #F1F5F9; color: #334155; border: 1px solid #CBD5E1;
        padding: 4px 9px; border-radius: 999px; font-size: 0.75rem; font-weight: 700; display: inline-block;
    }
    .badge-hot {
        background: #FEF3C7; color: #92400E; border: 1px solid #FDE68A;
        padding: 4px 10px; border-radius: 999px; font-size: 0.75rem; font-weight: 700; display: inline-block;
    }
    .badge-web {
        background: #E0F2FE; color: #075985; border: 1px solid #BAE6FD;
        padding: 4px 10px; border-radius: 999px; font-size: 0.75rem; font-weight: 700; display: inline-block;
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

OFFER_DETAILS = {
    "Restaurant Ordering App": "Custom branded online ordering website + WhatsApp order alerts with zero commission fees.",
    "SmartStock Inventory & POS": "Fast billing, stock & expiry alerts, and daily profit tracking for shops, marts & pharmacies.",
    "Nexora Clinic System": "12-hour appointment slots, live token queue, patient reports & instant PDF prescriptions."
}

STATUS_OPTIONS = ["New", "Pitch Sent", "Replied", "Demo Booked", "Closed / Won", "Not Interested"]
GAP_OPTIONS = ["🔥 No Website", "🌐 Has Website"]

BLOCKED_DOMAINS = (
    "facebook.com", "fb.com", "fb.watch", "instagram.com", "foodpanda.pk",
    "foodpanda.com", "tiktok.com", "wa.me", "whatsapp.com", "youtube.com",
    "youtu.be", "linkedin.com", "twitter.com", "x.com", "linktr.ee",
    "bit.ly", "tinyurl.com", "google.com", "maps.google.com", "goo.gl",
    "yelp.com", "tripadvisor.com", "zomato.com", "daraz.pk", "olx.com.pk",
    "justdial.com", "hamariweb.com", "pakbiz.com", "lookup.pk"
)

STOP_WORDS = {
    "restaurant", "restaurants", "hotel", "cafe", "bakery", "clinic", "hospital",
    "pharmacy", "medical", "store", "mart", "center", "centre", "food", "foods",
    "nawabshah", "hyderabad", "karachi", "sukkur", "larkana", "sindh", "pakistan",
    "zero", "point", "vip", "road", "main", "branch", "the", "and", "of", "by", "new"
}

DAILY_LIMIT = 25

# ---------------- HELPER FUNCTIONS ----------------
def get_secret(name: str) -> str:
    try:
        return str(st.secrets.get(name, "")).strip()
    except Exception:
        return ""

def clean_pk_phone(raw: str) -> str:
    """Returns 923xxxxxxxxx for WhatsApp mobile, or formatted landline, or 'Not Listed'."""
    s = str(raw or "").strip()
    digits = "".join(c for c in s if c.isdigit())
    if not digits:
        return "Not Listed"
    if digits.startswith("0092"):
        digits = digits[2:]
    # Mobile normalization for WhatsApp
    if digits.startswith("03") and len(digits) == 11:
        return "92" + digits[1:]
    if digits.startswith("3") and len(digits) == 10:
        return "92" + digits
    if digits.startswith("923") and len(digits) == 12:
        return digits
    # Pakistani Landline (e.g. 0244-361234, 021-..., 022-...)
    if digits.startswith("0") and 9 <= len(digits) <= 11:
        return digits
    if digits.startswith("92") and 10 <= len(digits) <= 12:
        return "0" + digits[2:]
    return "Not Listed"

def is_whatsapp_mobile(phone: str) -> bool:
    return bool(phone and phone.startswith("923") and len(phone) == 12 and phone.isdigit())

def find_phone_in_text(text: str) -> str:
    # Prefer mobile 03xx / +92 3xx first
    mob = re.search(r"(?:\+?92|0092|0)?\s*3\d{2}[-\s]?\d{7}", text or "")
    if mob:
        res = clean_pk_phone(mob.group(0))
        if is_whatsapp_mobile(res):
            return res
    # Fallback to landline (02xx / 07xx etc.)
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

def fallback_pitch(name: str, city: str, offer: str, has_site: bool) -> str:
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

def generate_ai_pitch(gemini_key: str, name: str, city: str, offer: str, gap: str) -> str:
    key = gemini_key.strip()
    has_site = "Has Website" in gap
    if not key:
        return fallback_pitch(name, city, offer, has_site)
    try:
        client = genai.Client(api_key=key)
        prompt = (
            f"Write a short, polite B2B WhatsApp outreach message (under 55 words) in natural Roman Urdu + English "
            f"for '{name}' in {city}, Sindh. Product: {offer}. Online status: {gap}. "
            f"Start with 'Assalam-o-Alaikum', mention saving time and reducing manual errors, and ask for a quick demo."
        )
        res = client.models.generate_content(model="gemini-2.5-flash", contents=prompt)
        return (res.text or "").strip() or fallback_pitch(name, city, offer, has_site)
    except Exception:
        return fallback_pitch(name, city, offer, has_site)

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
    """Deep lookup via Serper /search for mobile/landline phone and official brand-matched website."""
    found_phone = "Not Listed"
    found_domain = ""
    try:
        resp = requests.post(
            "https://google.serper.dev/search",
            headers={"X-API-KEY": serper_key.strip(), "Content-Type": "application/json"},
            json={"q": f"{title} {city} contact number website", "gl": "pk", "hl": "en", "num": 6},
            timeout=15,
        )
        if resp.status_code != 200:
            return found_phone, found_domain
        data = resp.json()

        # 1. Knowledge Graph (most reliable)
        kg = data.get("knowledgeGraph") or {}
        if kg.get("phoneNumber"):
            p = clean_pk_phone(kg["phoneNumber"])
            if p != "Not Listed":
                found_phone = p
        if kg.get("website"):
            d = extract_clean_domain(kg["website"])
            if d:
                found_domain = d

        # 2. Organic results (phone from snippets + brand-matched official domain)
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

        return found_phone, found_domain
    except Exception:
        return found_phone, found_domain

def expand_search_queries(keyword: str, city: str) -> list[str]:
    """Automatically includes related terms so places like Piatto Bakery & Cafe aren't missed."""
    kw = keyword.strip().lower()
    queries = [f"{keyword.strip()} in {city}, Sindh, Pakistan"]
    if kw in ("restaurant", "restaurants", "food"):
        queries.append(f"cafe bakery in {city}, Sindh, Pakistan")
    elif kw in ("clinic", "clinics", "doctor"):
        queries.append(f"hospital medical center in {city}, Sindh, Pakistan")
    elif kw in ("pharmacy", "pharmacies", "medical store"):
        queries.append(f"medical store pharmacy in {city}, Sindh, Pakistan")
    return queries

def default_seed_leads() -> list[dict]:
    return [
        {
            "id": 1,
            "name": "Mohsin Medicare Center Nawabshah",
            "city": "Nawabshah",
            "category": "Clinic",
            "phone": "923173611146",
            "domain": "",
            "gap": "🔥 No Website",
            "status": "New",
            "note": "Seed lead",
            "pitch": fallback_pitch("Mohsin Medicare Center", "Nawabshah", "Nexora Clinic System", False),
        },
        {
            "id": 2,
            "name": "Zaiqa Biryani & BBQ House",
            "city": "Nawabshah",
            "category": "Restaurant",
            "phone": "923013815237",
            "domain": "",
            "gap": "🔥 No Website",
            "status": "Pitch Sent",
            "note": "Sakrand Road branch",
            "pitch": fallback_pitch("Zaiqa Biryani & BBQ House", "Nawabshah", "Restaurant Ordering App", False),
        },
    ]

# ---------------- SESSION STATE ----------------
if "leads" not in st.session_state:
    st.session_state.leads = default_seed_leads()
if "next_id" not in st.session_state:
    st.session_state.next_id = 3
if "wa_date" not in st.session_state or st.session_state.wa_date != str(date.today()):
    st.session_state.wa_date = str(date.today())
    st.session_state.wa_sent_today = 0
if "active_pitch_id" not in st.session_state:
    st.session_state.active_pitch_id = None
if "serper_key_val" not in st.session_state:
    st.session_state.serper_key_val = get_secret("SERPER_API_KEY")
if "gemini_key_val" not in st.session_state:
    st.session_state.gemini_key_val = get_secret("GEMINI_API_KEY")

# ---------------- COMPUTE KPI METRICS ----------------
all_leads = st.session_state.leads
total_count = len(all_leads)
hot_count = sum(1 for x in all_leads if "No Website" in x["gap"])
demos_count = sum(1 for x in all_leads if x["status"] == "Demo Booked")
won_count = sum(1 for x in all_leads if x["status"] == "Closed / Won")
mode_text = "🟢 Live API + Smart Sweep & Brand Check" if st.session_state.serper_key_val.strip() else "🟡 Sample Mode (Open API Setup Below)"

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
                        <span class="hero-pill">NEXORA SUITE — SINDH B2B OUTREACH</span>
                    </div>
                    <p class="hero-sub">20 Sindh Cities • Multi-Query Maps Sweep + Brand Website Verification + AI Pitch</p>
                </div>
            </div>
            <span class="mode-badge">{mode_text}</span>
        </div>
        <div style="text-align:right;">
            <span class="hero-pill">🛡️ WhatsApp: {st.session_state.wa_sent_today}/{DAILY_LIMIT} today</span>
        </div>
    </div>
    <div class="kpi-grid">
        <div class="kpi-glass">
            <div class="kpi-top"><span>Total Leads</span><span>🗄️</span></div>
            <div class="kpi-num">{total_count}</div>
            <div class="kpi-foot">Across 20 Sindh cities</div>
        </div>
        <div class="kpi-glass">
            <div class="kpi-top"><span>Hot Leads</span><span>🔥</span></div>
            <div class="kpi-num" style="color:#FDE68A;">{hot_count}</div>
            <div class="kpi-foot">No Website (High Priority)</div>
        </div>
        <div class="kpi-glass">
            <div class="kpi-top"><span>WhatsApp Sent Today</span><span>📲</span></div>
            <div class="kpi-num">{st.session_state.wa_sent_today}</div>
            <div class="kpi-foot">Safe cap: 25/day</div>
        </div>
        <div class="kpi-glass">
            <div class="kpi-top"><span>Demos Booked</span><span>📅</span></div>
            <div class="kpi-num">{demos_count}</div>
            <div class="kpi-foot">Live walkthroughs set</div>
        </div>
        <div class="kpi-glass">
            <div class="kpi-top"><span>Closed / Won</span><span>🏆</span></div>
            <div class="kpi-num">{won_count}</div>
            <div class="kpi-foot">Converted B2B clients</div>
        </div>
    </div>
</div>
""", unsafe_allow_html=True)

# ---------------- IN-PAGE API & SCRAPER CONTROLS ----------------
with st.expander("🔑 API Keys, Scraper Target & 25/Day WhatsApp Counter", expanded=not bool(st.session_state.serper_key_val.strip())):
    k1, k2, k3, k4 = st.columns([2, 2, 1, 1])
    st.session_state.serper_key_val = k1.text_input("Serper.dev API Key", value=st.session_state.serper_key_val, type="password")
    st.session_state.gemini_key_val = k2.text_input("Gemini API Key (Optional)", value=st.session_state.gemini_key_val, type="password")
    with k3:
        st.write("")
        if st.button("➕ 1 WA Sent", use_container_width=True):
            st.session_state.wa_sent_today += 1
            st.rerun()
    with k4:
        st.write("")
        if st.button("↺ Reset WA", use_container_width=True):
            st.session_state.wa_sent_today = 0
            st.rerun()

    t1, t2, t3, t4 = st.columns([1.4, 2, 1.3, 1.5])
    scrape_city = t1.selectbox("Scrape Target City", SINDH_CITIES, index=0)
    scrape_keyword = t2.text_input("Search Keyword (or exact business name)", value="restaurants")
    scrape_cat_label = t3.text_input("Category Label", value="Restaurant")
    auto_enrich = t4.checkbox("Deep lookup (Phone + Website)", value=True)

# ---------------- FILTER & ACTION CONTROLS ----------------
f1, f2, f3, f4 = st.columns([2, 1.4, 1.5, 1.3])
with f1:
    selected_offer = st.selectbox("Nexora Offer Preset", list(OFFER_DETAILS.keys()))
with f2:
    city_filter = st.selectbox("Sindh City", ["All 20 Cities"] + SINDH_CITIES)
with f3:
    gap_filter = st.selectbox("Website Filter", ["All Leads", "🔥 No Website Only", "🌐 Has Website Only"])
with f4:
    status_filter = st.selectbox("Status Filter", ["All"] + STATUS_OPTIONS)

s1, s2, a1, a2, a3 = st.columns([2.6, 1.2, 1.7, 1.2, 1.1])
with s1:
    search_q = st.text_input("Search Business, City, Phone or Note", placeholder="Clear to see all leads...")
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

# ---------------- RUN SERPER SCRAPER (MULTI-QUERY + BRAND ENRICHMENT) ----------------
if run_scrape:
    if not st.session_state.serper_key_val.strip():
        st.warning("Upar **API Keys** section mein apni **Serper.dev API Key** daalein.")
    else:
        queries = expand_search_queries(scrape_keyword, scrape_city)
        raw_places = []
        last_err = None
        with st.spinner(f"{scrape_city} mein '{scrape_keyword}' (aur related categories) scan ho rahi hain..."):
            for q_str in queries:
                pls, err = fetch_serper_places(st.session_state.serper_key_val, q_str)
                if err:
                    last_err = err
                else:
                    raw_places.extend(pls)

        if last_err and not raw_places:
            st.error(last_err)
        elif not raw_places:
            st.info("Koi naye results nahi mile. Keyword ya city change karke try karein.")
        else:
            existing_names = {x["name"].strip().lower() for x in st.session_state.leads}
            known_brand_domains: dict[str, str] = {}
            for item in st.session_state.leads:
                if item.get("domain"):
                    for w in brand_keywords(item["name"]):
                        known_brand_domains.setdefault(w, item["domain"])

            added = 0
            for p in raw_places:
                title = (p.get("title") or "").strip()
                if not title or title.lower() in existing_names:
                    continue

                raw_phone = p.get("phoneNumber") or p.get("phone") or ""
                phone = clean_pk_phone(raw_phone)
                if phone == "Not Listed":
                    phone = find_phone_in_text(f"{p.get('address', '')} {p.get('snippet', '')}")

                clean_domain = extract_clean_domain(p.get("website", ""))

                if auto_enrich and (phone == "Not Listed" or not is_whatsapp_mobile(phone) or not clean_domain):
                    extra_phone, extra_domain = enrich_business_info(st.session_state.serper_key_val, title, scrape_city)
                    if is_whatsapp_mobile(extra_phone) or (phone == "Not Listed" and extra_phone != "Not Listed"):
                        phone = extra_phone
                    if not clean_domain and extra_domain:
                        clean_domain = extra_domain

                if not clean_domain:
                    for w in brand_keywords(title):
                        if w in known_brand_domains:
                            clean_domain = known_brand_domains[w]
                            break

                has_site = bool(clean_domain)
                gap_label = "🌐 Has Website" if has_site else "🔥 No Website"
                pitch = fallback_pitch(title, scrape_city, selected_offer, has_site)

                st.session_state.leads.insert(0, {
                    "id": st.session_state.next_id,
                    "name": title,
                    "city": scrape_city,
                    "category": scrape_cat_label.strip() or scrape_keyword.title(),
                    "phone": phone,
                    "domain": clean_domain,
                    "gap": gap_label,
                    "status": "New",
                    "note": "Maps + Search verified" if auto_enrich else "Maps listing",
                    "pitch": pitch,
                })
                st.session_state.next_id += 1
                existing_names.add(title.lower())
                if clean_domain:
                    for w in brand_keywords(title):
                        known_brand_domains.setdefault(w, clean_domain)
                added += 1

            st.success(f"{added} nayi leads ({scrape_city}) add ho gayi hain!")
            st.rerun()

# ---------------- MANUAL LEAD FORM ----------------
if show_manual:
    with st.form("manual_lead_form", clear_on_submit=True):
        st.markdown("**➕ Nayi Manual Lead Add Karein**")
        mc1, mc2, mc3, mc4, mc5 = st.columns([2, 1.2, 1.2, 1.3, 1.2])
        m_name = mc1.text_input("Business Name", placeholder="e.g. Piatto Bakery & Cafe")
        m_city = mc2.selectbox("City", SINDH_CITIES)
        m_cat = mc3.text_input("Category", value="Restaurant")
        m_phone = mc4.text_input("Phone (03... or landline)", placeholder="03013815237")
        m_gap = mc5.selectbox("Online Gap", GAP_OPTIONS)
        m_note = st.text_input("Follow-up Note", placeholder="e.g. Owner se sham 5 baje baat karni hai")
        if st.form_submit_button("Save Lead"):
            if m_name.strip():
                clean_p = clean_pk_phone(m_phone)
                has_site_m = "Has Website" in m_gap
                st.session_state.leads.insert(0, {
                    "id": st.session_state.next_id,
                    "name": m_name.strip(),
                    "city": m_city,
                    "category": m_cat.strip() or "Business",
                    "phone": clean_p,
                    "domain": "",
                    "gap": m_gap,
                    "status": "New",
                    "note": m_note.strip(),
                    "pitch": fallback_pitch(m_name.strip(), m_city, selected_offer, has_site_m),
                })
                st.session_state.next_id += 1
                st.rerun()

# ---------------- FILTER LEADS ----------------
filtered_leads = []
q = search_q.strip().lower()
for lead in st.session_state.leads:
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
    if q:
        blob = f"{lead['name']} {lead['city']} {lead['category']} {lead['phone']} {lead.get('domain', '')} {lead['note']}".lower()
        if q not in blob:
            continue
    filtered_leads.append(lead)

# ---------------- ACTIVE OFFER STRIP ----------------
st.markdown(f"""
<div class="offer-strip">
    <div><strong>Active Offer:</strong> {selected_offer} — {OFFER_DETAILS[selected_offer]}</div>
    <div><span class="badge-cat">Showing {len(filtered_leads)} of {len(st.session_state.leads)} leads</span></div>
</div>
""", unsafe_allow_html=True)

# ---------------- AI PITCH EDITOR PANEL ----------------
if st.session_state.active_pitch_id is not None:
    target = next((x for x in st.session_state.leads if x["id"] == st.session_state.active_pitch_id), None)
    if target:
        with st.container(border=True):
            p_top1, p_top2 = st.columns([4, 1])
            p_top1.markdown(f"### ✨ AI Pitch Generator — {target['name']} ({target['city']})")
            if p_top2.button("✖ Close Pitch", use_container_width=True):
                st.session_state.active_pitch_id = None
                st.rerun()

            b_gen, b_wa = st.columns([1.4, 1.4])
            if b_gen.button("🔄 Regenerate with Gemini AI", use_container_width=True):
                target["pitch"] = generate_ai_pitch(st.session_state.gemini_key_val, target["name"], target["city"], selected_offer, target["gap"])
                st.rerun()

            edited_pitch = st.text_area("Edit Roman Urdu / English Pitch before sending:", value=target["pitch"], height=100)
            target["pitch"] = edited_pitch

            if is_whatsapp_mobile(target["phone"]):
                wa_direct = f"https://wa.me/{target['phone']}?text={quote(target['pitch'])}"
                b_wa.link_button("💬 Send on WhatsApp ↗", wa_direct, use_container_width=True)

# ---------------- CRM TABLE HEADER ----------------
st.markdown("""
<div class="table-head">
    <div style="display:grid; grid-template-columns: 2.1fr 0.85fr 1.2fr 1.4fr 1.2fr 1.3fr 2.15fr; gap:10px;">
        <div>Business Name &amp; City</div>
        <div>Category</div>
        <div>Phone</div>
        <div>Website Status</div>
        <div>Status</div>
        <div>Note</div>
        <div>Outreach Actions</div>
    </div>
</div>
""", unsafe_allow_html=True)

# ---------------- CRM ROWS ----------------
if not filtered_leads:
    st.info("Is filter ke mutabiq koi lead nahi mili. Search box clear karein ya 'All Leads' select karein.")
else:
    for lead in filtered_leads:
        with st.container(border=True):
            c1, c2, c3, c4, c5, c6, c7 = st.columns([2.1, 0.85, 1.2, 1.4, 1.2, 1.3, 2.15])
            with c1:
                st.markdown(f"**{lead['name']}**")
                st.caption(f"📍 {lead['city']}, Sindh")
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
                lead["status"] = new_status
            with c6:
                new_note = st.text_input(
                    "Note",
                    value=lead["note"],
                    key=f"nt_{lead['id']}",
                    label_visibility="collapsed",
                    placeholder="Add note...",
                )
                lead["note"] = new_note
            with c7:
                act1, act2, act3 = st.columns([1.1, 1.2, 0.7])
                if act1.button("✨ Pitch", key=f"ai_{lead['id']}", use_container_width=True):
                    st.session_state.active_pitch_id = lead["id"]
                    st.rerun()
                if is_whatsapp_mobile(lead["phone"]):
                    wa_link = f"https://wa.me/{lead['phone']}?text={quote(lead['pitch'])}"
                    act2.link_button("💬 WA", wa_link, use_container_width=True)
                else:
                    act2.caption("No WA")
                if act3.button("🔄", key=f"rf_{lead['id']}", help="Re-check Google for phone & website", use_container_width=True):
                    if st.session_state.serper_key_val.strip():
                        ep, ed = enrich_business_info(st.session_state.serper_key_val, lead["name"], lead["city"])
                        if ep != "Not Listed":
                            lead["phone"] = ep
                        if ed:
                            lead["domain"] = ed
                            lead["gap"] = "🌐 Has Website"
                        st.rerun()

# ---------------- CLEAR LIST UTILITY ----------------
st.write("")
if st.button("🗑️ Clear All Leads (Fresh Start)"):
    st.session_state.leads = []
    st.session_state.next_id = 1
    st.rerun()

st.markdown("""
<div class="nexora-footer">
    <strong>Nexora Suite</strong> • 20 Sindh Cities B2B Lead Generation &amp; WhatsApp CRM • Safe Limit: 25 Messages/Day
</div>
""", unsafe_allow_html=True)
