# Banking Transaction and Fraud Detection Engine

A Flask + MySQL college PBL demonstration of customer banking operations and a rule-based fraud scoring engine.

## Requirements
- Python 3.10+
- MySQL Server 8+
- MySQL Workbench (recommended)

## Setup (Windows / VS Code)
1. Extract the ZIP and open `banking_fraud_detection` in VS Code.
2. Create and activate a virtual environment:
   ```powershell
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   ```
3. Install packages:
   ```powershell
   pip install -r requirements.txt
   ```
4. Copy `.env.example` to `.env`. Update `DB_USER`, `DB_PASSWORD`, and `SECRET_KEY`.
5. In MySQL Workbench, open `schema.sql` and execute it.
6. In the VS Code terminal, seed demo users:
   ```powershell
   python seed.py
   ```
7. Start Flask:
   ```powershell
   python app.py
   ```
8. Open http://127.0.0.1:5000

## Demo credentials
- Customer: `aarav@bankdemo.com` / `Customer@123`
- Admin: `admin@bankdemo.com` / `Admin@123`
- Demo customer accounts: `100000000001`, `100000000002`, `100000000003`

## Fraud scoring
- Large transfer over configurable threshold: +30
- Rapid transfers: +25
- Amount over 3x historical average (after at least 3 prior successful transfers): +25
- Repeated transfers to same receiver within 24 hours: +20
- 0-29 LOW, 30-59 MEDIUM, 60-100 HIGH
- LOW transfers execute immediately. MEDIUM transfers await verification. HIGH transfers are held for admin review.
- Insufficient funds are rejected before fraud scoring.

## Important
This is an educational simulation, not production banking software. Before any real deployment, add CSRF protection, rate limiting, audit logging, stronger transaction idempotency, MFA, secure deployment settings, and a formal security review. Use HTTPS and never use real customer funds or credentials.
