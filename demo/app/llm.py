"""Fake and real LLM clients.

The fake client returns canned answers and can fail on purpose so retries
can be exercised. The real client calls gpt-4o-mini and prices tokens with
the rates in ``COST_RATES``.
"""

import asyncio
import os
import random

from dotenv import load_dotenv
from pathlib import Path
from openai import AsyncOpenAI
from .main import Answer, AskQuestions
import tiktoken


SYSTEM_PROMPT = "You are a concise, helpful assistant. Answer in at most 3 sentences."

load_dotenv() 

client = AsyncOpenAI(api_key=os.getenv("OPENAI_API_KEY"),base_url="https://openai.vocareum.com/v1")

enc = tiktoken.encoding_for_model("gpt-4o-mini")

COST_RATES = {
    "gpt-4o-mini": (0.15, 0.60)  # USD per 1M tokens (input, output)
}


_CANNED = {
    "rag": "RAG grounds an LLM's answer in retrieved documents rather than its training data.",
    "vector": "Vector databases store embeddings and power semantic search, RAG retrieval, and recommendations.",
    "hallucin": "LLMs hallucinate when they produce confident text not grounded in evidence.",
    "pydantic": "Pydantic gives you typed classes that validate data at runtime — ideal for checking LLM output shapes.",
    "async": "Async lets one program progress many I/O-bound tasks at once by yielding to the event loop while awaiting.",
    "embedding": "An embedding is a fixed-length vector whose distance correlates with semantic similarity.",
    "agent": "An agent is a loop that uses an LLM to decide what to do next.",
    "backoff": "Exponential backoff doubles the wait between retries so a flaky API can recover.",
}
class TransientLLMError(Exception):
    """A temporary failure worth retrying (timeouts, rate limits, server errors, the fake's failures)."""


class BackendNotConfigured(Exception):
    """The real backend was requested but no API key is available."""


class ProviderError(Exception):
    """A permanent error from the provider (wrong key, bad model name...). Retrying will not help."""


def _pick_a_random_canned_response(text:str)->str:
    """Return the canned sentence whose keyword appears in ``text``."""
    lower = text.lower()
    for key,value in _CANNED.items():
        if key in lower:
            return value
    return text

async def _prepare(questions: AskQuestions) -> None:
    """Wait briefly, then maybe raise a retryable or permanent fake error."""
    await asyncio.sleep(random.uniform(100, 1000) / 1000)
    if random.random() < questions.fail_rate:
        raise TransientLLMError("Fake LLM failed")
    if questions.backend == "real" and not os.getenv("OPENAI_API_KEY"):
        raise BackendNotConfigured("Real backend requested but no API key is available")
    if random.random() < 0.5:
        raise ProviderError("Fake LLM provider error")


async def fake_llm_call(questions: AskQuestions) -> Answer:
    """Return one canned answer after the fake failure checks."""
    await _prepare(questions)
    words = [word async for word in stream_answer(questions.question)]
    return Answer(
        answer="".join(words),
        backend="fake",
        retries=0,
        latency_ms=0,
        cost_used=0,
        prompt_tokens=0,
        completion_tokens=0,
        total_tokens=0,
        prompt_cost=0,
        completion_cost=0,
        total_cost=0
    )
async def stream_llm(questions: AskQuestions):
    """Yield the canned answer one word at a time after the fake failure checks."""
    await _prepare(questions)
    async for word in stream_answer(questions.question):
        yield word


async def stream_answer(question:str):
    """Yield the canned answer for ``question`` word by word."""
    answer = _pick_a_random_canned_response(question)
    for word in answer.split():
        yield word + " "
        await asyncio.sleep(0.04)

async def real_llm_call(questions:AskQuestions)->Answer:
    """Return one finished gpt-4o-mini answer with token counts and cost."""
    response = await client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {
                "role":"system",
                "content":SYSTEM_PROMPT
            },
            {
                "role":"user",
                "content":questions.question
            }
        ],
        temperature=0.2,
        stream=False,
        max_tokens=300,
    )
    text = response.choices[0].message.content or ""
    usage = response.usage
    prompt_tokens = usage.prompt_tokens if usage else 0
    completion_tokens = usage.completion_tokens if usage else 0
    total_tokens = usage.total_tokens if usage else prompt_tokens + completion_tokens
    prompt_cost, completion_cost, total = token_costs(prompt_tokens, completion_tokens)
    return Answer(
        answer=text,
        backend=questions.backend,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        total_tokens=total_tokens,
        prompt_cost=prompt_cost,
        completion_cost=completion_cost,
        total_cost=total,
        retries=0,
        latency_ms=0,
        cost_used=total,
    )


async def stream_real_llm_answer(questions: AskQuestions):
    """Yield ``{"delta": text}`` chunks, then one ``{"usage": ...}`` event."""
    stream = await client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": questions.question},
        ],
        temperature=0.3,
        stream=True,
        stream_options={"include_usage": True},
        max_tokens=300,
    )
    async for chunk in stream:
        if chunk.usage is not None:
            yield {"usage": chunk.usage}
            continue
        text = chunk.choices[0].delta.content if chunk.choices else None
        if text:
            yield {"delta": text}


def token_costs(prompt_tokens: int, completion_tokens: int) -> tuple[float, float, float]:
    """Return prompt, completion, and total cost in USD."""
    input_rate, output_rate = COST_RATES["gpt-4o-mini"]
    prompt_cost = prompt_tokens * input_rate / 1_000_000
    completion_cost = completion_tokens * output_rate / 1_000_000
    return prompt_cost, completion_cost, prompt_cost + completion_cost