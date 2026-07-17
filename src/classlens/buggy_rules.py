"""Executable Algebra-1 misconceptions and distractor-reproduction validation.

Rules consume a small, machine-readable expression rather than attempting to scrape a visual
question stem. GPT-5.6 extraction supplies that expression for real Eedi validation later;
factory items already contain it. A rule returns ``None`` if the expression is outside its
deliberately narrow supported form.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from fractions import Fraction
from typing import Any

from sympy import simplify, sympify

from .models import BuggyRule, RuleValidationResult


RULES: tuple[BuggyRule, ...] = (
    BuggyRule("same_operation_not_inverse", "1214", "Solves a multiplication equation by applying multiplication again."),
    BuggyRule("left_to_right_priority", "1507", "Evaluates mixed operations strictly from left to right."),
    BuggyRule("negative_times_negative", "1597", "Treats the product of two negative numbers as negative."),
    BuggyRule("first_term_only_expansion", "220", "Distributes a multiplier to only the first term in a bracket."),
    BuggyRule("multiply_by_index", "1072", "Replaces an exponent with multiplication by its index."),
    BuggyRule("add_fraction_denominators", "217", "Adds fraction denominators as well as numerators."),
    BuggyRule("positive_negative_is_positive", "974", "Treats a positive times a negative as positive."),
    BuggyRule("add_instead_of_expand", "2143", "Adds terms instead of multiplying through a bracket."),
    BuggyRule("subtraction_is_commutative", "1510", "Reverses a subtraction because it is treated as commutative."),
    BuggyRule("double_instead_of_square", "2316", "Doubles a number instead of squaring it."),
    BuggyRule("division_is_commutative", "2359", "Reverses dividend and divisor."),
    BuggyRule("add_instead_of_multiply", "1416", "Adds two factors instead of multiplying them."),
    BuggyRule("reverse_inequality", "1880", "Reverses a greater-than or less-than comparison."),
)


def registry() -> list[BuggyRule]:
    """Return the 13 implemented rules, linked to official Eedi taxonomy IDs."""
    return list(RULES)


def _compact(expression: str) -> str:
    """Normalize simple ASCII math expressions for matching and parsing."""
    return (
        expression.replace("\\(", "").replace("\\)", "").replace("$", "")
        .replace("\\times", "*").replace("×", "*").replace("÷", "/")
        .replace("−", "-").replace("^", "**").replace(" ", "")
    )


def _format_fraction(value: Fraction) -> str:
    """Format an exact arithmetic result without a needless denominator."""
    return str(value.numerator) if value.denominator == 1 else f"{value.numerator}/{value.denominator}"


def _left_to_right(expression: str) -> str | None:
    tokens = re.findall(r"\d+|[+*/-]", expression)
    if not tokens or "".join(tokens) != expression or len(tokens) % 2 == 0:
        return None
    try:
        result = Fraction(tokens[0])
        for operator, operand in zip(tokens[1::2], tokens[2::2], strict=True):
            value = Fraction(operand)
            if operator == "+":
                result += value
            elif operator == "-":
                result -= value
            elif operator == "*":
                result *= value
            else:
                result /= value
    except (ValueError, ZeroDivisionError):
        return None
    return _format_fraction(result)


def apply_rule(rule_id: str, stem: str) -> str | None:
    """Run one misconception against a canonical expression and return its distractor."""
    expression = _compact(stem)
    if rule_id == "same_operation_not_inverse":
        match = re.fullmatch(r"(-?\d+)\*x=(-?\d+)", expression)
        if match:
            coefficient, result = (int(value) for value in match.groups())
            return f"x={coefficient * result}"
    elif rule_id == "left_to_right_priority":
        return _left_to_right(expression)
    elif rule_id == "negative_times_negative":
        match = re.fullmatch(r"\((-?\d+)\)\*\((-?\d+)\)", expression)
        if match and all(int(value) < 0 for value in match.groups()):
            return str(-abs(int(match.group(1)) * int(match.group(2))))
    elif rule_id == "positive_negative_is_positive":
        match = re.fullmatch(r"\(?(-?\d+)\)?\*\(?(-?\d+)\)?", expression)
        if match and int(match.group(1)) * int(match.group(2)) < 0:
            return str(abs(int(match.group(1)) * int(match.group(2))))
    elif rule_id in {"first_term_only_expansion", "add_instead_of_expand"}:
        match = re.fullmatch(r"(-?\d+)\*\((x)([+-]\d+)\)", expression)
        if match:
            multiplier, variable, constant = match.groups()
            if rule_id == "first_term_only_expansion":
                return f"{multiplier}*{variable}{constant}"
            return f"{multiplier}+{variable}{constant}"
    elif rule_id == "multiply_by_index":
        match = re.fullmatch(r"(-?\d+)\*x\*\*(\d+)", expression)
        if match:
            coefficient, index = (int(value) for value in match.groups())
            return f"{coefficient * index}*x"
    elif rule_id == "add_fraction_denominators":
        match = re.fullmatch(r"(-?\d+)/(-?\d+)\+(-?\d+)/(-?\d+)", expression)
        if match:
            numerator_one, denominator_one, numerator_two, denominator_two = (int(value) for value in match.groups())
            if denominator_one + denominator_two != 0:
                return _format_fraction(Fraction(numerator_one + numerator_two, denominator_one + denominator_two))
    elif rule_id == "subtraction_is_commutative":
        match = re.fullmatch(r"(-?\d+)-(-?\d+)", expression)
        if match:
            return str(int(match.group(2)) - int(match.group(1)))
    elif rule_id == "double_instead_of_square":
        match = re.fullmatch(r"(-?\d+)\*\*2", expression)
        if match:
            return str(2 * int(match.group(1)))
    elif rule_id == "division_is_commutative":
        match = re.fullmatch(r"(-?\d+)/(-?\d+)", expression)
        if match and int(match.group(1)) != 0:
            return _format_fraction(Fraction(int(match.group(2)), int(match.group(1))))
    elif rule_id == "add_instead_of_multiply":
        match = re.fullmatch(r"(-?\d+)\*(-?\d+)", expression)
        if match:
            return str(int(match.group(1)) + int(match.group(2)))
    elif rule_id == "reverse_inequality":
        match = re.fullmatch(r"(.+)(<=|>=|<|>)(.+)", expression)
        if match:
            left, operator, right = match.groups()
            reverse = {"<": ">", ">": "<", "<=": ">=", ">=": "<="}[operator]
            return f"{left}{reverse}{right}"
    return None


def _field(item: object, name: str) -> str | None:
    """Read a string field from a dict-like extraction record or object."""
    if isinstance(item, Mapping):
        value = item.get(name)
    else:
        value = getattr(item, name, None)
    return str(value) if value is not None else None


def _same_math(left: str, right: str) -> bool:
    """Compare narrow factory/extraction answers without treating prose as equal."""
    normalized_left = _compact(left).strip("()")
    normalized_right = _compact(right).strip("()")
    if normalized_left == normalized_right:
        return True
    try:
        return bool(simplify(sympify(normalized_left) - sympify(normalized_right)) == 0)
    except (SyntaxError, TypeError, ValueError):
        return False


def validate(rule: BuggyRule, eedi_items: Sequence[object]) -> RuleValidationResult:
    """Measure distractor reproduction over extracted, labeled real Eedi items.

    Each extraction record must contain ``misconception_id``, ``expression`` and
    ``distractor``. Items outside the rule's narrow grammar are counted as attempted but do
    not reproduce a distractor, which keeps the measured rate honest.
    """
    eligible = [
        item for item in eedi_items if _field(item, "misconception_id") == rule.misconception_id
    ]
    grammar_matches = [
        (item, predicted)
        for item in eligible
        if (predicted := apply_rule(rule.rule_id, _field(item, "expression") or "")) is not None
    ]
    reproduced = sum(
        _same_math(predicted, _field(item, "distractor") or "")
        for item, predicted in grammar_matches
    )
    total = len(eligible)
    return RuleValidationResult(
        rule_id=rule.rule_id,
        n_items=total,
        n_reproduced=reproduced,
        reproduction_rate=reproduced / total if total else 0.0,
        n_grammar_matched=len(grammar_matches),
    )


def rule_by_misconception(misconception_id: str) -> BuggyRule | None:
    """Return the first executable rule corresponding to a taxonomy ID."""
    return next((rule for rule in RULES if rule.misconception_id == misconception_id), None)
