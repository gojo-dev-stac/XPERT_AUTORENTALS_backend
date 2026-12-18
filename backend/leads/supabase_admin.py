import requests
from django.conf import settings


class SupabaseAdminError(Exception):
    pass


def supabase_admin_request(method, path, *, payload=None, params=None):
    if not settings.SUPABASE_URL or not settings.SUPABASE_SERVICE_ROLE_KEY:
        raise SupabaseAdminError(
            "Set SUPABASE_URL and the legacy service_role API key as SUPABASE_SERVICE_ROLE_KEY "
            "in backend/.env. Do not use the Legacy JWT Secret or publishable key."
        )

    try:
        response = requests.request(
            method,
            f"{settings.SUPABASE_URL}/auth/v1{path}",
            headers={
                "apikey": settings.SUPABASE_SERVICE_ROLE_KEY,
                "Authorization": f"Bearer {settings.SUPABASE_SERVICE_ROLE_KEY}",
                "Content-Type": "application/json",
            },
            json=payload,
            params=params,
            timeout=15,
        )
    except requests.RequestException as error:
        raise SupabaseAdminError("Could not reach Supabase Auth. Please try again.") from error

    try:
        result = response.json()
    except ValueError:
        result = {}

    if not response.ok:
        message = result.get("msg") or result.get("message") or result.get("error_description")
        raise SupabaseAdminError(message or f"Supabase Auth returned HTTP {response.status_code}.")
    return result
