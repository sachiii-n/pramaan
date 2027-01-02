"""Generate fictional Pramaan claims with the Gemini API.

Setup: pip install -U google-genai pydantic
Key:   export GEMINI_API_KEY="..."   (never write the key in this file)
Run:   python generate_dummy.py      -> writes dummy_claims.json
"""
import json
import sys
import time
from typing import Literal

from google import genai
from pydantic import BaseModel, Field, ValidationError

MODEL = "gemini-3.5-flash-lite"
PER_SCENARIO = 2
CONTROL_PRE, CONTROL_POST = 0.72, 0.73   # control[4], control[5] in index.html

# scenario -> (grade the app should give, instructions for Gemini)
SCENARIOS = {
        "complete": ("A", "Owner with records. overlap 85-98. ndvi rises from about 0.17 to 0.60-0.75 at "
                      "index 4, then falls to 0.15-0.25. flood 60-90. Two neighbours (n) and one official (o)."
                      " ndvi at index 4 must be at least 0.65 and at index 5 at most 0.20."),
    "sharecropper_gap": ("B", "Oral tenant, no land title. overlap 82-92. Same crop curve and heavy loss. "
                              "flood 55-80. Exactly one neighbour (n) and one official (o)."),
    "partial_flood": ("B", "Owner. overlap 85-95. Healthy crop, heavy loss. flood 25-45. "
                           "Two neighbours (n) and one official (o)."),
    "bare_land": ("C", "Doubtful claim. overlap 45-58. ndvi stays between 0.10 and 0.22 all season. "
                       "flood 30-55. One relative (r) only."),
}


class Witness(BaseModel):
    name: str
    type: Literal["n", "o", "r", "d"]


class Claim(BaseModel):
    tab: str = Field(description="Short button label, under 25 characters")
    name: str = Field(description="Fictional farmer name")
    tenure: str
    overlap: int = Field(ge=0, le=100)
    ndvi: list[float] = Field(min_length=7, max_length=7,
                              description="Apr, May, Jun, Jul, Aug 1, Aug 16, Sep")
    flood: int = Field(ge=0, le=100)
    w: list[Witness]


class Batch(BaseModel):
    claims: list[Claim]


def grade(c: Claim) -> str:
    """Same rules as evaluate() in index.html."""
    n = sum(x.type == "n" for x in c.w)
    o = sum(x.type == "o" for x in c.w)
    peak, pre, post = max(c.ndvi[:5]), c.ndvi[4], c.ndvi[5]
    loss = 0
    if pre > 0:
        diff = (pre - post) / pre - (CONTROL_PRE - CONTROL_POST) / CONTROL_PRE
        loss = max(0, int(diff * 100 + 0.5))
    q = [
        2 if c.overlap >= 80 else 1 if c.overlap >= 60 else 0,
        (2 if n >= 2 and o else 1) if peak >= 0.30 else 0,
        2 if c.flood >= 50 else 1 if c.flood >= 20 else 0,
        0 if pre <= 0 or peak < 0.45 else 2 if loss >= 50 else 1 if loss >= 33 else 0,
    ]
    return {2: "A", 1: "B", 0: "C"}[min(q)]


def problems(c: Claim, expected: str) -> str | None:
    if not all(0 <= v <= 1 for v in c.ndvi):
        return "ndvi outside 0-1"
    names = [x.name.strip().lower() for x in c.w]
    if len(names) != len(set(names)):
        return "duplicate witness"
    if grade(c) != expected:
        return f"grade {grade(c)}, wanted {expected}"
    return None


def ask(client, instructions: str) -> list[Claim]:
    prompt = (
        f"Create {PER_SCENARIO} fictional crop-flood claim records from rural Maharashtra, India, "
        "for software testing. Invent all names. Do not use real people.\n"
        "Witness types: n=neighbour, o=village official, r=relative, d=same device as claimant.\n"
        f"Scenario: {instructions}"
    )
    for attempt in range(4):
        try:
            reply = client.interactions.create(
                model=MODEL,
                input=prompt,
                response_format={"type": "text", "mime_type": "application/json",
                                 "schema": Batch.model_json_schema()},
            )
            return Batch.model_validate_json(reply.output_text).claims
        except ValidationError as e:
            print(f"  bad JSON shape, retrying ({e.error_count()} errors)")
        except Exception as e:  # rate limit, network, server errors
            print(f"  request failed: {e}")
            if attempt == 3:
                raise
        time.sleep(10 * (attempt + 1))
    return []


def main() -> None:
    client = genai.Client()   # reads GEMINI_API_KEY
    out = []
    for label, (expected, instructions) in SCENARIOS.items():
        print(label)
        for c in ask(client, instructions):
            reason = problems(c, expected)
            if reason:
                print(f"  rejected {c.name}: {reason}")
                continue
            out.append({**c.model_dump(), "scenario": label, "expected": expected})
        time.sleep(5)
    if not out:
        sys.exit("No valid claims; dummy_claims.json left unchanged.")
    with open("dummy_claims.json", "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)
    print(f"Wrote {len(out)} claims to dummy_claims.json")


if __name__ == "__main__":
    main()