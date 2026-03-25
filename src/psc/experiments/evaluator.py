from __future__ import annotations

from psc.validator import validate_turn


def evaluate_turn(trace, prompt: str, response: str, reference_response: str = ""):
    return validate_turn(trace, prompt, response, reference_response)

