from __future__ import annotations

import logging
import os
import threading
import time
from typing import Any, Dict, Iterator, List, Optional

from dotenv import load_dotenv
from openai import AzureOpenAI

load_dotenv()

logger = logging.getLogger("llm")

_client: Optional[AzureOpenAI] = None
_client_lock = threading.Lock()


def _get_required_env(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


def get_client() -> AzureOpenAI:
    """Return a process-wide singleton AzureOpenAI client.

    Previously a new client was constructed on every chat completion call,
    which meant a new HTTP connection pool, retry config, and credential
    parsing per request. Re-using a single client avoids that overhead and
    lets the underlying httpx pool reuse TCP connections.
    """
    global _client
    if _client is not None:
        return _client
    with _client_lock:
        if _client is None:
            endpoint = _get_required_env("AZURE_OPENAI_ENDPOINT")
            _client = AzureOpenAI(
                azure_endpoint=endpoint,
                api_key=_get_required_env("AZURE_OPENAI_API_KEY"),
                api_version=_get_required_env("AZURE_OPENAI_API_VERSION"),
            )
            logger.info("[llm] AzureOpenAI client initialised endpoint=%s", endpoint)
    return _client


def chat_completion(
    messages: List[Dict[str, Any]],
    temperature: float = 0.2,
    max_tokens: int = 600,
    timeout: float = 60.0,
    label: str = "chat",
) -> str:
    client = get_client()
    deployment = _get_required_env("AZURE_OPENAI_DEPLOYMENT")
    prompt_chars = sum(len(m.get("content", "")) for m in messages)

    started = time.perf_counter()
    logger.info(
        "[llm:%s] start deployment=%s msgs=%d prompt_chars=%d max_tokens=%d "
        "temperature=%.2f timeout=%.1fs",
        label,
        deployment,
        len(messages),
        prompt_chars,
        max_tokens,
        temperature,
        timeout,
    )
    try:
        response = client.with_options(timeout=timeout).chat.completions.create(
            model=deployment,
            messages=messages,
            temperature=temperature,
            max_completion_tokens=max_tokens,
        )
    except Exception as exc:
        elapsed_ms = (time.perf_counter() - started) * 1000
        logger.warning(
            "[llm:%s] failed after %.0fms: %s",
            label,
            elapsed_ms,
            exc,
        )
        raise

    elapsed_ms = (time.perf_counter() - started) * 1000
    content = response.choices[0].message.content or ""
    usage = getattr(response, "usage", None)
    prompt_tokens = getattr(usage, "prompt_tokens", None) if usage else None
    completion_tokens = getattr(usage, "completion_tokens", None) if usage else None
    total_tokens = getattr(usage, "total_tokens", None) if usage else None
    finish_reason = response.choices[0].finish_reason if response.choices else None
    tokens_per_sec = (
        (completion_tokens / (elapsed_ms / 1000.0))
        if completion_tokens and elapsed_ms > 0
        else None
    )
    logger.info(
        "[llm:%s] done in %.0fms response_chars=%d finish=%s "
        "tokens(prompt=%s, completion=%s, total=%s) gen_rate=%s tok/s",
        label,
        elapsed_ms,
        len(content),
        finish_reason,
        prompt_tokens,
        completion_tokens,
        total_tokens,
        f"{tokens_per_sec:.1f}" if tokens_per_sec is not None else "n/a",
    )
    return content


def chat_completion_stream(
    messages: List[Dict[str, Any]],
    temperature: float = 0.2,
    max_tokens: int = 600,
    timeout: float = 60.0,
    label: str = "chat",
) -> Iterator[str]:
    client = get_client()
    deployment = _get_required_env("AZURE_OPENAI_DEPLOYMENT")
    prompt_chars = sum(len(m.get("content", "")) for m in messages)

    started = time.perf_counter()
    logger.info(
        "[llm:%s] start deployment=%s msgs=%d prompt_chars=%d max_tokens=%d "
        "temperature=%.2f timeout=%.1fs stream=True",
        label,
        deployment,
        len(messages),
        prompt_chars,
        max_tokens,
        temperature,
        timeout,
    )
    response_chars = 0
    finish_reason = None
    try:
        stream = client.with_options(timeout=timeout).chat.completions.create(
            model=deployment,
            messages=messages,
            temperature=temperature,
            max_completion_tokens=max_tokens,
            stream=True,
        )
        for event in stream:
            if not event.choices:
                continue
            choice = event.choices[0]
            finish_reason = choice.finish_reason or finish_reason
            delta = choice.delta.content if choice.delta else None
            if delta:
                response_chars += len(delta)
                yield delta
    except Exception as exc:
        elapsed_ms = (time.perf_counter() - started) * 1000
        logger.warning(
            "[llm:%s] stream failed after %.0fms: %s",
            label,
            elapsed_ms,
            exc,
        )
        raise

    elapsed_ms = (time.perf_counter() - started) * 1000
    logger.info(
        "[llm:%s] stream done in %.0fms response_chars=%d finish=%s",
        label,
        elapsed_ms,
        response_chars,
        finish_reason,
    )
