"""Hosted inference for the synthetic demo via Vercel AI Gateway."""
import json
import os
from urllib.request import Request, urlopen

from .model import INSTRUCTIONS, parse_response


def answer(question, evidence):
    key = os.environ.get("AI_GATEWAY_API_KEY")
    model = os.environ.get("HOON_AI_MODEL")
    if not key or not model:
        return None

    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": INSTRUCTIONS},
            {"role": "user", "content": json.dumps(
                {"question": question, "evidence": evidence}, ensure_ascii=False
            )},
        ],
        "max_tokens": 400,
    }
    request = Request(
        "https://ai-gateway.vercel.sh/v1/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"},
        method="POST",
    )
    with urlopen(request, timeout=25) as response:
        output = json.loads(response.read(65537))
    try:
        content = output["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError):
        return None
    return parse_response(content) if isinstance(content, str) else None
