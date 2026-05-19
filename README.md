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

## Project Structure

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
├── start.sh               # One-command startup script
└── instructions.MD
```

---

## Running the Project Locally

This project supports two local execution modes:

1. Docker + start.sh (recommended)
2. Native development (without Docker)

---

## Option 1 - Docker + start.sh (recommended)

### Prerequisites

Install the following tools:

| Tool                  | Purpose                                      | Install                                     |
|-----------------------|----------------------------------------------|---------------------------------------------|
| Docker + Compose      | Runs database, backend and frontend services | https://docs.docker.com/get-docker/         |
| ngrok                 | Exposes backend for webhook callbacks        | https://ngrok.com/download                  |
| jq                    | Parses ngrok JSON inside start.sh            | sudo apt install jq / brew install jq       |

You also need a free ngrok account to get an authtoken:
https://dashboard.ngrok.com/get-started/your-authtoken

### Step 1 - Clone the repository

```bash
git clone git@github.com:CRodr86/smart_client.git
cd smart_client
```

### Step 2 - Configure environment variables

```bash
cp .env.example .env
```

Edit .env and set at least these values:

```dotenv
# Required secrets
SECRET_KEY=change-me-to-a-random-string
JWT_SECRET_KEY=change-me-jwt-secret

# Smartfastpay sandbox credentials (required)
SFP_CLIENT_ID=your_client_id_here
SFP_CLIENT_SECRET=your_client_secret_here

# Keep these values for Docker mode
FRONTEND_URL=http://localhost
VITE_API_URL=http://localhost:5000

# start.sh overwrites PUBLIC_BASE_URL automatically
PUBLIC_BASE_URL=http://localhost:5000
```

### Step 3 - Authenticate ngrok (once per machine)

```bash
ngrok config add-authtoken <your-token>
```

### Step 4 - Start everything

```bash
chmod +x start.sh
./start.sh
```

First run on a new machine:

```bash
./start.sh --build
```

What start.sh does:

1. Stops any previous ngrok tunnel
2. Starts ngrok on port 5000
3. Reads the public HTTPS ngrok URL
4. Updates PUBLIC_BASE_URL in .env
5. Starts Docker services with docker compose up -d
6. Recreates backend to load the new PUBLIC_BASE_URL
7. Prints all access URLs

### Step 5 - Verify services

```bash
docker compose ps
curl -s http://localhost:5000/health
```

Expected:

- Frontend available at http://localhost
- Backend available at http://localhost:5000
- /health returns {"status":"ok"}
- ngrok UI available at http://localhost:4040

### Stop services

- Press Ctrl+C in the terminal where start.sh is running to stop only ngrok.
- Docker services keep running after Ctrl+C.
- Stop all services with:

```bash
docker compose down
```

- Stop and remove volumes (including database data):

```bash
docker compose down -v
```

---

## Option 2 - Native development (without Docker)

Use this mode if you want to run backend and frontend directly on your machine.

### Prerequisites

- Python 3.11+
- Node.js 20+
- PostgreSQL running locally

### Step 1 - Prepare local database

Create a local database named smart_wallet (or use a custom name and update DATABASE_URL).

```bash
createdb smart_wallet
# or: psql -U postgres -c "CREATE DATABASE smart_wallet;"
```

### Step 2 - Configure .env for native mode

In .env, set values for local services:

```dotenv
FLASK_ENV=development
DATABASE_URL=postgresql://postgres:postgres@localhost:5432/smart_wallet
FRONTEND_URL=http://localhost:5173
VITE_API_URL=http://localhost:5000
PUBLIC_BASE_URL=http://localhost:5000
```

### Step 3 - Run backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export FLASK_APP=run.py
flask db upgrade
python run.py
```

Backend runs at http://localhost:5000.

### Step 4 - Run frontend

Open another terminal:

```bash
cd frontend
npm install
npm run dev
```

Frontend runs at http://localhost:5173.

### Optional - test webhooks in native mode

If you need external webhook callbacks while running without Docker:

```bash
ngrok http 5000
```

Then update PUBLIC_BASE_URL in .env to the ngrok HTTPS URL.

---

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
