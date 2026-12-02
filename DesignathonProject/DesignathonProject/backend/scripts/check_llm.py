"""Smoke test for the Gemini client: one text call and one structured JSON call.

Run from the backend folder: python -m scripts.check_llm
"""

import asyncio

from pydantic import BaseModel

from utils.llm import get_llm


class _Obligation(BaseModel):
    clause: str
    obligation: str
    deadline_hours: int | None


class _Obligations(BaseModel):
    obligations: list[_Obligation]


async def run() -> None:
    llm = get_llm()
    print(f"Model: {llm.model} | API key set: {llm.available}")
    try:
        print("Text:", (await llm.generate_text("Reply with exactly: OK")).strip())
        result = await llm.generate_json(
            "Extract the obligations from: 'Clause 4(ii): Service providers shall report cyber incidents to CERT-In "
            "within 6 hours of noticing them. Clause 4(iv): Logs shall be retained for a rolling period of 180 days.'",
            _Obligations,
        )
        print(f"JSON ({type(result).__name__}):")
        for item in result.obligations:
            print("  ", item.model_dump())
    finally:
        await llm.aclose()


if __name__ == "__main__":
    asyncio.run(run())
