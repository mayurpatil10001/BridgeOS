# BridgeOS Backend

**"Know What You Deserve"** — AI-powered civic access platform for Indian citizens.

## Quick Start

### Prerequisites
- Python 3.11+
- PostgreSQL
- Redis (optional, gracefully handles absence)

### Setup

```bash
# Create virtual environment
python -m venv venv
venv\Scripts\activate   # Windows
# source venv/bin/activate  # Linux/Mac

# Install dependencies
pip install -r requirements.txt

# Configure environment
# Edit .env with your database URL and API keys

# Run the server
python main.py
```

### Environment Variables

| Variable | Description |
|----------|-------------|
| `DATABASE_URL` | PostgreSQL connection string (asyncpg) |
| `REDIS_URL` | Redis connection string |
| `JWT_SECRET` | Secret key for JWT tokens |
| `ANTHROPIC_API_KEY` | Claude API key for AI features |
| `HARDWARE_KEY_RPI` | Authentication key for Raspberry Pi |
| `HARDWARE_KEY_ESP32_1` | Authentication key for NFC ESP32 |
| `HARDWARE_KEY_ESP32_2` | Authentication key for Mesh ESP32 |
| `FRONTEND_URL` | Frontend origin for CORS |

### API Documentation

Once running, visit:
- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`

### Seed Database

The database auto-seeds on first run with:
- 30 real Indian government welfare schemes
- 5 demo citizens with NFC cards
- 5 legal aid centers
- 5 job listings
- 5 civic alerts

### Demo Credentials

| Citizen | Phone | Password | NFC Card |
|---------|-------|----------|----------|
| Meera Devi (BPL widow, farmer, Maharashtra) | 9876543210 | demo123 | NFC_DEMO_001 |
| Rajesh Kumar (BPL SC, laborer, Bihar) | 9876543211 | demo123 | NFC_DEMO_002 |
| Lakshmi S (OBC student, Tamil Nadu) | 9876543212 | demo123 | NFC_DEMO_003 |
| Mohammed Iqbal (BPL minority vendor, West Bengal) | 9876543213 | demo123 | NFC_DEMO_004 |
| Anitha Reddy (BPL widow elderly, Telangana) | 9876543214 | demo123 | NFC_DEMO_005 |

### API Routes

#### Auth
- `POST /api/auth/register` — Register citizen
- `POST /api/auth/login` — Phone + password login
- `POST /api/auth/nfc-login` — NFC card login (hardware)

#### Citizen (JWT required)
- `GET /api/citizen/profile` — Get profile
- `PUT /api/citizen/profile` — Update profile
- `GET /api/citizen/matched-schemes` — AI-matched schemes
- `GET /api/citizen/saved-schemes` — Saved schemes
- `POST /api/citizen/save-scheme/{id}` — Toggle save

#### Schemes
- `GET /api/schemes` — List with filters
- `GET /api/schemes/search?q=keyword` — Search
- `GET /api/schemes/{id}` — Get details
- `POST /api/schemes/match` — Anonymous matching

#### Chat
- `POST /api/chat` — AI assistant
- `GET /api/chat/{session_id}` — Session history

#### Jobs, Legal Aid, Civic
- `GET /api/jobs` — Job listings
- `GET /api/legal-aid` — Legal aid centers
- `GET /api/civic/alerts` — Civic alerts

#### Hardware (x-hardware-key required)
- `POST /api/hardware/nfc-tap` — NFC tap event
- `POST /api/hardware/mesh-alert` — Mesh alert
- `POST /api/hardware/heartbeat` — Node heartbeat
- `GET /api/hardware/status` — System status
- `GET /api/hardware/events` — Event log

### Socket.IO Events

Connect to `/socket` path. Events emitted to `hardware_dashboard` room:

| Event | Trigger |
|-------|---------|
| `nfc_tap` | NFC card tapped on kiosk |
| `mesh_alert` | Alert from mesh node |
| `kiosk_status` | RPi heartbeat |
| `heartbeat` | Any node heartbeat |
