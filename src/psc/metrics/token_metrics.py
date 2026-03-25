from __future__ import annotations

from psc.utils.text_diff import tokenize


def count_tokens(text: str) -> int:
    return len(tokenize(text))


def truncate_to_token_budget(text: str, token_budget: int) -> str:
    if token_budget <= 0:
        return ""
    tokens = tokenize(text)
    if len(tokens) <= token_budget:
        return text.strip()
    return " ".join(tokens[:token_budget]).strip()
