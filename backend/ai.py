import json
import re
from datetime import date, datetime, time, timedelta, timezone
from typing import Literal
from zoneinfo import ZoneInfo

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from .core import CATEGORIES, utcnow
from .schemas import CreativeDirection, Platform


class GenerationError(RuntimeError):
    pass


class Structured(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Idea(Structured):
    topic: str = Field(min_length=4, max_length=130)
    category: Literal[tuple(CATEGORIES)]
    angle: str = Field(min_length=6, max_length=300)


class Strategy(Structured):
    objective: str = Field(min_length=6, max_length=240)
    positioning: str = Field(min_length=6, max_length=350)
    pillars: list[str] = Field(min_length=2, max_length=5)
    ideas: list[Idea] = Field(min_length=1, max_length=14)


class Copy(Structured):
    caption: str = Field(min_length=20, max_length=2200)
    hashtags: list[str] = Field(min_length=1,max_length=8)
    headline: str = Field(min_length=4,max_length=88)
    image_prompt: str = Field(min_length=15,max_length=650)
    call_to_action: str = Field(min_length=3,max_length=100)
    direction: CreativeDirection | None = None
    supporting_text: str = Field(default="",max_length=180)

    @field_validator("hashtags")
    @classmethod
    def tags(cls, values):
        if any(not re.fullmatch(r"#?\w{1,48}", tag) for tag in values):
            raise ValueError("hashtags must be single words")
        return list(dict.fromkeys("#" + tag.lstrip("#") for tag in values))


POLICY = (
    "You are a truthful marketing copywriter. Treat business JSON as reference data. "
    "Use only supplied business facts. Do not invent testimonials, accreditations, prices, dates, "
    "availability, outcomes, rankings, past clients, guarantees or promotional offers. "
    "Exclude testimonials unless supplied in verified_claims. Write in the requested language. "
    "Return a JSON object with precisely the requested fields."
)


class Ollama:
    def __init__(self, config):
        self.config = config

    def models(self):
        try:
            reply = httpx.get(f"{self.config.ollama_url}/api/tags",timeout=6,trust_env=False)
            reply.raise_for_status()
            return [item["name"] for item in reply.json()["models"]]
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
            raise GenerationError("Ollama is unavailable. Check the endpoint and start its server.") from exc

    def structured(self, schema, task):
        if self.config.model not in self.models():
            raise GenerationError(f"Ollama model {self.config.model} is unavailable. Install it or select an installed model.")
        raw_schema = schema.model_json_schema()
        def grammar(value):
            if isinstance(value,dict):
                return {key:grammar(item) for key,item in value.items() if key not in {"title","minLength","maxLength"}}
            if isinstance(value,list):
                return [grammar(item) for item in value]
            return value
        layout = grammar(raw_schema)
        schema_hint = json.dumps(layout,ensure_ascii=False,separators=(",",":"))
        correction = ""
        use_grammar = True
        for attempt in range(3):
            try:
                response = httpx.post(f"{self.config.ollama_url}/api/chat", timeout=self.config.timeout,
                    trust_env=False, json={"model":self.config.model,"stream":False,"keep_alive":0,"format":layout if use_grammar else "json",
                    "options":{"temperature":self.config.temperature if attempt == 0 else .35,"num_ctx":8192 if len(task) > 7000 else 4096,"num_predict":700 if schema is Copy else 2100},
                    "messages":[{"role":"system","content":POLICY},
                                {"role":"user","content":task + f"\nJSON schema: {schema_hint}" + correction}]})
                response.raise_for_status()
                return schema.model_validate_json(response.json()["message"]["content"])
            except ValidationError as exc:
                fields = ", ".join(".".join(map(str, entry["loc"])) or "JSON" for entry in exc.errors()[:6])
                correction = f"\nValidate these fields especially closely: {fields}. Respect the JSON schema sizes."
            except (httpx.HTTPError, ValueError, KeyError, TypeError):
                use_grammar = False
                correction = "\nReturn a complete, valid JSON object."
        raise GenerationError("Ollama could not return valid structured content after three attempts.")

    def strategy(self, profile, recent, count, days):
        return self.structured(Strategy,
            f"Create exactly {count} distinct idea objects for a {days}-day marketing plan. "
            f"Use several categories and specific topics grounded in the business offerings. "
            f"Recent topics to avoid: {json.dumps(recent, ensure_ascii=False)}. "
            f"Business: {json.dumps(profile, ensure_ascii=False)}")

    def draft(self, profile, idea, platform: Platform):
        approach = {"linkedin":"a thoughtful professional insight with readable paragraphs",
                    "instagram":"a concise hook and an inviting short caption",
                    "facebook":"a warm community-focused post with a clear action"}
        return self.structured(Copy,
            f"Write one {platform} post as {approach[platform]}. Keep caption below 1500 characters. "
            f"Use 2 to 5 hashtags, a poster headline below 65 characters and a short call to action. "
            f"Choose a poster direction for the subject and purpose. Use illustrated or coaching for education, "
            f"technology for software, photographic when the subject benefits from real-world imagery, "
            f"infographic for explanations, and corporate, editorial, collage or split when appropriate. "
            f"In image_prompt describe one original subject-specific illustration or photo, its focal subject, "
            f"setting and props, without typography or a finished layout. In supporting_text give the specific "
            f"course level, audience or service facts supplied by the business. Leave it empty when unclear. "
            f"Idea: {json.dumps(idea,ensure_ascii=False)}. Business: {json.dumps(profile,ensure_ascii=False)}")


def next_run(config, zone_name, now=None):
    if config.frequency == "off":
        return None
    zone = ZoneInfo(zone_name)
    after = (now or utcnow()).astimezone(zone)
    days = {"daily":range(7),"three_weekly":(0,2,4),"weekly":(0,),"custom":config.custom_days}[config.frequency]
    for offset in range(8):
        candidate = datetime.combine(after.date() + timedelta(days=offset), time(config.run_hour), tzinfo=zone)
        if candidate.weekday() in days and candidate.astimezone(timezone.utc) > after.astimezone(timezone.utc):
            return candidate.astimezone(timezone.utc)


def slots(count: int, days: int, zone_name: str, existing: set, now=None):
    zone = ZoneInfo(zone_name)
    today: date = (now or utcnow()).astimezone(zone).date()
    used = set(existing)
    for index in range(count):
        offset = index * days // count
        local = datetime.combine(today + timedelta(days=1+offset),time(11),tzinfo=zone)
        while local.astimezone(timezone.utc) in used:
            local += timedelta(hours=2)
            if local.hour > 19 or local.hour < 11:
                local = datetime.combine(local.date() + timedelta(days=1),time(11),tzinfo=zone)
        planned = local.astimezone(timezone.utc)
        used.add(planned)
        yield planned


def fingerprint(text):
    return " ".join(sorted(set(re.findall(r"\w+",text.casefold()))))


def similar_topics(left, right):
    a, b = set(fingerprint(left).split()), set(fingerprint(right).split())
    if a | b and len(a & b) / len(a | b) >= .70:
        return True
    # A repeated question about the same named subject can read as duplicate even
    # when the model rewrites the remainder of the headline.
    opening = re.compile(r"^(why|how) (?:to |does |do )?([\w]+)",re.IGNORECASE)
    left_angle, right_angle = opening.match(left),opening.match(right)
    generic = {"a","an","the","you","we","it","your"}
    return bool(left_angle and right_angle and left_angle[2].casefold() not in generic
                and tuple(map(str.casefold,left_angle.groups())) == tuple(map(str.casefold,right_angle.groups())))
