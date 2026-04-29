# ⬡ MCS Blockchain Access Control System

A **Security and Privacy-Preserving Consortium Blockchain-Based Access Control** system for Mobile Crowdsensing, built with Django.

---

## 🚀 Quick Start

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Run setup + server (does everything automatically)
bash run.sh
```

Then open: **http://127.0.0.1:8000**

### Demo Accounts
| Username | Password | Role |
|----------|----------|------|
| admin | admin123 | Admin (Django admin panel) |
| alice | alice123 | Participant (has sample datasets) |
| bob | bob123 | Researcher (can request access) |

---

## 🏗 Project Structure

```
mcs_project/
├── manage.py
├── requirements.txt
├── run.sh                    ← One-command setup + run
│
├── mcs_project/              ← Django project config
│   ├── settings.py
│   └── urls.py
│
├── core/                     ← Main application
│   ├── models.py             ← MCSUser, SensorData, AccessRequest, BlockchainLog
│   ├── views.py              ← All views + REST API
│   ├── urls.py               ← URL routing
│   ├── admin.py              ← Django admin
│   ├── encryption.py         ← Fernet encryption + anonymous ID generation
│   └── templates/core/       ← HTML templates
│       ├── base.html
│       ├── home.html
│       ├── dashboard.html
│       ├── upload_data.html
│       ├── my_data.html
│       ├── view_data.html
│       ├── browse_data.html
│       ├── request_access.html
│       ├── my_requests.html
│       ├── manage_requests.html
│       └── blockchain_explorer.html
│
└── blockchain/               ← Blockchain simulation module
    ├── __init__.py
    └── chain.py              ← Block, ConsortiumBlockchain, get_blockchain()
```

---

## 🧩 Architecture

### Layers
| Layer | Technology |
|-------|-----------|
| Presentation | Django Templates (HTML/CSS/JS) |
| Application | Django 4.2 + Django REST Framework |
| Access Control | Smart Contract simulation in Python |
| Blockchain | Consortium chain simulation (SHA-256 linked blocks) |
| Encryption | Fernet symmetric encryption (cryptography library) |
| Database | SQLite (dev) / PostgreSQL (production) |

### Data Flow
```
User registers → SHA-256 Anonymous ID generated
       ↓
Upload sensor data → Fernet encrypted → stored in DB
       ↓
Upload logged → Block added to consortium chain
       ↓
Requester submits access request → logged on chain (PENDING)
       ↓
Owner approves/rejects → logged on chain (GRANT/DENY)
       ↓
If approved → requester can decrypt and view data
```

---

## 🔐 Key Features

### ✅ User Authentication
- Custom `MCSUser` model with roles: `participant`, `researcher`, `admin`
- Session-based auth with Django's built-in system

### ✅ Anonymous Identity
- SHA-256 pseudonymous ID generated on registration
- Blockchain logs use anonymous ID, never the real username

### ✅ Data Encryption
- **Fernet symmetric encryption** (AES-128-CBC + HMAC-SHA256)
- Encryption key stored in `encryption.key` file
- Raw data hash (SHA-256) stored for integrity verification

### ✅ Consortium Blockchain
- Custom Python blockchain simulation
- Trusted validator nodes: `admin_node`, `org_node_1`, `org_node_2`, `sensor_node`
- SHA-256 hash chaining between blocks
- Chain integrity validation
- Transaction types: `DATA_UPLOAD`, `ACCESS_REQUEST`, `ACCESS_GRANT`, `ACCESS_DENY`

### ✅ Smart Contract Access Control
```python
# Access is granted if:
# 1. User is the data owner
# 2. User is admin
# 3. User has an approved AccessRequest for that data
```

### ✅ REST API
- `POST /api/access/request/` — Submit access request programmatically
- `GET /api/blockchain/status/` — Get chain stats

---

## 🧪 Demo Walkthrough (Viva)

1. **Register** as a new participant → note the anonymous ID shown
2. **Upload data** → observe encryption + blockchain TX hash
3. **Login as bob** → Browse Data → Request Access to Alice's data
4. **Login as alice** → Manage Requests → Approve Bob's request
5. **Login as bob** → My Requests → click View Data → data decrypted!
6. Open **Blockchain Explorer** → see all events permanently recorded
7. Show **raw encrypted storage** vs decrypted output in View Data page

---

## 🔄 For Production

To use a real blockchain replace `blockchain/chain.py` with:
- **Hyperledger Fabric** (enterprise consortium blockchain)
- **Ethereum private network** with Solidity smart contracts
- **Hyperledger Besu** (enterprise Ethereum)

Replace SQLite with PostgreSQL:
```python
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': 'mcs_db',
        'USER': 'mcs_user',
        'PASSWORD': 'yourpassword',
        'HOST': 'localhost',
    }
}
```
