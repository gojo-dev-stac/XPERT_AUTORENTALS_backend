import uuid
from datetime import datetime, timezone as datetime_timezone

import jwt
import requests
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth import login
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from .models import StaffAccount

ROLE_NAMES = {"admin", "sales", "blogger"}


def verify_supabase_token(token):
    if settings.SUPABASE_JWT_SECRET:
        return jwt.decode(
            token,
            settings.SUPABASE_JWT_SECRET,
            algorithms=["HS256"],
            audience="authenticated",
            issuer=f"{settings.SUPABASE_URL}/auth/v1",
        )
    if not settings.SUPABASE_URL:
        raise jwt.InvalidTokenError("SUPABASE_URL is not configured")
    jwks = requests.get(f"{settings.SUPABASE_URL}/auth/v1/.well-known/jwks.json", timeout=8).json()
    header = jwt.get_unverified_header(token)
    key = next((item for item in jwks.get("keys", []) if item.get("kid") == header.get("kid")), None)
    if not key:
        raise jwt.InvalidTokenError("Unknown signing key")
    signing_key = jwt.PyJWK.from_dict(key).key
    return jwt.decode(
        token,
        signing_key,
        algorithms=[header["alg"]],
        audience="authenticated",
        issuer=f"{settings.SUPABASE_URL}/auth/v1",
    )


def claims_from_request(request):
    authorization = request.headers.get("Authorization", "")
    if not authorization.startswith("Bearer "):
        return None
    try:
        claims = verify_supabase_token(authorization[7:])
    except (jwt.InvalidTokenError, requests.RequestException, ValueError):
        return None
    if claims.get("session_id") in settings.SUPABASE_REVOKED_SESSION_IDS:
        return None
    return claims


def role_from_claims(claims):
    app_metadata = claims.get("app_metadata") or {}
    roles = app_metadata.get("roles") or []
    email = str(claims.get("email", "")).lower()
    if (
        email in settings.SUPABASE_ALLOWED_ADMINS
        or claims.get("role") == "service_role"
        or app_metadata.get("admin") is True
        or "admin" in roles
    ):
        return "admin"
    return next((role for role in ("sales", "blogger") if role in roles), None)


def staff_account_from_claims(claims):
    try:
        user_id = uuid.UUID(str(claims.get("sub", "")))
    except (ValueError, TypeError, AttributeError):
        return None

    email = str(claims.get("email", "")).strip().lower()
    if not email:
        return None

    bootstrap_admin = email in settings.SUPABASE_ALLOWED_ADMINS
    legacy_role = role_from_claims(claims)
    auth_time = claims.get("auth_time")
    signed_in_at = (
        datetime.fromtimestamp(auth_time, tz=datetime_timezone.utc)
        if isinstance(auth_time, (int, float))
        else None
    )
    account = StaffAccount.objects.filter(supabase_user_id=user_id).first()
    if account is None:
        role = "admin" if bootstrap_admin else legacy_role
        if role not in ROLE_NAMES:
            return None
        account, _ = StaffAccount.objects.get_or_create(
            supabase_user_id=user_id,
            defaults={
                "email": email,
                "role": role,
                "is_bootstrap_admin": bootstrap_admin,
                "last_sign_in_at": signed_in_at,
            },
        )
    updates = []
    if account.email != email:
        account.email = email
        updates.append("email")
    if bootstrap_admin and (account.role != "admin" or not account.is_bootstrap_admin):
        account.role = "admin"
        account.is_bootstrap_admin = True
        updates.extend(["role", "is_bootstrap_admin"])
    if signed_in_at and (
        account.last_sign_in_at is None or signed_in_at > account.last_sign_in_at
    ):
        account.last_sign_in_at = signed_in_at
        updates.append("last_sign_in_at")
    if updates:
        account.save(update_fields=list(dict.fromkeys(updates)))
    return account


@csrf_exempt
@require_POST
def supabase_admin_login(request):
    import json

    try:
        token = json.loads(request.body).get("access_token", "")
        claims = verify_supabase_token(token)
    except (jwt.InvalidTokenError, requests.RequestException, json.JSONDecodeError):
        return JsonResponse({"error": "Invalid Supabase session"}, status=401)

    email = str(claims.get("email", "")).lower()
    if role_from_claims(claims) != "admin":
        return JsonResponse({"error": "This account is not authorised for the admin panel"}, status=403)

    User = get_user_model()
    user, _ = User.objects.get_or_create(
        username=email,
        defaults={"email": email, "is_staff": True, "is_active": True},
    )
    user.email = email
    user.is_staff = True
    user.is_active = True
    user.save(update_fields=["email", "is_staff", "is_active"])
    login(request, user)
    return JsonResponse({"redirect": "/admin/"})
