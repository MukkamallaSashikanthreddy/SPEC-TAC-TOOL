from __future__ import annotations
import json
import os
from typing import Any
from spec_tac_tool.config import settings


class LLMUnavailable(RuntimeError):
    pass


class LiteLLMClient:
    """Provider-neutral LiteLLM adapter. No LLM key is needed for local deterministic mode."""
    def __init__(self, provider: str | None = None, model: str | None = None):
        self.provider = (provider or settings.llm_provider).lower()
        self.model = model or settings.llm_model

    @property
    def enabled(self) -> bool:
        if self.provider in {"", "none", "off", "disabled"} or not self.model:
            return False
        if self.provider == "gemini":
            return bool(settings.gemini_api_key or os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY"))
        if self.provider == "groq":
            return bool(settings.groq_api_key or os.getenv("GROQ_API_KEY"))
        if self.provider == "openrouter":
            return bool(settings.openrouter_api_key or os.getenv("OPENROUTER_API_KEY"))
        if self.provider == "ollama":
            return True
        return bool(os.getenv("OPENAI_API_KEY"))

    def complete_json(self, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        if not self.enabled:
            raise LLMUnavailable("LLM is not configured. Configure a provider/key/model or use deterministic local planning.")
        try:
            from litellm import completion
        except ImportError as exc:
            raise LLMUnavailable("LiteLLM is not installed. Install requirements.txt to enable agent planning.") from exc
        if self.provider == "gemini":
            api_key = settings.gemini_api_key or os.getenv("GOOGLE_API_KEY", "")
            if api_key:
                os.environ.setdefault("GEMINI_API_KEY", api_key)
        elif self.provider == "groq":
            api_key = settings.groq_api_key or os.getenv("GROQ_API_KEY", "")
            if api_key:
                os.environ.setdefault("GROQ_API_KEY", api_key)
        elif self.provider == "openrouter":
            api_key = settings.openrouter_api_key or os.getenv("OPENROUTER_API_KEY", "")
            if not api_key:
                raise LLMUnavailable("OpenRouter is selected but OPENROUTER_API_KEY is missing.")
        try:
            kwargs = {
                "model": self.model,
                "messages": [{"role": "system", "content": system_prompt}, {"role": "user", "content": user_prompt}],
                "temperature": settings.llm_temperature,
                "timeout": settings.llm_timeout_seconds,
                "response_format": {"type": "json_object"},
                "drop_params": True,
            }
            if self.provider == "ollama":
                kwargs["api_base"] = settings.ollama_api_base
            elif self.provider == "openrouter":
                # Pass the key explicitly so a stale process-level variable cannot override .env.
                kwargs["api_key"] = api_key
                kwargs["api_base"] = settings.openrouter_api_base
            response = completion(**kwargs)
            content = response.choices[0].message.content
            if isinstance(content, list):
                content = "".join(part.get("text", "") for part in content if isinstance(part, dict))
            return json.loads(content)
        except Exception as exc:
            raise LLMUnavailable(f"LLM request failed ({self.provider}/{self.model}): {exc}") from exc
