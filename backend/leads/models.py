import secrets
import string
from django.db import models


class Lead(models.Model):
    MODE_CHOICES = [
        ("enquiry", "Vehicle enquiry"),
        ("callback", "Call request"),
        ("message", "Contact message"),
    ]
    TYPE_CHOICES = [
        ("replacement", "Replacement vehicle"),
        ("taxi", "Taxi replacement vehicle"),
        ("private-hire", "Private-hire replacement vehicle"),
        ("accident", "Accident assistance"),
        ("other", "Other enquiry"),
        ("", "Not applicable"),
    ]
    STATUS_CHOICES = [
        ("new", "New"),
        ("contacted", "Contacted"),
        ("qualified", "Qualified"),
        ("closed", "Closed"),
    ]

    reference = models.CharField(max_length=18, unique=True, editable=False)
    mode = models.CharField(max_length=10, choices=MODE_CHOICES)
    type = models.CharField(max_length=20, choices=TYPE_CHOICES, blank=True)
    accident = models.CharField(max_length=3, blank=True)
    fault = models.CharField(max_length=20, blank=True)
    accident_date = models.DateField(null=True, blank=True)
    vehicle = models.CharField(max_length=100, blank=True)
    needs = models.CharField(max_length=300, blank=True)
    message = models.TextField(max_length=1000, blank=True)
    name = models.CharField(max_length=100)
    phone = models.CharField(max_length=30, blank=True)
    email = models.EmailField(max_length=254, blank=True)
    preferred = models.CharField(max_length=10, blank=True)
    consent = models.BooleanField(default=False)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="new", db_index=True)
    admin_notes = models.TextField(blank=True)
    ip_hash = models.CharField(max_length=64, blank=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        if not self.reference:
            alphabet = string.ascii_uppercase + string.digits
            self.reference = "XR-" + "".join(secrets.choice(alphabet) for _ in range(10))
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.reference} - {self.name}"


class BlogPost(models.Model):
    STATUS_CHOICES = [
        ("draft", "Draft"),
        ("published", "Published"),
    ]

    title = models.CharField(max_length=200)
    slug = models.SlugField(max_length=220, unique=True)
    excerpt = models.CharField(max_length=320)
    body = models.TextField()
    cover_image_url = models.URLField(blank=True)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default="draft", db_index=True)
    author_email = models.EmailField(blank=True)
    published_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-published_at", "-created_at"]

    def __str__(self):
        return self.title


class StaffAccount(models.Model):
    ROLE_CHOICES = [
        ("admin", "Admin"),
        ("sales", "Sales"),
        ("blogger", "Blogger"),
    ]

    supabase_user_id = models.UUIDField(primary_key=True, editable=False)
    email = models.EmailField(unique=True)
    role = models.CharField(max_length=10, choices=ROLE_CHOICES)
    is_bootstrap_admin = models.BooleanField(default=False)
    must_change_password = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    last_sign_in_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["email"]

    def __str__(self):
        return f"{self.email} ({self.role})"
