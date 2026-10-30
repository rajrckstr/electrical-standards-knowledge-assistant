"""Question-and-answer HTTP API.

``POST /ask`` uses the fake LLM. ``POST /ask/real_llm`` calls the real model.
Both routes retry transient failures and can stream the answer as plain text.
"""

import logging
import time
from typing import Annotated, Literal

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field, StringConstraints
from fastapi.responses import StreamingResponse

from .retry import call_with_retry, stream_with_retry

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("qa.api")

app = FastAPI(title="Demo Question and Answer Assistant")

class AskQuestions(BaseModel):
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
    backend: Literal['real','fake'] = 'fake'
    stream: bool = False
    fail_rate: float = Field(default=0.0,ge=0.0,le=1.0),
    max_tries:int = Field(default=2,ge=0,le=5)
class Answer(BaseModel):
    answer: str
    backend: str
    retries:int
    latency_ms: int
    cost_used:float
    prompt_tokens:int
    completion_tokens:int
    total_tokens:int
    prompt_cost:float
    completion_cost:float
    total_cost:float

from . import llm

@app.get("/health")
async def get_health_check():
    """Report that the API process is running."""
    return{"status":"ok"}

@app.post("/ask")
async def ask_questions(request: AskQuestions) -> Answer:
    """Answer with the fake LLM, as JSON or a plain-text stream."""
    t0 = time.perf_counter()
    try:
        if not request.stream:
            attempts = 0

            async def attempt() -> Answer:
                """Call the fake LLM once and count the attempt."""
                nonlocal attempts
                attempts += 1
                return await llm.fake_llm_call(request)

            result = await call_with_retry(
                attempt,
                retry_exceptions=(llm.TransientLLMError,),
                max_retries=request.max_tries,
            )
            return result.model_copy(update={
                "backend": request.backend,
                "retries": attempts - 1,
                "latency_ms": int((time.perf_counter() - t0) * 1000),
            })
        words, retries = await stream_with_retry(
            lambda: llm.stream_llm(request),
            retry_exceptions=(llm.TransientLLMError,),
            max_retries=request.max_tries,
        )
    except llm.TransientLLMError as e:
        raise HTTPException(status_code=503, detail=f"LLM failed after retries: {e}")

    async def body():
        """Yield each fake-answer word, then a trailing newline."""
        async for word in words:
            yield word
        yield "\n"

    return StreamingResponse(
        body(),
        media_type="text/plain",
        headers={
            "X-Retries": str(retries),
            "X-Backend": request.backend,
        },
    )
@app.post("/ask/real_llm")
async def ask_real_llm(request: AskQuestions):
    """Answer with the real LLM, as JSON or a text stream plus a final JSON line."""
    t0 = time.perf_counter()
    try:
        if not request.stream:
            attempts = 0

            async def attempt() -> Answer:
                """Call the real LLM once and count the attempt."""
                nonlocal attempts
                attempts += 1
                return await llm.real_llm_call(request)

            result = await call_with_retry(
                attempt,
                retry_exceptions=(llm.TransientLLMError,),
                max_retries=request.max_tries,
            )
            return result
        words, retries = await stream_with_retry(
            lambda: llm.stream_real_llm_answer(request),
            retry_exceptions=(llm.TransientLLMError,),
            max_retries=request.max_tries,
        )
    except llm.TransientLLMError as e:
        raise HTTPException(status_code=503, detail=f"LLM failed after retries: {e}")

    async def body():
        """Yield answer text, then one JSON line with tokens, cost, and latency."""
        parts: list[str] = []
        usage = None
        async for event in words:
            if "delta" in event:
                parts.append(event["delta"])
                yield event["delta"]
                continue
            usage = event["usage"]
        text = "".join(parts)
        prompt_tokens = usage.prompt_tokens if usage else 0
        completion_tokens = usage.completion_tokens if usage else 0
        total_tokens = usage.total_tokens if usage else prompt_tokens + completion_tokens
        prompt_cost, completion_cost, total = llm.token_costs(prompt_tokens, completion_tokens)
        answer = Answer(
            answer=text,
            backend=request.backend,
            retries=retries,
            latency_ms=int((time.perf_counter() - t0) * 1000),
            cost_used=total,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total_tokens,
            prompt_cost=prompt_cost,
            completion_cost=completion_cost,
            total_cost=total,
        )
        yield "\n" + answer.model_dump_json()

    return StreamingResponse(
        body(),
        media_type="text/plain",
        headers={
            "X-Retries": str(retries),
            "X-Backend": request.backend,
        },
    )
