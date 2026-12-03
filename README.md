# TA/DA Bill Management System
**State Institute of Technical Teachers Training & Research (SITTTR), Kalamassery**

A full-stack web application built with **HTML5, CSS3, JavaScript, Bootstrap 5, Python Flask, ReportLab, and MySQL** for creating, validating, approving, printing, and exporting official A4 Landscape TA/DA bills.

---

## Features
- **Official A4 Landscape TA/DA Bill Form**:
  - Matches the official SITTTR Kalamassery TA/DA form layout with all 14 numbered columns (`Departure Station/Date/Time`, `Arrival Station/Date/Time`, `Distance (KM)`, `Mode of Journey Rail/Road`, `Fare (Rs)`, `Incidental Expenses (Rs)`, `DA for halt (Rs)`, `Total Amount (Rs)`, `Purpose of Journey`, `Remarks`).
  - Includes `TOTAL` row, journey certification (`performed` and `will perform`), receipt in figures & Indian English words, `Signature of the Officer`, Teacher `Signature`, and `Signature of Joint Director`.
- **Automatic Calculations & Validation**:
  - Road distance lookup via OpenStreetMap Nominatim + OSRM API with seamless manual distance fallback when offline.
  - Fare, Incidental Expenses, and DA for halt computed dynamically from Admin-configured `ta_da_rates` in MySQL (no hardcoded government rates), with manual override options where authorized.
- **Role-Based Panels**:
  - **Teacher Panel (Open Access — No Login Required)**: Save default Teacher Details, create/edit/delete drafts, add/edit/delete journey rows, preview live A4 landscape bill, submit for approval, track status, print, and download A4 Landscape PDF.
  - **Admin Panel (`/admin/login`)**: View all submitted bills, search by teacher name or bill number, approve/reject bills with remarks, view total expenditure, configure TA/DA rates, print, and download PDF.
- **Print & PDF Export**:
  - Dedicated `PRINT` (`@page { size: A4 landscape; }`) and `DOWNLOAD PDF` (server-side ReportLab A4 Landscape PDF) buttons without dashboard chrome.

---

## Folder Structure
```
ta/
├── backend/
│   ├── app.py                   # Flask app & REST APIs
│   ├── auth.py                  # bcrypt password hashing & role-based session guards
│   ├── calculations.py          # Distance API, Fare/DA calculations, Indian amount-in-words
│   ├── config.py                # MySQL & app configuration
│   ├── db.py                    # MySQL connection & schema initialization
│   ├── pdf_generator.py         # A4 Landscape ReportLab PDF generator
│   └── requirements.txt
├── frontend/
│   ├── templates/
│   │   ├── _official_bill_sheet.html
│   │   ├── admin_login.html
│   │   ├── admin_rates.html
│   │   ├── base.html
│   │   ├── bill_editor.html
│   │   ├── bill_view.html
│   │   ├── bills_list.html
│   │   ├── dashboard.html
│   │   └── teacher_profile.html
│   └── static/
│       ├── css/
│       │   ├── dashboard.css
│       │   └── official_bill.css
│       ├── js/
│       │   ├── app.js
│       │   └── bill_editor.js
│       └── vendor/              # Local Bootstrap 5.3.3 & Bootstrap Icons
├── database/
│   └── schema.sql               # 6-table MySQL schema + configurable rate templates
├── start.sh                     # Convenience startup script
└── README.md
```

---

## Setup Instructions

### 1. Install Dependencies
```bash
pip3 install -r backend/requirements.txt
```

### 2. Configure MySQL & Environment Variables
Import `database/schema.sql` into your MySQL server (or let `backend/app.py` initialize it automatically on startup):
```bash
mysql -u root -p < database/schema.sql
```

Optional environment variables:
```bash
export MYSQL_HOST=127.0.0.1
export MYSQL_PORT=3306
export MYSQL_USER=root
export MYSQL_PASSWORD=your_password
export MYSQL_DB=sitttr_ta_bill

# Optional: Google Maps Routes & Places API key (falls back to OpenStreetMap Nominatim + OSRM if unset)
export GOOGLE_MAPS_API_KEY=your_google_maps_api_key
```

### 3. Run the Application
```bash
python3 backend/app.py
```
Or run `./start.sh` (which also starts a local MySQL instance if none is running on port 3306).

Open `http://127.0.0.1:5000` in your browser.

### 4. Public Access via Cloudflare Tunnel
Run `./tunnel.sh` to automatically start the app (if not already running) and expose it over a public HTTPS Cloudflare Tunnel URL (`https://*.trycloudflare.com`):
```bash
./tunnel.sh
```
- On first run, `tunnel.sh` installs `cloudflared` into `~/.local/bin/cloudflared` if not already installed.
- For a named persistent Cloudflare Tunnel, export `CLOUDFLARE_TUNNEL_TOKEN` before running `./tunnel.sh`.

### Default Admin Setup Credentials
- **Admin Login URL**: `/admin/login`
- **Username**: `admin`
- **Password**: `Admin@123`
*(Configure applicable TA/DA rates under **TA/DA Rate Settings** after signing in as Admin.)*
