from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import MCSUser, SensorData, AccessRequest, BlockchainLog


@admin.register(MCSUser)
class MCSUserAdmin(UserAdmin):
    list_display = ('username', 'role', 'anonymous_id', 'organization', 'created_at')
    list_filter = ('role',)
    fieldsets = UserAdmin.fieldsets + (
        ('MCS Fields', {'fields': ('role', 'anonymous_id', 'organization')}),
    )


@admin.register(SensorData)
class SensorDataAdmin(admin.ModelAdmin):
    list_display = ('title', 'owner', 'data_type', 'status', 'uploaded_at')
    list_filter = ('data_type', 'status')


@admin.register(AccessRequest)
class AccessRequestAdmin(admin.ModelAdmin):
    list_display = ('requester', 'target_data', 'status', 'requested_at', 'resolved_at')
    list_filter = ('status',)


@admin.register(BlockchainLog)
class BlockchainLogAdmin(admin.ModelAdmin):
    list_display = ('block_index', 'transaction_type', 'actor_anonymous_id', 'data_ref', 'created_at')
    list_filter = ('transaction_type',)
