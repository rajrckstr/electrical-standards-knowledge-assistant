"""Streamlit chat for the question-and-answer API.

The sidebar switches between the fake ``/ask`` route and the real
``/ask/real_llm`` route. Answers are streamed, and usage is shown when the
API sends it.
"""

import json

import httpx
import streamlit as st

API_BASE = "http://127.0.0.1:8000"
HINTS = (
    "What is RAG?",
    "What is a vector database?",
    "Why do LLMs hallucinate?",
    "What is exponential backoff?",
)

st.set_page_config(page_title="Q&A Assistant", layout="centered")

if "messages" not in st.session_state:
    st.session_state.messages = []


def api_is_up() -> bool:
    """Return whether ``GET /health`` succeeds."""
    try:
        response = httpx.get(f"{API_BASE}/health", timeout=2)
    except httpx.HTTPError:
        return False
    return response.status_code == 200


def render_meta(meta: dict) -> None:
    """Show backend, retries, latency, tokens, and cost under an answer."""
    if not meta or meta.get("error"):
        return
    bits = []
    backend = meta.get("backend")
    if backend:
        bits.append(str(backend))
    retries = meta.get("retries")
    if retries is not None:
        bits.append(f"{retries} retries")
    latency_ms = meta.get("latency_ms")
    if latency_ms is not None:
        bits.append(f"{latency_ms} ms")
    if meta.get("total_tokens"):
        bits.append(f"{meta.get('prompt_tokens', 0)} in / {meta.get('completion_tokens', 0)} out")
    total_cost = meta.get("total_cost")
    if total_cost:
        bits.append(f"${float(total_cost):.6f}")
    if bits:
        st.caption(" · ".join(bits))


def stream_answer(question: str, backend: str, fail_rate: float, max_tries: int, meta: dict):
    """Yield answer text from the selected API and store usage on ``meta``."""
    path = "/ask" if backend == "fake" else "/ask/real_llm"
    payload = {
        "question": question,
        "backend": backend,
        "stream": True,
        "fail_rate": fail_rate,
        "max_tries": max_tries,
    }
    try:
        with httpx.Client(timeout=httpx.Timeout(60.0, connect=3.0)) as client:
            with client.stream("POST", f"{API_BASE}{path}", json=payload) as response:
                if response.status_code >= 400:
                    body = response.read().decode()
                    try:
                        detail = json.loads(body).get("detail", body)
                    except json.JSONDecodeError:
                        detail = body
                    meta["error"] = True
                    yield f"Request failed ({response.status_code}). {detail}"
                    return

                meta["retries"] = response.headers.get("x-retries", "0")
                meta["backend"] = response.headers.get("x-backend", backend)
                held = ""
                meta_buf = None
                for chunk in response.iter_text():
                    if meta_buf is not None:
                        meta_buf += chunk
                        continue
                    data = held + chunk
                    held = ""
                    if "\n{" in data:
                        answer, rest = data.split("\n{", 1)
                        if answer:
                            yield answer
                        meta_buf = "{" + rest
                        continue
                    if data.endswith("\n"):
                        if data[:-1]:
                            yield data[:-1]
                        held = "\n"
                    elif data:
                        yield data
                if meta_buf is not None:
                    try:
                        meta.update(json.loads(meta_buf))
                    except json.JSONDecodeError:
                        yield meta_buf
                elif held not in ("", "\n"):
                    yield held
    except httpx.ConnectError:
        meta["error"] = True
        yield "Cannot reach the API at http://127.0.0.1:8000. Start it from the demo folder."
    except httpx.HTTPError as exc:
        meta["error"] = True
        yield f"Request failed. {exc}"


with st.sidebar:
    st.header("Model")
    choice = st.radio("Backend", ["Fake", "Real"], horizontal=True, label_visibility="collapsed")
    backend = choice.lower()
    fail_rate = 0.0
    max_tries = 2
    if backend == "fake":
        fail_rate = st.slider("Fail rate", 0.0, 1.0, 0.0, 0.05)
        max_tries = st.slider("Max retries", 0, 5, 2)
    st.divider()
    if api_is_up():
        st.caption("API connected")
    else:
        st.caption("API not reachable")
    if st.button("Clear chat", use_container_width=True):
        st.session_state.messages = []
        st.rerun()

st.title("Q&A Assistant")
st.caption("Ask a question. Switch between Fake and Real in the sidebar.")

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])
        render_meta(message.get("meta") or {})

pending = st.session_state.pop("pending_prompt", None)
if not st.session_state.messages and pending is None:
    st.caption("Try a question")
    columns = st.columns(2)
    for index, hint in enumerate(HINTS):
        if columns[index % 2].button(hint, use_container_width=True):
            st.session_state.pending_prompt = hint
            st.rerun()

if prompt := pending or st.chat_input("Ask a question"):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)
    meta: dict = {}
    with st.chat_message("assistant"):
        answer = st.write_stream(stream_answer(prompt, backend, fail_rate, max_tries, meta))
        render_meta(meta)
    st.session_state.messages.append({"role": "assistant", "content": answer, "meta": meta})
