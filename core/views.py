from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone
from django.db.models import Q
import json
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import MCSUser, SensorData, AccessRequest, BlockchainLog
from .encryption import encrypt_data, decrypt_data, hash_data
from blockchain.chain import get_blockchain


# ─── Auth Views ────────────────────────────────────────────────────────────────

def home(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    return render(request, 'core/home.html')


def register_view(request):
    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')
        confirm = request.POST.get('confirm_password', '')
        role = request.POST.get('role', 'participant')
        organization = request.POST.get('organization', '')

        if not username or not password:
            messages.error(request, 'Username and password are required.')
        elif password != confirm:
            messages.error(request, 'Passwords do not match.')
        elif MCSUser.objects.filter(username=username).exists():
            messages.error(request, 'Username already taken.')
        else:
            user = MCSUser.objects.create_user(
                username=username, password=password,
                role=role, organization=organization
            )
            login(request, user)
            messages.success(request, f'Welcome! Your anonymous ID: {user.anonymous_id}')
            return redirect('dashboard')
    return render(request, 'core/register.html')


def login_view(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=username, password=password)
        if user:
            login(request, user)
            return redirect('dashboard')
        messages.error(request, 'Invalid credentials.')
    return render(request, 'core/login.html')


def logout_view(request):
    logout(request)
    return redirect('home')


# ─── Dashboard ─────────────────────────────────────────────────────────────────

@login_required
def dashboard(request):
    user = request.user
    my_data = SensorData.objects.filter(owner=user)
    my_requests = AccessRequest.objects.filter(requester=user).select_related('target_data')
    incoming_requests = AccessRequest.objects.filter(
        target_data__owner=user, status='pending'
    ).select_related('requester', 'target_data')
    recent_logs = BlockchainLog.objects.filter(
        actor_anonymous_id=user.anonymous_id
    )[:5]
    blockchain = get_blockchain()

    context = {
        'user': user,
        'my_data_count': my_data.count(),
        'approved_requests': my_requests.filter(status='approved').count(),
        'pending_requests': my_requests.filter(status='pending').count(),
        'incoming_count': incoming_requests.count(),
        'recent_logs': recent_logs,
        'chain_valid': blockchain.is_chain_valid(),
        'chain_length': len(blockchain.get_chain_as_list()),
    }
    return render(request, 'core/dashboard.html', context)


# ─── Data Management ───────────────────────────────────────────────────────────

@login_required
def upload_data(request):
    if request.method == 'POST':
        title = request.POST.get('title', '').strip()
        data_type = request.POST.get('data_type', 'general')
        raw_content = request.POST.get('content', '').strip()

        if not title or not raw_content:
            messages.error(request, 'Title and content are required.')
        else:
            encrypted = encrypt_data(raw_content)
            data_hash = hash_data(raw_content)

            sensor_data = SensorData.objects.create(
                owner=request.user,
                title=title,
                data_type=data_type,
                encrypted_content=encrypted,
                data_hash=data_hash,
            )

            blockchain = get_blockchain()
            success, tx_hash, blockchain_meta = blockchain.log_data_upload(
                uploader_id=request.user.anonymous_id,
                data_id=str(sensor_data.pk),
                data_hash=data_hash,
                encrypted_content=encrypted,
                title=title,
                data_type=data_type,
            )
            if success:
                sensor_data.blockchain_tx = tx_hash
                sensor_data.save()

                BlockchainLog.objects.create(
                    tx_hash=tx_hash,
                    block_index=blockchain_meta.get("block_number", 0),
                    transaction_type='DATA_UPLOAD',
                    actor_anonymous_id=request.user.anonymous_id,
                    data_ref=f"data_{sensor_data.pk}",
                    details={
                        "title": title,
                        "type": data_type,
                        "hash": data_hash,
                        "ipfs_cid": blockchain_meta.get("ipfs_cid"),
                        "dataset_tx_hash": blockchain_meta.get("dataset_tx_hash"),
                        "contract_address": blockchain_meta.get("contract_address"),
                    },
                )
                messages.success(request, f'Data "{title}" uploaded to IPFS and recorded on Ethereum.')
            else:
                messages.warning(
                    request,
                    f'Data "{title}" saved locally, but blockchain sync failed: '
                    f'{blockchain_meta.get("error", "unknown error")}'
                )

            return redirect('my_data')

    return render(request, 'core/upload_data.html')


@login_required
def my_data(request):
    data_list = SensorData.objects.filter(owner=request.user)
    return render(request, 'core/my_data.html', {'data_list': data_list})


@login_required
def view_data(request, pk):
    sensor_data = get_object_or_404(SensorData, pk=pk)
    can_view = False
    decrypted_content = None

    if sensor_data.owner == request.user or request.user.role == 'admin':
        can_view = True
    else:
        approved = AccessRequest.objects.filter(
            requester=request.user,
            target_data=sensor_data,
            status='approved'
        ).exists()
        can_view = approved

    if can_view:
        try:
            decrypted_content = decrypt_data(sensor_data.encrypted_content)
        except Exception:
            decrypted_content = "[Decryption failed]"

    return render(request, 'core/view_data.html', {
        'data': sensor_data,
        'can_view': can_view,
        'content': decrypted_content,
    })


@login_required
def browse_data(request):
    """Browse all data available to request access to."""
    query = request.GET.get('q', '')
    data_type = request.GET.get('type', '')

    data_list = SensorData.objects.exclude(owner=request.user).filter(status='active')
    if query:
        data_list = data_list.filter(Q(title__icontains=query))
    if data_type:
        data_list = data_list.filter(data_type=data_type)

    # Mark which ones user already requested
    my_request_ids = AccessRequest.objects.filter(
        requester=request.user
    ).values_list('target_data_id', flat=True)

    return render(request, 'core/browse_data.html', {
        'data_list': data_list,
        'my_request_ids': list(my_request_ids),
        'query': query,
        'data_type': data_type,
    })


# ─── Access Control ────────────────────────────────────────────────────────────

@login_required
def request_access(request, pk):
    sensor_data = get_object_or_404(SensorData, pk=pk)

    if sensor_data.owner == request.user:
        messages.warning(request, "You can't request access to your own data.")
        return redirect('browse_data')

    existing = AccessRequest.objects.filter(
        requester=request.user, target_data=sensor_data
    ).first()
    if existing:
        messages.info(request, f'You already have a {existing.status} request for this data.')
        return redirect('my_requests')

    if request.method == 'POST':
        purpose = request.POST.get('purpose', '').strip()
        if not purpose:
            messages.error(request, 'Please describe the purpose of your request.')
        else:
            access_req = AccessRequest.objects.create(
                requester=request.user,
                target_data=sensor_data,
                purpose=purpose,
            )

            blockchain = get_blockchain()
            success, tx_hash, blockchain_meta = blockchain.log_access_request(
                requester_id=request.user.anonymous_id,
                data_id=str(sensor_data.pk),
                status='PENDING',
                purpose=purpose,
            )
            if success:
                access_req.blockchain_tx = tx_hash
                access_req.save()

                BlockchainLog.objects.create(
                    tx_hash=tx_hash,
                    block_index=blockchain_meta.get("block_number", 0),
                    transaction_type='ACCESS_REQUEST',
                    actor_anonymous_id=request.user.anonymous_id,
                    data_ref=f"data_{sensor_data.pk}",
                    details={
                        "status": "PENDING",
                        "purpose": purpose[:100],
                        "contract_address": blockchain_meta.get("contract_address"),
                    },
                )
                messages.success(request, 'Access request submitted and recorded on Ethereum.')
            else:
                messages.warning(
                    request,
                    'Access request saved, but blockchain sync failed: '
                    f'{blockchain_meta.get("error", "unknown error")}'
                )
            return redirect('my_requests')

    return render(request, 'core/request_access.html', {'data': sensor_data})


@login_required
def my_requests(request):
    requests_list = AccessRequest.objects.filter(
        requester=request.user
    ).select_related('target_data', 'target_data__owner')
    return render(request, 'core/my_requests.html', {'requests_list': requests_list})


@login_required
def manage_requests(request):
    """Data owner reviews incoming access requests."""
    incoming = AccessRequest.objects.filter(
        target_data__owner=request.user
    ).select_related('requester', 'target_data')
    return render(request, 'core/manage_requests.html', {'incoming': incoming})


@login_required
def resolve_request(request, pk, action):
    access_req = get_object_or_404(AccessRequest, pk=pk, target_data__owner=request.user)

    if action not in ('approve', 'reject'):
        messages.error(request, 'Invalid action.')
        return redirect('manage_requests')

    new_status = 'approved' if action == 'approve' else 'rejected'
    access_req.status = new_status
    access_req.resolved_at = timezone.now()
    access_req.save()

    blockchain = get_blockchain()
    tx_type = 'ACCESS_GRANT' if new_status == 'approved' else 'ACCESS_DENY'
    success, tx_hash, blockchain_meta = blockchain.log_decision(
        requester_id=access_req.requester.anonymous_id,
        data_id=str(access_req.target_data.pk),
        decision=tx_type,
        validator="admin_node" if request.user.role == 'admin' else "org_node_1",
    )
    if success:
        access_req.blockchain_tx = tx_hash
        access_req.save(update_fields=['status', 'resolved_at', 'blockchain_tx'])
        BlockchainLog.objects.create(
            tx_hash=tx_hash,
            block_index=blockchain_meta.get("block_number", 0),
            transaction_type=tx_type,
            actor_anonymous_id=request.user.anonymous_id,
            data_ref=f"data_{access_req.target_data.pk}",
            details={
                "decision_by": request.user.anonymous_id,
                "contract_address": blockchain_meta.get("contract_address"),
            },
        )
        messages.success(request, f'Request {new_status} and recorded on Ethereum.')
    else:
        messages.warning(
            request,
            f'Request {new_status}, but blockchain sync failed: '
            f'{blockchain_meta.get("error", "unknown error")}'
        )
    return redirect('manage_requests')


# ─── Blockchain Explorer ────────────────────────────────────────────────────────

@login_required
def blockchain_explorer(request):
    blockchain = get_blockchain()
    chain_data = blockchain.get_chain_as_list()
    contract_snapshot = blockchain.get_contract_snapshot()
    db_logs = BlockchainLog.objects.all()[:50]

    parsed_iot_payload = None
    if contract_snapshot.get('iot_data'):
        try:
            parsed_iot_payload = json.loads(contract_snapshot['iot_data'])
        except (TypeError, ValueError):
            parsed_iot_payload = contract_snapshot['iot_data']

    return render(request, 'core/blockchain_explorer.html', {
        'chain': chain_data,
        'chain_valid': blockchain.is_chain_valid(),
        'db_logs': db_logs,
        'chain_length': len(chain_data),
        'blockchain_status': blockchain.status,
        'contract_snapshot': contract_snapshot,
        'parsed_iot_payload': parsed_iot_payload,
    })


# ─── REST API ──────────────────────────────────────────────────────────────────

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def api_request_access(request):
    data_id = request.data.get('data_id')
    purpose = request.data.get('purpose', 'API request')

    try:
        sensor_data = SensorData.objects.get(pk=data_id)
    except SensorData.DoesNotExist:
        return Response({'error': 'Data not found'}, status=404)

    if sensor_data.owner == request.user:
        return Response({'error': 'Cannot request own data'}, status=400)

    access_req, created = AccessRequest.objects.get_or_create(
        requester=request.user,
        target_data=sensor_data,
        defaults={'purpose': purpose},
    )

    blockchain = get_blockchain()
    if created:
        success, tx_hash, blockchain_meta = blockchain.log_access_request(
            requester_id=request.user.anonymous_id,
            data_id=str(sensor_data.pk),
            status='PENDING',
            purpose=purpose,
        )
        return Response({
            'status': 'pending',
            'request_id': access_req.pk,
            'blockchain_tx': tx_hash if success else None,
            'block_number': blockchain_meta.get('block_number') if success else None,
            'error': None if success else blockchain_meta.get('error'),
            'message': 'Access request submitted'
        })
    return Response({
        'status': access_req.status,
        'request_id': access_req.pk,
        'message': 'Existing request found'
    })


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def api_blockchain_status(request):
    blockchain = get_blockchain()
    return Response({
        'chain_length': len(blockchain.get_chain_as_list()),
        'is_valid': blockchain.is_chain_valid(),
        'latest_block_hash': blockchain.get_chain_as_list(1)[0]['hash'] if blockchain.get_chain_as_list(1) else None,
        'trusted_nodes': blockchain.TRUSTED_NODES,
        'status': blockchain.status,
        'contract_snapshot': blockchain.get_contract_snapshot(),
    })
