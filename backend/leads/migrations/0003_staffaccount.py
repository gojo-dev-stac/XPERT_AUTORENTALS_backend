from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("leads", "0002_blogpost"),
    ]

    operations = [
        migrations.CreateModel(
            name="StaffAccount",
            fields=[
                ("supabase_user_id", models.UUIDField(primary_key=True, editable=False, serialize=False)),
                ("email", models.EmailField(max_length=254, unique=True)),
                (
                    "role",
                    models.CharField(
                        choices=[("admin", "Admin"), ("sales", "Sales"), ("blogger", "Blogger")],
                        max_length=10,
                    ),
                ),
                ("is_bootstrap_admin", models.BooleanField(default=False)),
                ("must_change_password", models.BooleanField(default=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("last_sign_in_at", models.DateTimeField(blank=True, null=True)),
            ],
            options={"ordering": ["email"]},
        ),
    ]
