from django.contrib import admin
from django.urls import include, path
from leads.auth import supabase_admin_login

urlpatterns = [
    path("admin/supabase-login/", supabase_admin_login),
    path("admin/", admin.site.urls),
    path("api/", include("leads.urls")),
]
