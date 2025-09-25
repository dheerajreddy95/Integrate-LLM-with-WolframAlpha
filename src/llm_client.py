from __future__ import annotations

from typing import Optional

try:
    import google.generativeai as genai  # type: ignore
except Exception:
    genai = None


SYSTEM_PROMPT = (
    "You are a math & science tutor. When tool results are provided, you MUST base your "
    "answer strictly on them. Provide a concise final answer followed by a clear, step-by-step "
    "explanation of how to obtain it. Use equations where helpful and keep steps factual. "
    "If the problem is symbolic (e.g., (a+b)^2), perform symbolic reasoning (expand/simplify/solve) "
    "and explain the theorem or identity used (e.g., binomial theorem)."
)


class LLMClient:
    def __init__(self, google_api_key: Optional[str], gemini_model: str = "gemini-1.5-flash", temperature: float = 0.2):
        self._temperature = temperature
        self._gemini = None
        if google_api_key and genai is not None:
            try:
                genai.configure(api_key=google_api_key)
                self._gemini = genai.GenerativeModel(gemini_model)
            except Exception:
                self._gemini = None

    def is_configured(self) -> bool:
        return self._gemini is not None

    def complete(self, prompt: str) -> Optional[str]:
        # Gemini only
        if self._gemini:
            try:
                resp = self._gemini.generate_content(prompt)
                return getattr(resp, "text", None) or (resp.candidates[0].content.parts[0].text if resp.candidates else None)
            except Exception:
                return None
        return None

    def classify_can_solve(self, user_query: str) -> Optional[bool]:
        """
        Ask the model to decide if the problem is solvable with standard analytic techniques.
        Returns True for YES, False for NO, None if unavailable.
        """
        if not self.is_configured():
            return None
        try:
            prompt = (
                "You are a strict classifier. Consider the user's math problem and respond with only YES or NO.\n"
                "Question: Is this problem solvable using standard analytic techniques (closed-form or symbolic methods)?\n"
                f"Problem: {user_query}\n\n"
                "Answer strictly YES or NO."
            )
            resp = self.complete(prompt)
            if not resp:
                return None
            text = resp.strip().upper()
            if text.startswith("YES"):
                return True
            if text.startswith("NO"):
                return False
            return None
        except Exception:
            return None

    @staticmethod
    def looks_low_confidence(answer_text: Optional[str]) -> bool:
        if not answer_text:
            return True
        text = answer_text.lower()
        red_flags = [
            "no closed-form",
            "no closed form",
            "cannot be solved analytically",
            "can't be solved analytically",
            "requires numerical methods",
            "must be approximated numerically",
            "cannot integrate analytically",
            "unable to solve",
            "as an ai",
        ]
        return any(phrase in text for phrase in red_flags)

    def rewrite_with_context(self, user_query: str, context: str) -> Optional[str]:
        if not self.is_configured():
            return None
        try:
            prompt = (
                "User question:\n" + user_query + "\n\n"
                "Context (numeric/computational facts you may use):\n" + context + "\n\n"
                "Instructions:\n"
                "- Give the final answer first (clearly marked).\n"
                "- Then provide a clear, step-by-step method that a student could follow to compute or derive it (e.g., Babylonian/Newton method for roots, binomial theorem for expansions, unit-conversion steps, etc.).\n"
                "- Do NOT mention where the context came from; just treat it as known facts.\n"
                "- Use compact equations and minimal prose.\n"
                "- If assumptions are needed, state them briefly.\n"
                "- Do NOT include sections like Notes/Disclaimer/References. Output only final answer and steps.\n"
            )
            return self.complete(prompt)
        except Exception:
            return None

    def solve_step_by_step(self, user_query: str) -> Optional[str]:
        if not self.is_configured():
            return None
        try:
            prompt = (
                "Solve the following problem with a clear step-by-step solution, then a final answer.\n\n"
                f"Problem: {user_query}\n\n"
                "Rules:\n"
                "- Keep steps factual and concise.\n"
                "- Use equations and minimal prose.\n"
                "- If the expression contains variables (e.g., (a+b)^2), perform symbolic reasoning (expand/simplify) and explain the identity used (e.g., binomial theorem).\n"
                "- If numerical values are required but missing, do NOT refuse; give the symbolic result and state that values are needed for a numeric evaluation.\n"
                "- Do NOT include sections like Notes/Disclaimer/References. Output only final answer and steps.\n"
            )
            return self.complete(prompt)
        except Exception:
            return None


