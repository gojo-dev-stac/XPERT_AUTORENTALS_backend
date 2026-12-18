from django.contrib import admin

from .models import BlogPost, Lead, StaffAccount


@admin.register(Lead)
class LeadAdmin(admin.ModelAdmin):
    list_display = (
        "reference",
        "created_at",
        "name",
        "mode",
        "type",
        "status",
        "preferred",
        "phone",
        "email",
    )
    list_filter = ("status", "mode", "type", "preferred", "created_at")
    search_fields = ("reference", "name", "phone", "email", "message", "needs")
    readonly_fields = (
        "reference",
        "mode",
        "type",
        "accident",
        "fault",
        "accident_date",
        "vehicle",
        "needs",
        "message",
        "name",
        "phone",
        "email",
        "preferred",
        "consent",
        "ip_hash",
        "created_at",
        "updated_at",
    )
    fieldsets = (
        ("Lead", {"fields": ("reference", "status", "admin_notes")}),
        (
            "Enquiry details",
            {
                "fields": (
                    "mode",
                    "type",
                    "accident",
                    "fault",
                    "accident_date",
                    "vehicle",
                    "needs",
                    "message",
                )
            },
        ),
        ("Contact", {"fields": ("name", "phone", "email", "preferred", "consent")}),
        ("Audit", {"fields": ("ip_hash", "created_at", "updated_at")}),
    )
    date_hierarchy = "created_at"
    list_per_page = 25


@admin.register(BlogPost)
class BlogPostAdmin(admin.ModelAdmin):
    list_display = ("title", "status", "author_email", "published_at", "updated_at")
    list_filter = ("status", "published_at")
    search_fields = ("title", "excerpt", "body", "author_email")
    prepopulated_fields = {"slug": ("title",)}
    readonly_fields = ("created_at", "updated_at")


@admin.register(StaffAccount)
class StaffAccountAdmin(admin.ModelAdmin):
    list_display = ("email", "role", "is_bootstrap_admin", "must_change_password", "created_at")
    list_filter = ("role", "is_bootstrap_admin", "must_change_password")
    search_fields = ("email",)
    readonly_fields = ("supabase_user_id", "created_at", "last_sign_in_at")
