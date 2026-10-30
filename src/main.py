"""Run a few fake LLM questions and print the answers."""

import asyncio

from pydantic import ValidationError

from demo.app.llm import fake_llm_call
from demo.app.main import AskQuestions

async def run_demo_pipeline():
    """Ask the fake LLM and print each answer."""
    questions = [AskQuestions(question = "what is rag?",backend="fake",fail_rate=0.1)]
    answers = await asyncio.gather(*[fake_llm_call(question) for question in questions])
    for answer in answers:
        print(answer.answer)
if __name__ == "__main__":
    asyncio.run(run_demo_pipeline())