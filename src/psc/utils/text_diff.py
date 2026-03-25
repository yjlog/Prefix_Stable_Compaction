from __future__ import annotations

import re


STOPWORDS = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "before",
    "for",
    "in",
    "of",
    "the",
    "to",
    "with",
}


def normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip())


def tokenize(text: str) -> list[str]:
    return re.findall(r"\S+", normalize_text(text))


def longest_common_prefix_tokens(left: str, right: str) -> int:
    left_tokens = tokenize(left)
    right_tokens = tokenize(right)
    count = 0
    for left_token, right_token in zip(left_tokens, right_tokens):
        if left_token != right_token:
            break
        count += 1
    return count


def longest_common_prefix_ratio(previous: str, current: str) -> float:
    previous_tokens = tokenize(previous)
    if not previous_tokens:
        return 0.0
    return longest_common_prefix_tokens(previous, current) / len(previous_tokens)


def keyword_overlap(reference: str, candidate: str) -> float:
    reference_tokens = {
        token.lower()
        for token in re.findall(r"[A-Za-z0-9_./:-]+", reference)
        if token.lower() not in STOPWORDS
    }
    candidate_tokens = {
        token.lower()
        for token in re.findall(r"[A-Za-z0-9_./:-]+", candidate)
        if token.lower() not in STOPWORDS
    }
    if not reference_tokens:
        return 0.0
    return len(reference_tokens & candidate_tokens) / len(reference_tokens)

