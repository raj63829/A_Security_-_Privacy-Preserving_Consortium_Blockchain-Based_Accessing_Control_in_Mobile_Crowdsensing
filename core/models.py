from django.db import models
from django.contrib.auth.models import AbstractUser
from django.utils import timezone
from .encryption import generate_anonymous_id


class MCSUser(AbstractUser):
    ROLE_CHOICES = [
        ('participant', 'Participant'),
        ('researcher', 'Researcher'),
        ('admin', 'Admin'),
    ]
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='participant')
    anonymous_id = models.CharField(max_length=50, blank=True, unique=True, null=True)
    organization = models.CharField(max_length=100, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if not self.anonymous_id:
            self.anonymous_id = generate_anonymous_id(self.pk)
            MCSUser.objects.filter(pk=self.pk).update(anonymous_id=self.anonymous_id)

    def __str__(self):
        return f"{self.username} ({self.role})"


class SensorData(models.Model):
    STATUS_CHOICES = [
        ('active', 'Active'),
        ('archived', 'Archived'),
    ]
    owner = models.ForeignKey(MCSUser, on_delete=models.CASCADE, related_name='sensor_data')
    title = models.CharField(max_length=200)
    data_type = models.CharField(max_length=50, default='general')  # location, environment, health
    encrypted_content = models.TextField()
    data_hash = models.CharField(max_length=64)
    blockchain_tx = models.CharField(max_length=66, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='active')
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-uploaded_at']

    def __str__(self):
        return f"{self.title} by {self.owner.anonymous_id}"


class AccessRequest(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
    ]
    requester = models.ForeignKey(MCSUser, on_delete=models.CASCADE, related_name='access_requests')
    target_data = models.ForeignKey(SensorData, on_delete=models.CASCADE, related_name='access_requests')
    purpose = models.TextField(help_text="Describe why you need this data")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    blockchain_tx = models.CharField(max_length=66, blank=True)
    requested_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-requested_at']
        unique_together = ('requester', 'target_data')

    def __str__(self):
        return f"{self.requester.username} → {self.target_data.title} [{self.status}]"


class BlockchainLog(models.Model):
    tx_hash = models.CharField(max_length=66, unique=True)
    block_index = models.IntegerField()
    transaction_type = models.CharField(max_length=50)
    actor_anonymous_id = models.CharField(max_length=50)
    data_ref = models.CharField(max_length=100)
    details = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Block #{self.block_index} - {self.transaction_type}"
