"""Hosted inference for the synthetic demo via Vercel AI Gateway."""
import json
import logging
import os
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from .model import INSTRUCTIONS, parse_response

LOGGER = logging.getLogger(__name__)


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
    try:
        with urlopen(request, timeout=25) as response:
            output = json.loads(response.read(65537))
    except HTTPError as error:
        LOGGER.warning("AI Gateway request failed with HTTP %s", error.code)
        raise
    except (OSError, ValueError) as error:
        LOGGER.warning("AI Gateway request failed with %s", type(error).__name__)
        raise
    try:
        content = output["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError):
        return None
    return parse_response(content) if isinstance(content, str) else None
