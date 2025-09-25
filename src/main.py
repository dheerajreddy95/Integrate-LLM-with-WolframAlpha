from __future__ import annotations

import sys
from typing import Optional

from rich.console import Console
from rich.panel import Panel

from .config import load_settings
from .wolfram_client import WolframClient
from .llm_client import LLMClient
from .router import should_use_wolfram
import re
import os

console = Console()

def answer_query(user_query: str) -> str:
    settings = load_settings()
    wolfram = WolframClient(settings.wolfram_app_id)
    llm = LLMClient(
        google_api_key=settings.google_api_key,
        gemini_model=settings.gemini_model,
        temperature=settings.temperature,
    )
    verbose = os.getenv("APP_VERBOSE") in ("1", "true", "True")

    # New strategy: LLM-first with solvability classification and low-confidence detection
    if llm.is_configured():
        can_solve = llm.classify_can_solve(user_query)
        if verbose:
            console.print(f"[debug] llm_configured=True, can_solve={can_solve}")
        if can_solve is True:
            step_by_step = llm.solve_step_by_step(user_query)
            if step_by_step and not LLMClient.looks_low_confidence(step_by_step):
                # If the user asked for N decimals/digits, ensure we provided a long numeric string
                if _requests_precise_decimals(user_query):
                    if _contains_long_numeric(step_by_step):
                        return step_by_step
                    # Otherwise, fall through to Wolfram for precision
                else:
                    return step_by_step
        # If classifier says NO or unsure, fall through to Wolfram

    # Then Wolfram; if available, optionally rewrite via LLM
    if wolfram.is_configured():
        wf_text: Optional[str] = wolfram.query_plaintext(user_query, verbose=verbose)
        if verbose:
            console.print(f"[debug] wolfram_configured=True, got_result={bool(wf_text)}")
        if wf_text:
            rewritten = llm.rewrite_with_context(user_query, wf_text) if llm.is_configured() else None
            return rewritten or wf_text
    if verbose:
        console.print("[debug] Neither LLM nor Wolfram produced an answer.")
    return "No configured model or tool produced an answer. Check your .env."

_DECIMAL_REQUEST_RE = re.compile(r"(to|upto|up to)\s*\d+\s*(decimal|digits)", re.IGNORECASE)

def _requests_precise_decimals(query: str) -> bool:
    text = query.lower()
    return bool(_DECIMAL_REQUEST_RE.search(text) or ("decimal" in text and any(ch.isdigit() for ch in text)))

def _contains_long_numeric(answer_text: str, min_len: int = 30) -> bool:
    # Looks for a reasonably long contiguous run of digits (optionally with a single dot)
    runs = re.findall(r"\d(?:[\d\.]{0,})", answer_text)
    return any(len(run.replace(".", "")) >= min_len for run in runs)

def main() -> None:
    if len(sys.argv) < 2:
        console.print(Panel("Usage: python -m src.main "
                           "\"your question here\"\n\n"
                           "Set OPENAI_API_KEY and WOLFRAM_APP_ID in .env", title="LLM + Wolfram CLI"))
        sys.exit(1)
    query = sys.argv[1]
    answer = answer_query(query)
    console.print(Panel(answer, title="Answer"))

if __name__ == "__main__":
    main()