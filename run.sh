#!/bin/bash
# ─────────────────────────────────────────────────────────────
# MCS Blockchain Project - Setup & Run Script
# ─────────────────────────────────────────────────────────────

echo ""
echo "⬡  MCS BLOCKCHAIN ACCESS CONTROL SYSTEM"
echo "─────────────────────────────────────────"
echo ""

# Install dependencies
echo "[1/4] Installing dependencies..."
pip install -r requirements.txt --quiet
if [ $? -ne 0 ]; then
    echo "ERROR: Failed to install dependencies."
    exit 1
fi
echo "      ✓ Dependencies installed"

# Run migrations
echo "[2/4] Running database migrations..."
python manage.py makemigrations core --no-input -q
python manage.py migrate --no-input -q
echo "      ✓ Database ready"

# Create superuser (admin)
echo "[3/4] Creating default admin user..."
python manage.py shell -c "
from core.models import MCSUser
if not MCSUser.objects.filter(username='admin').exists():
    u = MCSUser.objects.create_superuser('admin', '', 'admin123', role='admin', organization='System Admin')
    print('      ✓ Admin created: username=admin  password=admin123')
else:
    print('      ✓ Admin already exists')
"

# Seed demo data
echo "[4/4] Seeding demo data..."
python manage.py shell -c "
from core.models import MCSUser, SensorData, BlockchainLog
from core.encryption import encrypt_data, hash_data
from blockchain.chain import get_blockchain

# Create demo users
if not MCSUser.objects.filter(username='alice').exists():
    alice = MCSUser.objects.create_user('alice', password='alice123', role='participant', organization='IIT Hyderabad')
    bob   = MCSUser.objects.create_user('bob',   password='bob123',   role='researcher',  organization='BITS Pilani')

    # Demo datasets
    samples = [
        ('City Air Quality - Hitech City', 'environment', '{\"pm2_5\": 45.2, \"pm10\": 78.1, \"co2\": 420, \"location\": \"Hitech City, Hyderabad\"}'),
        ('Traffic Flow - Outer Ring Road', 'traffic',     '{\"speed_avg\": 32, \"vehicle_count\": 1247, \"road\": \"ORR\", \"direction\": \"N\"}'),
        ('Temperature Sensor - JNTU',      'environment', '{\"temp\": 34.8, \"humidity\": 62, \"pressure\": 1013, \"campus\": \"JNTU\"}'),
    ]

    bc = get_blockchain()
    for title, dtype, content in samples:
        enc = encrypt_data(content)
        h   = hash_data(content)
        sd  = SensorData.objects.create(owner=alice, title=title, data_type=dtype, encrypted_content=enc, data_hash=h)
        ok, tx = bc.log_data_upload(alice.anonymous_id, str(sd.pk), h)
        if ok:
            sd.blockchain_tx = tx
            sd.save()
            BlockchainLog.objects.create(
                tx_hash=tx, block_index=len(bc.chain)-1, transaction_type='DATA_UPLOAD',
                actor_anonymous_id=alice.anonymous_id, data_ref=f'data_{sd.pk}',
                details={'title': title, 'type': dtype}
            )

    print('      ✓ Demo users: alice/alice123 (participant), bob/bob123 (researcher)')
    print('      ✓ 3 sample datasets uploaded')
else:
    print('      ✓ Demo data already exists')
"

echo ""
echo "─────────────────────────────────────────"
echo "✅  Setup complete! Starting server..."
echo "─────────────────────────────────────────"
echo ""
echo "  URL:    http://127.0.0.1:8000"
echo ""
echo "  Accounts:"
echo "    admin  / admin123  (Admin)"
echo "    alice  / alice123  (Participant — has sample data)"
echo "    bob    / bob123    (Researcher — can request access)"
echo ""
echo "  Try this flow:"
echo "    1. Login as bob → Browse Data → Request Access to Alice's data"
echo "    2. Login as alice → Manage Requests → Approve Bob's request"
echo "    3. Login as bob → My Requests → View Data (now decrypted!)"
echo "    4. Check Blockchain Explorer to see all events logged"
echo ""
echo "─────────────────────────────────────────"
echo ""

python manage.py runserver
