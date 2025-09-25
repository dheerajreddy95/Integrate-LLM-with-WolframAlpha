from __future__ import annotations

from typing import Optional, List
import re

import requests


class WolframClient:
    def __init__(self, app_id: Optional[str]):
        self._app_id = app_id

    def is_configured(self) -> bool:
        return bool(self._app_id)

    def _build_url(self, query: str) -> str:
        # Use JSON output and plaintext format for easier parsing
        return (
            "https://api.wolframalpha.com/v2/query"
            f"?appid={self._app_id}&input={requests.utils.quote(query)}"
            "&output=json&format=plaintext&reinterpret=true"
            "&includepodid=Result&includepodid=DecimalApproximation&includepodid=DefiniteIntegral"
        )

    def query_plaintext(self, query: str, timeout: Optional[int] = 10, verbose: bool = False) -> Optional[str]:
        if not self.is_configured():
            return None
        try:
            # Normalize common math phrasing to WA-friendly form
            normalized_first = _normalize_math_query(query)
            url = self._build_url(normalized_first)
            if verbose:
                print(f"[wolfram] first query: {normalized_first}")
            resp = requests.get(url, timeout=timeout)
            if resp.status_code != 200:
                if verbose:
                    print(f"[wolfram] HTTP {resp.status_code} on first request")
                return None
            data = resp.json()
            queryresult = data.get("queryresult", {})
            if not queryresult.get("success", False):
                if verbose:
                    dids = queryresult.get("didyoumeans") or queryresult.get("didyoumeans", {})
                    tips = queryresult.get("tips")
                    print(f"[wolfram] success=False on first request; trying second-pass normalization; didyoumeans={bool(dids)} tips={bool(tips)}")
                # Try a second pass: wrap definite integrals/limits into canonical syntax
                alt = _second_pass_normalize(query)
                if alt != normalized_first:
                    url = self._build_url(alt)
                    if verbose:
                        print(f"[wolfram] second query: {alt}")
                    resp = requests.get(url, timeout=timeout)
                    if resp.status_code != 200:
                        if verbose:
                            print(f"[wolfram] HTTP {resp.status_code} on second request")
                        return None
                    data = resp.json()
                    queryresult = data.get("queryresult", {})
                    if not queryresult.get("success", False):
                        if verbose:
                            print(f"[wolfram] success=False on second request; trying third-pass normalization")
                        # Third pass: encourage numeric integration explicitly
                        third = _third_pass_normalize(query)
                        if third != alt and third != normalized_first:
                            url = self._build_url(third)
                            if verbose:
                                print(f"[wolfram] third query: {third}")
                            resp = requests.get(url, timeout=timeout)
                            if resp.status_code != 200:
                                if verbose:
                                    print(f"[wolfram] HTTP {resp.status_code} on third request")
                                return None
                            data = resp.json()
                            queryresult = data.get("queryresult", {})
                            if not queryresult.get("success", False):
                                if verbose:
                                    print(f"[wolfram] success=False on third request")
                                return None
            pods: List[dict] = queryresult.get("pods", [])
            # Prefer Result/Approximation pods, else pick the most numeric-looking text
            def extract_plain(pod: dict) -> List[str]:
                subs = pod.get("subpods", []) or []
                texts: List[str] = []
                for s in subs:
                    pt = s.get("plaintext")
                    if pt:
                        texts.append(pt)
                return texts

            result_text: Optional[str] = None
            # 1) Exact "result" pod
            for pod in pods:
                title = str(pod.get("title", "")).lower()
                if title == "result":
                    texts = extract_plain(pod)
                    if texts:
                        result_text = "\n".join(texts)
                        break
            # 2) Numeric/Decimal approximation pods
            if not result_text:
                for pod in pods:
                    title = str(pod.get("title", "")).lower()
                    if "approximation" in title or "decimal" in title or "numeric" in title:
                        texts = extract_plain(pod)
                        if texts:
                            result_text = "\n".join(texts)
                            break

            if not result_text:
                # 3) Fallback: choose the most numeric-looking plaintext among all pods
                best_text = None
                best_score = -1
                for pod in pods:
                    for text in extract_plain(pod):
                        # Score by longest contiguous digit/decimal sequence length
                        numeric_runs = re.findall(r"[0-9][0-9\.]\S*", text)
                        score = max((len(run) for run in numeric_runs), default=0)
                        if score > best_score:
                            best_score = score
                            best_text = text
                result_text = best_text
            if verbose:
                print(f"[wolfram] pods={len(pods)} result_found={bool(result_text)}")
            return result_text
        except Exception:
            return None


