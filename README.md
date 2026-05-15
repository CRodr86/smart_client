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

### Prerequisites

Make sure the following tools are installed before you begin:

| Tool   | Purpose                        | Install                                        |
|--------|--------------------------------|------------------------------------------------|
| Docker | Runs all services              | https://docs.docker.com/get-docker/            |
| ngrok  | Exposes backend for webhooks   | https://ngrok.com/download                     |
| jq     | Parses ngrok JSON in script    | `sudo apt install jq` / `brew install jq`      |

You also need a **free ngrok account** to get an authtoken:
https://dashboard.ngrok.com/get-started/your-authtoken

---

### Step 1 — Clone the repository

```bash
git clone git@github.com:CRodr86/smart_client.git
cd smart_client
```

---

### Step 2 — Configure environment variables

```bash
cp .env.example .env
```

Open `.env` and fill in the required values:

```dotenv
# Smartfastpay sandbox credentials (required)
SFP_CLIENT_ID=your_client_id_here
SFP_CLIENT_SECRET=your_client_secret_here

# Leave these as-is for local Docker setup
FRONTEND_URL=http://localhost
VITE_API_URL=http://localhost:5000

# PUBLIC_BASE_URL is set automatically by start.sh — no need to edit manually
PUBLIC_BASE_URL=http://localhost:5000
```

> `PUBLIC_BASE_URL` is updated automatically every time you run `start.sh`.

---

### Step 3 — Authenticate ngrok

Run this once per machine (your token is saved permanently):

```bash
ngrok config add-authtoken <your-token>
```

---

### Step 4 — Start everything

```bash
./start.sh
```

This single command will:

1. Kill any existing ngrok process
2. Start a new ngrok tunnel on port 5000
3. Fetch the public HTTPS URL from ngrok
4. Update `PUBLIC_BASE_URL` in `.env` automatically
5. Start all Docker services (database, backend, frontend)
6. Restart the backend so it uses the new URL
7. Print all access URLs

**Expected output:**

```
🚇  Starting ngrok tunnel on port 5000...
⏳  Waiting for ngrok URL...
✅  ngrok URL: https://xxxx.ngrok-free.app
📝  .env updated: PUBLIC_BASE_URL=https://xxxx.ngrok-free.app
🐳  Starting Docker services...
🔄  Restarting backend to apply new PUBLIC_BASE_URL...

==================================================
  Smart Wallet is running!
==================================================
  Frontend  →  http://localhost
  Backend   →  http://localhost:5000
  ngrok UI  →  http://localhost:4040
  Webhook   →  https://xxxx.ngrok-free.app/api/webhook/notification
==================================================
```

Open **http://localhost** in your browser.

---

### First-time on a new machine (force build)

On a machine that has never run the project, use `--build` to build the Docker images:

```bash
./start.sh --build
```

Use `--build` again any time you pull code changes that affect the backend or frontend source.

---

### Stopping

- **Stop ngrok only** → Press `Ctrl+C` in the terminal where `start.sh` is running.  
  Docker services keep running.

- **Stop all Docker services:**
  ```bash
  docker compose down
  ```

- **Stop and delete database data:**
  ```bash
  docker compose down -v
  ```

---

### Daily Usage

Every day (or whenever ngrok restarts and gives a new URL):

```bash
./start.sh
```

The script automatically updates `.env` with the new ngrok URL and restarts the backend.

---

## Local Development (without Docker)

### Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

export FLASK_APP=run.py
export FLASK_ENV=development

flask db upgrade
python run.py
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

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
