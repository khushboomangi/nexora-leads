# Nexora Leads

Part of the **Nexora Suite**, **Nexora Leads** is a B2B lead generation, CRM tracking, and Roman Urdu outreach dashboard built for Sindh, Pakistan.

## Target Market & Scope
- **Regions:** 20 cities across Sindh (including Nawabshah, Hyderabad, Karachi, Sukkur, Larkana, Mirpurkhas, Khairpur, Jamshoro, Moro, Dadu, and more).
- **Target Businesses:** Local restaurants, clinics, and pharmacies.
- **Offer Presets:**
  - Restaurant Ordering App
  - Nexora Clinic Management System
  - SmartStock Inventory & POS

## Key Features
- Google Maps business discovery via **Serper.dev API** (with mock/demo fallback mode).
- AI-assisted Roman Urdu and English WhatsApp pitch generation via **Google Gemini API**.
- Lead status funnel (`New`, `Message Sent`, `Called`, `Demo Booked`, `Closed / Won`), follow-up tracking, and inline notes.
- Daily outreach counter (`25/day` safe limit) and direct `wa.me` links.
- CSV export for lead lists.

## Deployment on Streamlit Cloud
1. Add `app.py` and `requirements.txt` to this repository.
2. Open Streamlit Cloud (`share.streamlit.io`) and select this repository with `app.py` as the main file.
3. Add your keys under **Settings > Secrets**:
   ```toml
   SERPER_API_KEY = "your_serper_api_key"
   GEMINI_API_KEY = "your_gemini_api_key"