_SQRT_OF_PATTERN = re.compile(r"sqrt\s+of\s+(\d+(?:\.\d+)?)", re.IGNORECASE)
_UPTO_DECIMALS_PATTERN = re.compile(r"up\s*to\s*(\d+)\s*(decimal(?:\s+places|\s+points)?|digits)", re.IGNORECASE)
_DECIMALS_PATTERN = re.compile(r"(\d+)\s*(decimal(?:\s+places|\s+points)?|digits)", re.IGNORECASE)
_DEF_INT_PATTERN = re.compile(r"integral\s+of\s*(?P<expr>.+?)\s*dx\s*from\s*(?P<a>[^\s]+)\s*to\s*(?P<b>[^\s]+)", re.IGNORECASE)
_ALT_DEF_INT_PATTERN = re.compile(r"integrate\s+(?P<expr>.+?)\s*from\s*(?P<a>[^\s]+)\s*to\s*(?P<b>[^\s]+)", re.IGNORECASE)
_TRIG_POWER_PATTERN = re.compile(r"\b(sin|cos|tan|sec|csc|cot)\s*\^\s*(\d+)\s*\(([^)]+)\)", re.IGNORECASE)


def _normalize_math_query(query: str) -> str:
    text = query
    # sqrt of 2 -> sqrt(2)
    text = _SQRT_OF_PATTERN.sub(lambda m: f"sqrt({m.group(1)})", text)
    # sin^3(x) -> sin(x)^3, etc.
    def _trig_power_repl(m: re.Match) -> str:
        fn = m.group(1)
        power = m.group(2)
        arg = m.group(3)
        return f"{fn}({arg})^{power}"
    text = _TRIG_POWER_PATTERN.sub(_trig_power_repl, text)
    # upto -> to
    text = re.sub(r"\bupto\b", "to", text, flags=re.IGNORECASE)
    # decimal points -> decimal places
    text = re.sub(r"decimal\s+points", "decimal places", text, flags=re.IGNORECASE)
    # can you give / please give -> remove fluff
    text = re.sub(r"^(can you|please)\b[\w\W]*?\b(give|show|tell)\b\s+", "", text, flags=re.IGNORECASE)
    # Ensure pattern like "to N decimal places"
    if "to" not in text and _DECIMALS_PATTERN.search(text):
        n = _DECIMALS_PATTERN.search(text).group(1)
        text += f" to {n} decimal places"
    return text.strip()


def _second_pass_normalize(query: str) -> str:
    text = query.strip()
    # Convert natural language definite integrals to WA canonical form
    # e.g., "Integral of sin^3(x)/(x^2+1) dx from 0 to pi/2" -> "integrate sin^3(x)/(x^2+1) from 0 to pi/2"
    m = _DEF_INT_PATTERN.search(text)
    if m:
        expr = m.group("expr").strip()
        a = m.group("a").strip()
        b = m.group("b").strip()
        return f"integrate {expr} from {a} to {b}"
    m2 = _ALT_DEF_INT_PATTERN.search(text)
    if m2:
        expr = m2.group("expr").strip()
        a = m2.group("a").strip()
        b = m2.group("b").strip()
        return f"integrate {expr} from {a} to {b}"
    return _normalize_math_query(text)


def _third_pass_normalize(query: str) -> str:
    """Encourage numeric evaluation for definite integrals using plain WA phrasing."""
    text = query.strip()
    # Try to extract the same integral structure as in second pass and prepend 'numeric'
    m = _DEF_INT_PATTERN.search(text)
    if m:
        expr = m.group("expr").strip()
        a = m.group("a").strip()
        b = m.group("b").strip()
        return f"numeric integrate {expr} from {a} to {b}"
    m2 = _ALT_DEF_INT_PATTERN.search(text)
    if m2:
        expr = m2.group("expr").strip()
        a = m2.group("a").strip()
        b = m2.group("b").strip()
        return f"numeric integrate {expr} from {a} to {b}"
    # Fallback: add 'numeric' in front of any integrate phrase
    text = _normalize_math_query(text)
    if text.lower().startswith("integrate "):
        return "numeric " + text
    return text


