"""Cached GPT-5.6 Responses API wrapper.

All API-backed pipeline stages use this module, so a request is cached before the next batch
starts and repeat runs are free. Retrieval remains local in :mod:`classlens.taxonomy`.
"""

from __future__ import annotations

import hashlib
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .costs import append_usage, estimate_cost_usd, usage_payload

# Luna is the default for the repeated diagnosis calls. Override with CLASSLENS_MODEL
# for a small, final Terra comparison after the low-cost benchmark is established.
MODEL = os.environ.get("CLASSLENS_MODEL", "gpt-5.6-luna")
CACHE_DIRECTORY = Path(os.environ.get("CLASSLENS_CACHE_DIR", ".cache/llm"))


def _cache_path(
    prompt: str,
    system: str | None,
    temperature: float,
    reasoning_effort: str,
) -> Path:
    payload = json.dumps(
        {
            "model": MODEL,
            "system": system,
            "prompt": prompt,
            "temperature": temperature,
            "reasoning_effort": reasoning_effort,
        },
        sort_keys=True,
    )
    return CACHE_DIRECTORY / f"{hashlib.sha256(payload.encode('utf-8')).hexdigest()}.json"


def complete(
    prompt: str,
    *,
    system: str | None = None,
    temperature: float = 0.0,
    reasoning_effort: str = "medium",
) -> str:
    """Return GPT-5.6's text response.

    Cache by model, system, prompt, temperature, and reasoning effort so re-runs are free.
    """
    cache_path = _cache_path(prompt, system, temperature, reasoning_effort)
    if cache_path.exists():
        cached = json.loads(cache_path.read_text(encoding="utf-8"))
        return str(cached["output_text"])
    if os.environ.get("CLASSLENS_OFFLINE") == "1":
        raise RuntimeError(
            "A required GPT-5.6 response is absent from the local cache while CLASSLENS_OFFLINE=1. "
            "Run this command once with API access, then commit the resulting sample artifact."
        )
    try:
        from dotenv import load_dotenv
        from openai import APIConnectionError, OpenAI, RateLimitError
    except ImportError as error:
        raise RuntimeError(
            "OpenAI dependencies are not installed. Run `python -m pip install -r requirements.txt`."
        ) from error
    load_dotenv()
    if not os.environ.get("OPENAI_API_KEY"):
        raise RuntimeError(
            "OPENAI_API_KEY is not set. Copy .env.example to .env and add your key, or set it in "
            "your environment. Never commit .env."
        )
    client = OpenAI()
    request: dict[str, Any] = {
        "model": MODEL,
        "input": prompt,
        "reasoning": {"effort": reasoning_effort},
    }
    # GPT-5.6 reasoning models reject the temperature parameter. The prompt, reasoning
    # effort, model, and split seed are still fixed and form part of the local-cache key.
    if temperature != 0.0:
        raise ValueError("GPT-5.6 does not support temperature; use the deterministic default 0.0.")
    if system:
        request["instructions"] = system
    response: Any | None = None
    for attempt in range(3):
        try:
            response = client.responses.create(**request)
            break
        except RateLimitError as error:
            if getattr(error, "code", None) == "insufficient_quota":
                raise RuntimeError(
                    "OpenAI API quota is exhausted or unavailable for this key. Check the credit "
                    "balance and project spend limit in platform.openai.com before rerunning. No "
                    "additional ClassLens calls should be made until that is resolved."
                ) from error
            raise
        except APIConnectionError:
            if attempt == 2:
                raise
            time.sleep(2 * (attempt + 1))
    if response is None:
        raise RuntimeError("GPT-5.6 request did not produce a response after retries.")
    output_text = response.output_text
    if not output_text:
        raise RuntimeError("GPT-5.6 returned no text output; inspect the cached request and retry.")
    response_usage = usage_payload(getattr(response, "usage", None))
    input_tokens = int(response_usage.get("input_tokens", 0))
    output_tokens = int(response_usage.get("output_tokens", 0))
    append_usage(
        {
            "at": datetime.now(timezone.utc).isoformat(),
            "model": MODEL,
            "request_hash": cache_path.stem,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "cached_input_tokens": int(
                response_usage.get("input_tokens_details", {}).get("cached_tokens", 0)
            ),
            "estimated_upper_bound_usd": estimate_cost_usd(MODEL, input_tokens, output_tokens),
        }
    )
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(
        json.dumps({"output_text": output_text}, indent=2), encoding="utf-8"
    )
    return output_text


def embed(texts: list[str]) -> list[list[float]]:
    """Optional embeddings via the API. Prefer local embeddings in taxonomy.py for cost."""
    raise NotImplementedError(
        "ClassLens deliberately uses local embeddings. Use Taxonomy.retrieve instead."
    )
