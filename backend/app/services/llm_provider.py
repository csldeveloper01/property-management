"""
Modular, provider-independent LLM Evidence Intelligence interface.

Maintains strict separation from the deterministic DAPCR engine:
  - This layer extracts and interprets candidate information from text.
  - It NEVER determines truth, assigns legal responsibility, or fabricates missing facts.
  - All structured outputs are validated through Pydantic schemas.
  - API credentials are read exclusively from backend environment variables.
"""

from __future__ import annotations

import json
import time
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

import httpx
from pydantic import BaseModel, Field, ValidationError

from app.config import settings


# -------------------- Pydantic Structured Extraction Schema --------------------

class ExtractedCandidateClaim(BaseModel):
    claimant: str = Field(default="Unknown")
    location: str = Field(default="Unspecified location")
    condition_type: str = Field(default="Condition observation")
    polarity: str = Field(default="UNKNOWN", pattern="^(PRESENT|ABSENT|REPAIRED|UNKNOWN)$")
    description: str
    source_passage: str = Field(default="")
    claimed_event_date: Optional[str] = None
    machine_confidence: Optional[str] = None  # Qualitative label if model provides one


class LLMExtractionPayload(BaseModel):
    document_summary: str = ""
    candidate_dates: List[Dict[str, str]] = Field(default_factory=list)
    locations_mentioned: List[str] = Field(default_factory=list)
    stakeholder_statements: List[str] = Field(default_factory=list)
    damage_descriptions: List[str] = Field(default_factory=list)
    repair_activities: List[str] = Field(default_factory=list)
    candidate_claims: List[ExtractedCandidateClaim] = Field(default_factory=list)


class LLMExtractionOutcome(BaseModel):
    status: str  # SUCCESS | UNAVAILABLE | FAILED
    provider: str
    model: Optional[str] = None
    payload: Optional[LLMExtractionPayload] = None
    error_message: Optional[str] = None
    note: str = ""


SYSTEM_PROMPT = (
    "You are a property evidence extraction assistant. Extract ONLY facts explicitly stated "
    "in the supplied evidence text. Never invent dates, locations, or claims. If a date is "
    "missing or ambiguous, leave claimed_event_date as null. Do NOT assign fault or legal liability. "
    "Respond ONLY with valid JSON matching this schema:\n"
    "{\n"
    '  "document_summary": "short factual summary",\n'
    '  "candidate_dates": [{"raw": "...", "context": "..."}],\n'
    '  "locations_mentioned": ["..."],\n'
    '  "stakeholder_statements": ["..."],\n'
    '  "damage_descriptions": ["..."],\n'
    '  "repair_activities": ["..."],\n'
    '  "candidate_claims": [\n'
    '    {\n'
    '      "claimant": "Tenant|Property owner|Inspector|Maintenance team|Other",\n'
    '      "location": "...",\n'
    '      "condition_type": "...",\n'
    '      "polarity": "PRESENT|ABSENT|REPAIRED|UNKNOWN",\n'
    '      "description": "...",\n'
    '      "source_passage": "exact quote from text",\n'
    '      "claimed_event_date": "YYYY-MM-DD or null",\n'
    '      "machine_confidence": "LOW|MEDIUM|HIGH"\n'
    "    }\n"
    "  ]\n"
    "}"
)


class BaseLLMProvider(ABC):
    name: str = "base"

    @abstractmethod
    def is_configured(self) -> bool:
        ...

    @abstractmethod
    def extract_structured(self, text: str, metadata: Dict[str, Any]) -> LLMExtractionOutcome:
        ...


class UnavailableLLMProvider(BaseLLMProvider):
    name = "none"

    def is_configured(self) -> bool:
        return False

    def extract_structured(self, text: str, metadata: Dict[str, Any]) -> LLMExtractionOutcome:
        return LLMExtractionOutcome(
            status="UNAVAILABLE",
            provider="none",
            model=None,
            payload=None,
            error_message=None,
            note=(
                "No external LLM provider is configured (LLM_PROVIDER=none). "
                "Using deterministic rule-based text extraction only."
            ),
        )


