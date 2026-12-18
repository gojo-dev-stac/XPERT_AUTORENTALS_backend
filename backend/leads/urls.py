from django.urls import path

from .views import (
    create_lead,
    get_published_post,
    list_leads,
    list_published_posts,
    manage_blog_post,
    manage_blog_posts,
    manage_team_users,
    portal_permissions,
    set_temporary_password,
    update_lead,
    update_team_user_role,
)

urlpatterns = [
    path("enquiries/", create_lead, name="create-enquiry"),
    path("leads/", list_leads, name="list-leads"),
    path("leads/<int:lead_id>/", update_lead, name="update-lead"),
    path("portal/permissions/", portal_permissions, name="portal-permissions"),
    path("portal/password/", set_temporary_password, name="set-temporary-password"),
    path("admin/users/", manage_team_users, name="manage-team-users"),
    path("admin/users/<str:user_id>/", update_team_user_role, name="update-team-user-role"),
    path("admin/blog-posts/", manage_blog_posts, name="manage-blog-posts"),
    path("admin/blog-posts/<int:post_id>/", manage_blog_post, name="manage-blog-post"),
    path("blog/", list_published_posts, name="published-blog-posts"),
    path("blog/<slug:slug>/", get_published_post, name="published-blog-post"),
]
