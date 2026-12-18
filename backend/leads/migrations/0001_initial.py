from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="Lead",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("reference", models.CharField(editable=False, max_length=18, unique=True)),
                ("mode", models.CharField(choices=[("enquiry", "Vehicle enquiry"), ("callback", "Call request"), ("message", "Contact message")], max_length=10)),
                ("type", models.CharField(blank=True, choices=[("replacement", "Replacement vehicle"), ("taxi", "Taxi replacement vehicle"), ("private-hire", "Private-hire replacement vehicle"), ("accident", "Accident assistance"), ("other", "Other enquiry"), ("", "Not applicable")], max_length=20)),
                ("accident", models.CharField(blank=True, max_length=3)),
                ("fault", models.CharField(blank=True, max_length=20)),
                ("accident_date", models.DateField(blank=True, null=True)),
                ("vehicle", models.CharField(blank=True, max_length=100)),
                ("needs", models.CharField(blank=True, max_length=300)),
                ("message", models.TextField(blank=True, max_length=1000)),
                ("name", models.CharField(max_length=100)),
                ("phone", models.CharField(blank=True, max_length=30)),
                ("email", models.EmailField(blank=True, max_length=254)),
                ("preferred", models.CharField(blank=True, max_length=10)),
                ("consent", models.BooleanField(default=False)),
                ("status", models.CharField(choices=[("new", "New"), ("contacted", "Contacted"), ("qualified", "Qualified"), ("closed", "Closed")], db_index=True, default="new", max_length=20)),
                ("admin_notes", models.TextField(blank=True)),
                ("ip_hash", models.CharField(blank=True, editable=False, max_length=64)),
                ("created_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={"ordering": ["-created_at"]},
        ),
    ]
