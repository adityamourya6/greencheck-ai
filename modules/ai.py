"""Connect AI mode to OpenAI or any OpenAI-compatible provider, such as NVIDIA's free API catalog."""

import json
import re

from openai import OpenAI
from pydantic import ValidationError

from config import EXTRACTION_TIMEOUT, OPENAI_MODEL

PROVIDERS = {
    "OpenAI": {"base_url": None, "model": OPENAI_MODEL, "key_hint": "sk-…"},
    "NVIDIA (free API key)": {
        "base_url": "https://integrate.api.nvidia.com/v1",
        "model": "nvidia/nemotron-3.5-lightning-30b-a3b",
        "key_hint": "nvapi-…",
    },
    "Other OpenAI-compatible": {"base_url": "", "model": "", "key_hint": "API key"},
}


class ChatClient:
    """Structured output through plain chat completions, validated locally against the schema."""

    def __init__(self, api_key, base_url, model):
        self.model = model
        # Responses stream, so this limits silence between tokens, not total generation time.
        self.client = OpenAI(
            api_key=api_key, base_url=base_url, timeout=EXTRACTION_TIMEOUT * 3, max_retries=0
        )

    def complete(self, messages, max_tokens):
        stream = self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            max_tokens=max_tokens,
            temperature=0,
            stream=True,
        )
        parts, finish = [], None
        for chunk in stream:
            if not chunk.choices:
                continue
            choice = chunk.choices[0]
            parts.append(getattr(choice.delta, "content", None) or "")
            finish = choice.finish_reason or finish
        return "".join(parts), finish

    def parse(self, instructions, payload, schema, max_tokens):
        # "/no_think" asks reasoning models (e.g. Nemotron) to answer directly; others ignore it.
        system = (
            f"/no_think\n{instructions.strip()}\n\nRespond with one JSON object only: no prose "
            "and no code fences. It must validate against this JSON Schema:\n"
            + json.dumps(schema.model_json_schema())
        )
        messages = [{"role": "system", "content": system}, {"role": "user", "content": payload}]
        for _ in range(2):
            # Headroom for models that still reason before answering.
            text, finish = self.complete(messages, max(max_tokens * 2, 8000))
            if finish == "length":
                raise ValueError("The model response was cut off.")
            try:
                return schema.model_validate_json(json_object(text))
            except ValidationError:
                messages += [
                    {"role": "assistant", "content": text},
                    {"role": "user", "content": "Invalid. Return only the corrected JSON object."},
                ]
        raise ValueError("The model did not return valid structured output.")


def json_object(text):
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL)
    start, end = text.find("{"), text.rfind("}")
    return text[start : end + 1] if start != -1 and end > start else text


def create_client(api_key, provider="OpenAI", model=None, base_url=None):
    settings = PROVIDERS.get(provider, PROVIDERS["Other OpenAI-compatible"])
    if provider == "OpenAI":
        # OpenAI keeps native structured outputs and web search; the model comes from OPENAI_MODEL.
        return OpenAI(api_key=api_key, timeout=EXTRACTION_TIMEOUT, max_retries=1)
    base_url = base_url or settings["base_url"]
    model = model or settings["model"]
    if not base_url or not model:
        raise ValueError("Enter the provider's base URL and model name.")
    return ChatClient(api_key, base_url, model)
