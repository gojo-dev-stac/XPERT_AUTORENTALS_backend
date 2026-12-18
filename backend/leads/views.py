import hashlib
import logging
import secrets
import uuid
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import DatabaseError
from rest_framework.decorators import api_view, throttle_classes
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle

from .auth import ROLE_NAMES, claims_from_request, staff_account_from_claims
from .models import BlogPost, Lead, StaffAccount
from .serializers import BlogPostSerializer, LeadCreateSerializer
from .supabase_admin import SupabaseAdminError, supabase_admin_request

logger = logging.getLogger(__name__)


class SubmissionThrottle(AnonRateThrottle):
    rate = "12/h"


def ip_hash(request):
    address = request.META.get("REMOTE_ADDR", "local")
    return hashlib.sha256(address.encode()).hexdigest()


def authorised_for(request, *allowed_roles):
    claims = claims_from_request(request)
    account = staff_account_from_claims(claims) if claims else None
    if account and not account.must_change_password and account.role in allowed_roles:
        return claims
    return None


@api_view(["POST"])
@throttle_classes([SubmissionThrottle])
def create_lead(request):
    serializer = LeadCreateSerializer(data=request.data)
    if not serializer.is_valid():
        return Response({"received": False, "errors": serializer.errors}, status=400)

    fingerprint_data = serializer.validated_data.copy()
    fingerprint_data["accident_date"] = str(fingerprint_data.get("accident_date") or "")
    fingerprint = hashlib.sha256(repr(sorted(fingerprint_data.items())).encode()).hexdigest()
    cached_reference = cache.get(f"lead:{fingerprint}")
    if cached_reference:
        return Response({"received": True, "reference": cached_reference}, status=201)

    lead = serializer.save(ip_hash=ip_hash(request))
    cache.set(f"lead:{fingerprint}", lead.reference, timeout=600)
    return Response({"received": True, "reference": lead.reference}, status=201)


@api_view(["GET"])
def list_leads(request):
    if not authorised_for(request, "admin", "sales"):
        return Response({"detail": "Not authorised"}, status=403)
    status = request.query_params.get("status")
    queryset = Lead.objects.all()
    if status:
        queryset = queryset.filter(status=status)
    data = [
        {
            "id": lead.id,
            "reference": lead.reference,
            "created_at": lead.created_at,
            "mode": lead.mode,
            "type": lead.type,
            "status": lead.status,
            "name": lead.name,
            "phone": lead.phone,
            "email": lead.email,
            "preferred": lead.preferred,
            "accident": lead.accident,
            "fault": lead.fault,
            "accident_date": lead.accident_date,
            "vehicle": lead.vehicle,
            "needs": lead.needs,
            "message": lead.message,
            "admin_notes": lead.admin_notes,
        }
        for lead in queryset
    ]
    return Response(data)


@api_view(["PATCH"])
def update_lead(request, lead_id):
    if not authorised_for(request, "admin", "sales"):
        return Response({"detail": "Not authorised"}, status=403)
    try:
        lead = Lead.objects.get(id=lead_id)
    except Lead.DoesNotExist:
        return Response({"detail": "Lead not found"}, status=404)
    status = request.data.get("status")
    if status not in dict(Lead.STATUS_CHOICES):
        return Response({"detail": "Invalid status"}, status=400)
    lead.status = status
    lead.admin_notes = request.data.get("admin_notes", lead.admin_notes)
    lead.save(update_fields=["status", "admin_notes", "updated_at"])
    return Response({"received": True})


def public_blog_data(post, include_body):
    data = {
        "id": post.id,
        "title": post.title,
        "slug": post.slug,
        "excerpt": post.excerpt,
        "cover_image_url": post.cover_image_url,
        "published_at": post.published_at,
    }
    if include_body:
        data["body"] = post.body
    return data


@api_view(["GET"])
def list_published_posts(request):
    posts = BlogPost.objects.filter(status="published")
    return Response([public_blog_data(post, include_body=False) for post in posts])


@api_view(["GET"])
def get_published_post(request, slug):
    try:
        post = BlogPost.objects.get(slug=slug, status="published")
    except BlogPost.DoesNotExist:
        return Response({"detail": "Post not found"}, status=404)
    return Response(public_blog_data(post, include_body=True))


@api_view(["GET"])
def portal_permissions(request):
    claims = claims_from_request(request)
    account = staff_account_from_claims(claims) if claims else None
    if not account or account.role not in ROLE_NAMES:
        return Response({"detail": "Not authorised"}, status=403)
    return Response(
        {
            "role": account.role,
            "must_change_password": account.must_change_password,
        }
    )


@api_view(["POST"])
def set_temporary_password(request):
    claims = claims_from_request(request)
    account = staff_account_from_claims(claims) if claims else None
    if not account or not account.must_change_password:
        return Response({"detail": "No temporary password change is required."}, status=403)

    password = request.data.get("new_password")
    if not isinstance(password, str) or len(password) < 12:
        return Response({"new_password": ["Use at least 12 characters."]}, status=400)

    try:
        supabase_admin_request(
            "PUT",
            f"/admin/users/{account.supabase_user_id}",
            payload={"password": password},
        )
    except SupabaseAdminError as error:
        return Response({"detail": str(error)}, status=502)

    account.must_change_password = False
    account.save(update_fields=["must_change_password"])
    return Response({"updated": True})


