"""Small evidence-first Copilot provider boundary (standard library only)."""
from __future__ import annotations

from urllib.parse import urlsplit
import json
import os
import re
import urllib.request


def words(value: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]{3,}", value.lower()) if w not in {"the", "and", "for", "with", "what", "why", "show", "which", "from", "that", "this", "are"}}


def rank_evidence(question: str, evidence: list[dict], limit: int = 8) -> list[dict]:
    query = words(question)
    ranked = []
    for item in evidence:
        tokens = words(" ".join(str(v) for v in item.values()))
        score = len(query.intersection(tokens))
        if score:
            ranked.append((score, item))
    ranked.sort(key=lambda pair: pair[0], reverse=True)
    return [item for _, item in ranked[:limit]]


def generate(question: str, evidence: list[dict]) -> tuple[str, str]:
    """Return (answer, mode). Without explicit env config, use a cautious local summary."""
    base = os.environ.get("OPSFABRIC_LLM_BASE_URL", "").rstrip("/")
    key = os.environ.get("OPSFABRIC_LLM_API_KEY", "")
    model = os.environ.get("OPSFABRIC_LLM_MODEL", "")
    if base and key and model:
        parsed = urlsplit(base)
        if parsed.hostname and (parsed.scheme == "https" or (parsed.scheme == "http" and parsed.hostname in ("localhost", "127.0.0.1", "::1"))):
            payload = {
                "model": model,
                "temperature": 0.1,
                "messages": [
                    {"role": "system", "content": "You are an SRE investigation assistant. Use only the provided tenant-scoped evidence. Distinguish facts from hypotheses, cite evidence IDs, name data gaps, and never claim a root cause is confirmed without proof. Recommend read-only checks. Never execute or claim to execute actions."},
                    {"role": "user", "content": json.dumps({"question": question, "evidence": evidence}, ensure_ascii=False)},
                ],
            }
            try:
                req = urllib.request.Request(base + "/chat/completions", data=json.dumps(payload).encode(), headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"}, method="POST")
                with urllib.request.urlopen(req, timeout=25) as response:
                    result = json.loads(response.read())
                content = result["choices"][0]["message"]["content"]
                return str(content), "llm_grounded"
            except Exception:
                pass
    if not evidence:
        return "I found no matching tenant-scoped incident, alert, SLO, integration or topology records. Connect a source or broaden the question. No root-cause conclusion is available.", "no_matching_evidence"
    lines = [f"I found {len(evidence)} relevant tenant-scoped operational record(s). This local answer summarizes retrieved evidence; it does not establish a root cause."]
    lines.extend(f"[{item['id']}] {item['text']}" for item in evidence[:5])
    return "\n".join(lines), "grounded_summary"
