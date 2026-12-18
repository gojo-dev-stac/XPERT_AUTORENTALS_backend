import re
from datetime import date

from django.utils import timezone
from django.utils.text import slugify
from rest_framework import serializers

from .models import BlogPost, Lead


ENQUIRY_TYPES = {"replacement", "taxi", "private-hire", "accident", "other"}
FAULT_OPTIONS = {"Not my fault", "My fault", "Unsure"}
METHODS = {"Phone", "Email"}
VEHICLE_TYPES = {
    "Hatchback",
    "Saloon",
    "Estate",
    "SUV / 4x4",
    "MPV / Minibus",
    "Van",
    "Taxi / Hackney carriage",
    "Private-hire vehicle",
    "Other",
    "Not applicable",
}


class LeadCreateSerializer(serializers.ModelSerializer):
    date = serializers.CharField(required=False, allow_blank=True, write_only=True)

    class Meta:
        model = Lead
        fields = (
            "mode",
            "type",
            "accident",
            "fault",
            "accident_date",
            "date",
            "vehicle",
            "needs",
            "message",
            "name",
            "phone",
            "email",
            "preferred",
            "consent",
            "website",
        )
        extra_kwargs = {
            "mode": {"required": True},
            "name": {"required": True, "trim_whitespace": True},
            "consent": {"required": True},
        }

    website = serializers.CharField(required=False, allow_blank=True, write_only=True)

    def validate(self, data):
        if data.pop("website", ""):
            raise serializers.ValidationError("Spam submission rejected.")
        date_value = data.pop("date", "")
        if date_value:
            try:
                data["accident_date"] = date.fromisoformat(date_value)
            except ValueError:
                raise serializers.ValidationError({"date": "Enter a valid date."})
        if data["consent"] is not True:
            raise serializers.ValidationError({"consent": "Please confirm we can contact you."})

        mode = data["mode"]
        if mode not in {"enquiry", "callback", "message"}:
            raise serializers.ValidationError({"mode": "Invalid enquiry mode."})

        name = data["name"].strip()
        if not name or len(name) > 100 or not any(character.isalpha() for character in name):
            raise serializers.ValidationError({"name": "Please enter a valid name."})

        phone = data.get("phone", "").strip()
        email = data.get("email", "").strip()
        preferred = data.get("preferred", "")

        if mode == "enquiry":
            if data.get("type") not in ENQUIRY_TYPES:
                raise serializers.ValidationError({"type": "Choose an enquiry type."})
            if data.get("accident") not in {"Yes", "No"}:
                raise serializers.ValidationError({"accident": "Please select yes or no."})
            if data["accident"] == "Yes":
                if data.get("fault") not in FAULT_OPTIONS:
                    raise serializers.ValidationError({"fault": "Select an option."})
                accident_date = data.get("accident_date")
                if accident_date and accident_date > date.today():
                    raise serializers.ValidationError({"accident_date": "Date cannot be in the future."})
            type_value = data["type"]
            if type_value in {"replacement", "taxi", "private-hire"}:
                if data.get("vehicle") not in VEHICLE_TYPES:
                    raise serializers.ValidationError({"vehicle": "Select a vehicle type."})
                if not data.get("needs", "").strip():
                    raise serializers.ValidationError({"needs": "Tell us what you need."})
            if preferred not in METHODS:
                raise serializers.ValidationError({"preferred": "Choose a contact method."})
        elif mode == "callback":
            preferred = "Phone"
            data["email"] = ""
        elif mode == "message":
            preferred = "Email"
            data["phone"] = ""
            if not data.get("message", "").strip():
                raise serializers.ValidationError({"message": "Please tell us how we can help."})

        need_phone = mode == "callback" or (mode == "enquiry" and preferred == "Phone")
        need_email = mode == "message" or (mode == "enquiry" and preferred == "Email")
        if phone or need_phone:
            digits = re.sub(r"\D", "", phone)
            if not re.fullmatch(r"\+?[0-9(). -]+", phone) or not 7 <= len(digits) <= 15:
                raise serializers.ValidationError({"phone": "Enter a valid phone number."})
        if email or need_email:
            if not re.fullmatch(r"[^\s@<>]+@[^\s@<>]+\.[^\s@<>.]+", email) or len(email) > 254:
                raise serializers.ValidationError({"email": "Enter a valid email address."})

        data["preferred"] = preferred
        data["name"] = name
        data["phone"] = phone
        data["email"] = email
        data["consent"] = True
        return data


class BlogPostSerializer(serializers.ModelSerializer):
    class Meta:
        model = BlogPost
        fields = (
            "id",
            "title",
            "slug",
            "excerpt",
            "body",
            "cover_image_url",
            "status",
            "author_email",
            "published_at",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "slug", "author_email", "published_at", "created_at", "updated_at")

    def validate_cover_image_url(self, value):
        if value and not value.startswith("https://"):
            raise serializers.ValidationError("Cover image URLs must use HTTPS.")
        return value

    def create(self, validated_data):
        base_slug = slugify(validated_data["title"])[:220] or "post"
        slug = base_slug
        suffix = 2
        while BlogPost.objects.filter(slug=slug).exists():
            ending = f"-{suffix}"
            slug = f"{base_slug[:220 - len(ending)]}{ending}"
            suffix += 1
        validated_data["slug"] = slug
        validated_data["published_at"] = (
            timezone.now() if validated_data.get("status") == "published" else None
        )
        return super().create(validated_data)

    def update(self, instance, validated_data):
        status = validated_data.get("status", instance.status)
        if status == "published" and not instance.published_at:
            validated_data["published_at"] = timezone.now()
        elif status == "draft":
            validated_data["published_at"] = None
        return super().update(instance, validated_data)