@api_view(["GET", "POST"])
def manage_blog_posts(request):
    claims = authorised_for(request, "admin", "blogger")
    if not claims:
        return Response({"detail": "Not authorised"}, status=403)

    if request.method == "GET":
        posts = BlogPost.objects.all()
        return Response(BlogPostSerializer(posts, many=True).data)

    serializer = BlogPostSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=400)
    post = serializer.save(author_email=claims.get("email", ""))
    return Response(BlogPostSerializer(post).data, status=201)


@api_view(["PATCH", "DELETE"])
def manage_blog_post(request, post_id):
    if not authorised_for(request, "admin", "blogger"):
        return Response({"detail": "Not authorised"}, status=403)
    try:
        post = BlogPost.objects.get(id=post_id)
    except BlogPost.DoesNotExist:
        return Response({"detail": "Post not found"}, status=404)

    if request.method == "DELETE":
        post.delete()
        return Response(status=204)

    serializer = BlogPostSerializer(post, data=request.data, partial=True)
    if not serializer.is_valid():
        return Response(serializer.errors, status=400)
    post = serializer.save()
    return Response(BlogPostSerializer(post).data)


@api_view(["GET", "POST"])
def manage_team_users(request):
    if not authorised_for(request, "admin"):
        return Response({"detail": "Not authorised"}, status=403)

    if request.method == "GET":
        team = StaffAccount.objects.all()
        return Response(
            [
                {
                    "id": str(user.supabase_user_id),
                    "email": user.email,
                    "role": user.role,
                    "created_at": user.created_at,
                    "last_sign_in_at": user.last_sign_in_at,
                    "is_bootstrap_admin": user.is_bootstrap_admin,
                }
                for user in team
            ]
        )

    email = str(request.data.get("email", "")).strip().lower()
    role = request.data.get("role")
    try:
        validate_email(email)
    except ValidationError:
        return Response({"email": ["Enter a valid email address."]}, status=400)
    if role not in ROLE_NAMES:
        return Response({"role": ["Choose Admin, Sales, or Blogger."]}, status=400)
    if StaffAccount.objects.filter(email__iexact=email).exists():
        return Response({"detail": "A staff account with this email already exists."}, status=409)

    try:
        temporary_password = secrets.token_urlsafe(24)
        created = supabase_admin_request(
            "POST",
            "/admin/users",
            payload={
                "email": email,
                "password": temporary_password,
                "email_confirm": True,
            },
        )
        created_user = created.get("user", created) if isinstance(created, dict) else {}
        user_id = created_user.get("id")
        if not user_id:
            raise SupabaseAdminError("Supabase created no user ID; no staff record was saved.")
        account = StaffAccount.objects.create(
            supabase_user_id=uuid.UUID(user_id),
            email=email,
            role=role,
            must_change_password=True,
        )
    except SupabaseAdminError as error:
        return Response({"detail": str(error)}, status=502)
    except (DatabaseError, ValueError):
        try:
            supabase_admin_request("DELETE", f"/admin/users/{user_id}")
        except SupabaseAdminError:
            logger.exception("Could not remove Supabase user after staff database insert failed.")
            return Response(
                {
                    "detail": (
                        "The Supabase account was created, but its staff record could not be saved. "
                        "Remove that account from Supabase Auth before retrying."
                    )
                },
                status=500,
            )
        return Response({"detail": "Could not save this staff account. Check for a duplicate email."}, status=409)

    return Response(
        {
            "id": str(account.supabase_user_id),
            "email": email,
            "role": account.role,
            "temporary_password": temporary_password,
        },
        status=201,
        headers={"Cache-Control": "no-store"},
    )


@api_view(["PATCH"])
def update_team_user_role(request, user_id):
    claims = authorised_for(request, "admin")
    if not claims:
        return Response({"detail": "Not authorised"}, status=403)
    try:
        parsed_user_id = uuid.UUID(user_id)
    except ValueError:
        return Response({"detail": "Invalid user ID."}, status=400)

    role = request.data.get("role")
    if role not in ROLE_NAMES:
        return Response({"role": ["Choose Admin, Sales, or Blogger."]}, status=400)
    if str(parsed_user_id) == claims.get("sub") and role != "admin":
        return Response({"detail": "You cannot remove your own admin role."}, status=400)

    try:
        account = StaffAccount.objects.get(supabase_user_id=parsed_user_id)
    except StaffAccount.DoesNotExist:
        return Response({"detail": "Team user not found."}, status=404)
    if account.is_bootstrap_admin:
        return Response(
            {"detail": "The primary admin configured in SUPABASE_ALLOWED_ADMINS cannot be reassigned."},
            status=400,
        )
    account.role = role
    account.save(update_fields=["role"])
    return Response({"id": str(parsed_user_id), "email": account.email, "role": role})
