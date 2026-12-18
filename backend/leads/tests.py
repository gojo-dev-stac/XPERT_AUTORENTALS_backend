from unittest.mock import patch

from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from .auth import role_from_claims, staff_account_from_claims
from .models import BlogPost, StaffAccount


class StaffRoleTests(TestCase):
    @override_settings(SUPABASE_ALLOWED_ADMINS={"owner@example.test"})
    def test_allowed_admin_and_app_metadata_roles(self):
        self.assertEqual(role_from_claims({"email": "owner@example.test"}), "admin")
        self.assertEqual(
            role_from_claims({"email": "sales@example.test", "app_metadata": {"roles": ["sales"]}}),
            "sales",
        )
        self.assertEqual(
            role_from_claims({"email": "writer@example.test", "app_metadata": {"roles": ["blogger"]}}),
            "blogger",
        )
        self.assertIsNone(role_from_claims({"email": "visitor@example.test"}))

    def test_database_role_overrides_stale_supabase_metadata(self):
        user_id = "09a2f1e7-5e1c-4c12-941a-4a56f0a04566"
        account = StaffAccount.objects.create(
            supabase_user_id=user_id,
            email="writer@example.test",
            role="sales",
        )

        resolved = staff_account_from_claims(
            {
                "sub": user_id,
                "email": account.email,
                "app_metadata": {"roles": ["blogger"]},
            }
        )

        self.assertEqual(resolved.role, "sales")

    @patch("leads.views.claims_from_request")
    def test_blogger_cannot_access_leads_or_manage_users(self, claims_from_request):
        user_id = "09a2f1e7-5e1c-4c12-941a-4a56f0a04566"
        StaffAccount.objects.create(
            supabase_user_id=user_id,
            email="writer@example.test",
            role="blogger",
        )
        claims_from_request.return_value = {
            "sub": user_id,
            "email": "writer@example.test",
            "app_metadata": {"roles": ["blogger"]},
        }
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION="Bearer synthetic")

        self.assertEqual(
            client.get("/api/portal/permissions/").data,
            {"role": "blogger", "must_change_password": False},
        )
        self.assertEqual(client.get("/api/leads/").status_code, 403)
        self.assertEqual(
            client.post(
                "/api/admin/users/",
                {"email": "new@example.test", "role": "sales"},
                format="json",
            ).status_code,
            403,
        )

    @patch("leads.views.authorised_for")
    @patch("leads.views.supabase_admin_request")
    def test_admin_creates_supabase_auth_user_and_saves_role_in_database(self, admin_request, authorised_for):
        authorised_for.return_value = {"email": "owner@example.test"}
        user_id = "09a2f1e7-5e1c-4c12-941a-4a56f0a04566"
        admin_request.return_value = {"id": user_id, "email": "writer@example.test"}
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION="Bearer synthetic")

        response = client.post(
            "/api/admin/users/",
            {"email": "writer@example.test", "role": "blogger"},
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["role"], "blogger")
        self.assertGreaterEqual(len(response.data["temporary_password"]), 24)
        self.assertEqual(admin_request.call_args.args[1], "/admin/users")
        self.assertEqual(admin_request.call_args.kwargs["payload"]["email"], "writer@example.test")
        self.assertTrue(admin_request.call_args.kwargs["payload"]["email_confirm"])
        account = StaffAccount.objects.get(supabase_user_id=user_id)
        self.assertEqual(account.role, "blogger")
        self.assertTrue(account.must_change_password)

    @patch("leads.views.authorised_for")
    @patch("leads.views.supabase_admin_request")
    def test_team_user_list_uses_database_without_auth_admin_list(self, admin_request, authorised_for):
        authorised_for.return_value = {"email": "owner@example.test"}
        StaffAccount.objects.create(
            supabase_user_id="09a2f1e7-5e1c-4c12-941a-4a56f0a04566",
            email="writer@example.test",
            role="blogger",
        )
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION="Bearer synthetic")

        response = client.get("/api/admin/users/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data[0]["email"], "writer@example.test")
        self.assertEqual(response.data[0]["role"], "blogger")
        admin_request.assert_not_called()

    @patch("leads.views.supabase_admin_request")
    def test_user_can_set_temporary_password_and_clear_database_flag(self, admin_request):
        user_id = "09a2f1e7-5e1c-4c12-941a-4a56f0a04566"
        account = StaffAccount.objects.create(
            supabase_user_id=user_id,
            email="writer@example.test",
            role="blogger",
            must_change_password=True,
        )
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION="Bearer synthetic")
        with patch("leads.views.claims_from_request", return_value={"sub": user_id, "email": account.email}):
            self.assertEqual(client.get("/api/leads/").status_code, 403)
            self.assertTrue(client.get("/api/portal/permissions/").data["must_change_password"])
            response = client.post(
                "/api/portal/password/",
                {"new_password": "a-very-safe-new-password"},
                format="json",
            )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(StaffAccount.objects.get(supabase_user_id=user_id).must_change_password)
        self.assertEqual(admin_request.call_args.args[1], f"/admin/users/{user_id}")
        self.assertEqual(
            admin_request.call_args.kwargs["payload"],
            {"password": "a-very-safe-new-password"},
        )


class BlogPostTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_public_api_only_returns_published_posts(self):
        published = BlogPost.objects.create(
            title="Safe journeys",
            slug="safe-journeys",
            excerpt="Practical advice for drivers.",
            body="First paragraph.\n\nSecond paragraph.",
            status="published",
            published_at=timezone.now(),
        )
        BlogPost.objects.create(
            title="Internal draft",
            slug="internal-draft",
            excerpt="Not public.",
            body="Draft content.",
            status="draft",
        )

        listing = self.client.get("/api/blog/")
        detail = self.client.get(f"/api/blog/{published.slug}/")
        hidden = self.client.get("/api/blog/internal-draft/")

        self.assertEqual(listing.status_code, 200)
        self.assertEqual(len(listing.data), 1)
        self.assertNotIn("body", listing.data[0])
        self.assertEqual(detail.data["body"], published.body)
        self.assertEqual(hidden.status_code, 404)

    @patch("leads.views.authorised_for")
    def test_blogger_can_publish_an_article(self, authorised_for):
        authorised_for.return_value = {"email": "writer@example.test"}
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION="Bearer synthetic")

        response = client.post(
            "/api/admin/blog-posts/",
            {
                "title": "Roadside guidance",
                "excerpt": "Useful steps after an incident.",
                "body": "Stay safe and contact the relevant services.",
                "status": "published",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["slug"], "roadside-guidance")
        self.assertEqual(response.data["author_email"], "writer@example.test")
        self.assertTrue(BlogPost.objects.filter(slug="roadside-guidance", status="published").exists())