class OpenAICompatibleLLMProvider(BaseLLMProvider):
    """Works with OpenAI, Azure-compatible gateways, OpenRouter, Together, vLLM, or Ollama /v1 endpoints."""

    def __init__(self, base_url: str, api_key: str, model: str, timeout: int = 30, max_retries: int = 1):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.timeout = timeout
        self.max_retries = max(0, max_retries)
        self.name = settings.LLM_PROVIDER or "openai_compatible"

    def is_configured(self) -> bool:
        return bool(self.base_url and self.model and (self.api_key or "localhost" in self.base_url or "127.0.0.1" in self.base_url))

    def extract_structured(self, text: str, metadata: Dict[str, Any]) -> LLMExtractionOutcome:
        if not self.is_configured():
            return LLMExtractionOutcome(
                status="UNAVAILABLE",
                provider=self.name,
                model=self.model or None,
                error_message="LLM provider configuration is incomplete (check LLM_BASE_URL, LLM_MODEL, LLM_API_KEY).",
                note="Falling back to deterministic text extraction.",
            )

        endpoint = f"{self.base_url}/chat/completions"
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        user_prompt = (
            f"Evidence metadata: category={metadata.get('category')}, "
            f"stakeholder={metadata.get('stakeholder')}, "
            f"filename={metadata.get('filename')}\n\n"
            f"Evidence text:\n{text[:12000]}"
        )
        body = {
            "model": self.model,
            "temperature": 0.0,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
        }

        last_error = ""
        for attempt in range(self.max_retries + 1):
            try:
                with httpx.Client(timeout=self.timeout) as client:
                    resp = client.post(endpoint, headers=headers, json=body)
                if resp.status_code >= 400:
                    last_error = f"LLM HTTP {resp.status_code}: {resp.text[:300]}"
                    if attempt < self.max_retries:
                        time.sleep(0.5 * (attempt + 1))
                        continue
                    break

                raw_json = resp.json()
                content = raw_json["choices"][0]["message"]["content"]
                parsed = json.loads(content)
                validated = LLMExtractionPayload.model_validate(parsed)
                return LLMExtractionOutcome(
                    status="SUCCESS",
                    provider=self.name,
                    model=self.model,
                    payload=validated,
                    note="Machine-extracted candidate data validated via Pydantic schema. Requires human review.",
                )
            except (httpx.HTTPError, KeyError, json.JSONDecodeError, ValidationError) as exc:
                last_error = f"LLM extraction error: {exc}"
                if attempt < self.max_retries:
                    time.sleep(0.5 * (attempt + 1))
                    continue
                break

        return LLMExtractionOutcome(
            status="FAILED",
            provider=self.name,
            model=self.model,
            payload=None,
            error_message=last_error or "Unknown LLM extraction failure.",
            note="Original evidence preserved. Falling back to deterministic extraction.",
        )


def get_llm_provider() -> BaseLLMProvider:
    provider = (settings.LLM_PROVIDER or "none").strip().lower()
    if provider == "none" or not provider:
        return UnavailableLLMProvider()
    if provider in ("openai_compatible", "openai", "ollama"):
        base_url = settings.LLM_BASE_URL
        if not base_url:
            if provider == "openai":
                base_url = "https://api.openai.com/v1"
            elif provider == "ollama":
                base_url = "http://127.0.0.1:11434/v1"
        return OpenAICompatibleLLMProvider(
            base_url=base_url,
            api_key=settings.LLM_API_KEY,
            model=settings.LLM_MODEL,
            timeout=settings.LLM_TIMEOUT_SECONDS,
            max_retries=settings.LLM_MAX_RETRIES,
        )
    return UnavailableLLMProvider()


def get_llm_status_info() -> Dict[str, Any]:
    p = get_llm_provider()
    return {
        "provider": p.name,
        "configured": p.is_configured(),
        "model": settings.LLM_MODEL if p.is_configured() else None,
        "note": (
            "LLM extraction active (machine outputs require human review)."
            if p.is_configured()
            else "No LLM provider configured; deterministic rule-based extraction is active."
        ),
    }
