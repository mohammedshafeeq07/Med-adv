# MedLink Advanced — React + Flask + SQLite

A larger development/demo build with customer registration, medicine catalogue, stock/expiry display, pickup requests, prescription OCR, device geolocation, dose-reminder records and a personal dashboard.

## Project structure
```text
MedLink_Advanced/
├── README.md
├── backend/
│   ├── app.py
│   ├── requirements.txt
│   └── .env.example
└── frontend/
    ├── index.html
    ├── package.json
    ├── vite.config.js
    ├── tailwind.config.js
    ├── postcss.config.js
    └── src/
        ├── App.jsx
        ├── api.js
        ├── main.jsx
        └── styles.css
```

## Run on Windows / VS Code

Terminal 1:
```powershell
cd backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python app.py
```
API health check: `http://127.0.0.1:5000/api/health`

Terminal 2 (from project root):
```powershell
cd frontend
npm install
npm run dev
```
Open the Vite URL, normally `http://localhost:5173`. Register before signing in.

## Added modules
- **Dashboard:** personal counts for catalogue, orders, prescription submissions and reminders.
- **Medicine catalogue:** search by medicine, brand, category or SKU; category filters; stock and sample expiry dates.
- **Pickup bag:** quantity controls and pickup request with stock checks and pickup code.
- **Prescription OCR:** upload an image or enable the device camera; live OCR samples camera frames; extracted text is editable and submitted for pharmacist review.
- **Location finder:** requests browser GPS permission and calculates distance to illustrative pharmacy coordinates.
- **Dose reminders:** create, list, pause/resume and delete reminder records.
- **Orders and prescriptions:** review the logged-in user's submissions.
- **Backend:** Flask REST API, JWT authentication, password hashing and SQLite persistence.

## Important: demo limitations and safety
This is a learning/demo project, not a production pharmacy platform. The catalogue is fictional sample inventory, not a complete medicine database. The nearby pharmacy pins are illustrative coordinates, not verified businesses or live pharmacy stock. GPS works only with user permission and a secure context (localhost or HTTPS). Camera access also requires permission and a secure context.

OCR can misread handwriting, medicine names, strengths and dosage instructions. It does not authenticate a prescription or approve a medicine. Every prescription must be checked by a qualified pharmacist. Do not use OCR output as a treatment or dosing instruction. Reminder records are stored, but browser push notifications and background scheduling are not implemented yet.

Before real deployment, add HTTPS, strict CORS, strong environment secrets, rate limiting, audit logs, role-based pharmacist/admin access, secure prescription image storage, encryption, backups, real pharmacy/location data, payment/delivery integrations and legal/privacy compliance. Do not put real patient data into this demo.
