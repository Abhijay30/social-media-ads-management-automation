import os
import re
from datetime import datetime, timezone
from typing import Annotated, Literal
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from .core import PLATFORMS

Platform = Literal["linkedin", "instagram", "facebook"]

CreativeDirection = Literal[
    "illustrated", "split", "editorial", "photographic", "coaching",
    "technology", "collage", "corporate", "infographic",
]



class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Login(Input):
    email: str = Field(min_length=3, max_length=254)
    password: Annotated[str, StringConstraints(strip_whitespace=False)] = Field(min_length=1, max_length=256)

    @field_validator("email")
    @classmethod
    def valid_email(cls, value):
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value):
            raise ValueError("Enter an email address.")
        return value.lower()


class Register(Login):
    password: Annotated[str, StringConstraints(strip_whitespace=False)] = Field(min_length=12, max_length=256)
    name: str = Field(min_length=1, max_length=120)


class Profile(Input):
    name: str = Field(min_length=2, max_length=120)
    description: str = Field(min_length=10, max_length=2500)
    industry: str = Field(default="", max_length=120)
    website: str = Field(default="", max_length=300)
    offerings: str = Field(default="", max_length=2500)
    audience: str = Field(min_length=3, max_length=600)
    location: str = Field(default="", max_length=180)
    contact: str = Field(default="", max_length=200)
    voice: str = Field(default="Professional and friendly", max_length=200)
    language: str = Field(default="English", max_length=80)
    primary: str = Field(default="#a1432c", pattern=r"^#[0-9a-fA-F]{6}$")
    secondary: str = Field(default="#f6e7db", pattern=r"^#[0-9a-fA-F]{6}$")
    goals: str = Field(min_length=3, max_length=1000)
    verified_claims: str = Field(default="", max_length=2200)
    platforms: list[Platform] = Field(default_factory=lambda: list(PLATFORMS), min_length=1, max_length=3)

    @field_validator("platforms")
    @classmethod
    def unique_platforms(cls, value):
        return list(dict.fromkeys(value))


def endpoint(value, service):
    parsed = urlsplit(value)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("Use a valid HTTP or HTTPS service URL without credentials.")
    if parsed.query or parsed.fragment:
        raise ValueError("Service URLs cannot include a query or fragment.")
    supplied = os.getenv(f"{service}_BASE_URL", "").rstrip("/")
    if value.rstrip("/") == supplied and supplied:
        return supplied
    if parsed.hostname not in {"127.0.0.1", "localhost", "::1"}:
        raise ValueError("Remote services must be explicitly configured in the server environment.")
    # Fix service ports to server configuration. This also avoids probing other local applications.
    default_port = 11434 if service == "OLLAMA" else 8188
    if parsed.port != default_port or parsed.path not in ("", "/"):
        raise ValueError(f"Use the local {service} service on port {default_port} or its configured server URL.")
    return value.rstrip("/")


class AIConfig(Input):
    ollama_url: str = Field(default_factory=lambda: os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434"))
    model: str = Field(default_factory=lambda: os.getenv("OLLAMA_MODEL", "qwen3:4b-instruct-2507-q4_K_M"),
                       pattern=r"^[a-zA-Z0-9][a-zA-Z0-9._:/-]{0,99}$")
    image_mode: Literal["template", "comfyui"] = "comfyui"
    image_url: str = Field(default_factory=lambda: os.getenv("COMFYUI_BASE_URL", "http://127.0.0.1:8188"))
    image_model: str = Field(default_factory=lambda: os.getenv("COMFYUI_MODEL", "sd_xl_base_1.0.safetensors"),
                             min_length=1, max_length=160)
    width: int = Field(default=1024, ge=384, le=1200)
    height: int = Field(default=1024, ge=384, le=1350)
    timeout: int = Field(default=240, ge=20, le=600)
    steps: int = Field(default=18, ge=4, le=60)
    image_timeout: int = Field(default=600, ge=30, le=1800)
    reference_strength: float = Field(default=.28, ge=.10, le=.65)
    temperature: float = Field(default=.65, ge=0, le=1.5)
    frequency: Literal["off","daily","three_weekly","weekly","custom"] = "weekly"
    custom_days: list[int] = Field(default_factory=lambda: [0, 2, 4], max_length=7)
    run_hour: int = Field(default=9, ge=0, le=23)
    batch_size: int = Field(default=5, ge=1, le=14)

    @field_validator("ollama_url", "image_url")
    @classmethod
    def valid_endpoint(cls, value, info):
        return endpoint(value, "OLLAMA" if info.field_name == "ollama_url" else "COMFYUI")

    @field_validator("custom_days")
    @classmethod
    def valid_days(cls, value):
        if not value or min(value) < 0 or max(value) > 6:
            raise ValueError("Select one or more weekdays (Monday is 0).")
        return sorted(set(value))


class Settings(Input):
    timezone: str = "Asia/Kolkata"
    notifications: bool = True

    @field_validator("timezone")
    @classmethod
    def valid_zone(cls, value):
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError("Enter a valid IANA timezone.") from exc
        return value


class Member(Input):
    email: str = Field(min_length=3, max_length=254)


class Plan(Input):
    days: int = Field(default=7, ge=1, le=31)
    count: int = Field(default=5, ge=1, le=14)


class PostEdit(Input):
    revision: int = Field(ge=1)
    topic: str = Field(min_length=3, max_length=180)
    caption: str = Field(max_length=5000)
    hashtags: list[str] = Field(max_length=25)
    media_ids: list[int] = Field(max_length=10)
    account_id: int | None = None
    scheduled_at: datetime | None = None
    headline: str = Field(default="", max_length=94)
    call_to_action: str = Field(default="", max_length=110)
    image_prompt: str = Field(default="", max_length=800)
    supporting_text: str | None = Field(default=None, max_length=240)
    direction: CreativeDirection | Literal["auto"] | None = None

    @field_validator("hashtags")
    @classmethod
    def normalize_tags(cls, value):
        tags = ["#" + tag.strip().lstrip("#") for tag in value]
        if any(not re.fullmatch(r"#[\w]{1,48}", tag) for tag in tags):
            raise ValueError("Use letters, digits or underscores in hashtags.")
        return list(dict.fromkeys(tags))

    @field_validator("scheduled_at")
    @classmethod
    def normalize_time(cls, value):
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError("Include the publishing timezone offset.")
        return value.astimezone(timezone.utc)


class Revision(Input):
    revision: int = Field(ge=1)


class Choice(Input):
    choice: int = Field(ge=0, le=499)
