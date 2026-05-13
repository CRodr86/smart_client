# Smart Wallet

Virtual wallet application integrating with the Smartfastpay payment gateway.
Supports Pay-in (checkout) and Pay-out for Argentina, Brazil and Colombia.

## Tech Stack

| Layer     | Technology                 |
|-----------|----------------------------|
| Backend   | Flask + SQLAlchemy + JWT   |
| Frontend  | React (Vite) + react-i18n  |
| Database  | PostgreSQL                 |
| Container | Docker + docker-compose    |

## Project structure

```
smart_client/
├── backend/
│   ├── app/
│   │   ├── models/        # SQLAlchemy models (User, Wallet, Transaction)
│   │   ├── routes/        # Flask blueprints (auth, wallet, payin, payout, webhook)
│   │   ├── services/      # Smartfastpay API client
│   │   └── utils/         # Phone/document validators
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── components/    # Navbar, DepositModal, WithdrawModal, TransactionList
│   │   ├── context/       # AuthContext (JWT + user state)
│   │   ├── i18n/          # Portuguese and Spanish translations
│   │   ├── pages/         # LoginPage, RegisterPage, WalletPage
│   │   └── services/      # Axios API client
│   └── Dockerfile
├── docker-compose.yml
├── .env.example
└── instructions.MD
```

## Quick start (Docker)

```bash
# 1. Copy and configure environment variables
cp .env.example .env
# Edit .env and fill in SFP_CLIENT_ID, SFP_CLIENT_SECRET, PUBLIC_BASE_URL, etc.

# 2. Build and start all services
docker compose up --build

# Frontend → http://localhost
# Backend  → http://localhost:5000
```

## Local development (without Docker)

### Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Copy root .env or set env vars manually
export FLASK_APP=run.py
export FLASK_ENV=development

flask db init
flask db migrate -m "initial"
flask db upgrade

python run.py
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

## Webhook / Callback

Smartfastpay sends status-change notifications to:

```
POST /api/webhook/notification
```

For local testing, expose the backend with **Ngrok**:

```bash
ngrok http 5000
# Then set PUBLIC_BASE_URL=https://xxxx.ngrok.io in .env
```

## API Endpoints

| Method | Endpoint                     | Auth | Description                         |
|--------|------------------------------|------|-------------------------------------|
| POST   | `/api/auth/register`         | —    | Register a new user                 |
| POST   | `/api/auth/login`            | —    | Login and receive JWT               |
| GET    | `/api/wallet/me`             | JWT  | Get user profile                    |
| GET    | `/api/wallet/balances`       | JWT  | Get wallet balances                 |
| GET    | `/api/wallet/transactions`   | JWT  | Get transaction history             |
| POST   | `/api/payin/checkout`        | JWT  | Create Smartfastpay checkout        |
| POST   | `/api/payout/`               | JWT  | Request a withdrawal                |
| POST   | `/api/webhook/notification`  | —    | Receive Smartfastpay notifications  |

## Supported Pay-out methods

| Country   | Methods                                |
|-----------|----------------------------------------|
| Brazil    | PIX, Bank Transfer                     |
| Colombia  | Transfiya, Bre-b, Bank Transfer        |
| Argentina | Bank Transfer                          |

## Notes

- Passwords are stored as bcrypt hashes via Werkzeug.
- JWT tokens expire after 24 hours.
- Wallets are created automatically (BRL, ARS, COP) on registration.
- Language is auto-detected from user country (BRA → PT, ARG/COL → ES) with manual toggle.
