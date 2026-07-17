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
from tokenize import TokenError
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


def _widened_compact(expression: str) -> str:
    """Normalize Unicode, mixed-number, and spacing variants before grammar recognition."""
    mixed_numbers = re.sub(
        r"(?<![\w.])(-?\d+)\s+(\d+)\s*/\s*(\d+)", r"(\1+\2/\3)", expression
    )
    return (
        _compact(mixed_numbers)
        .replace(chr(0x00D7), "*")
        .replace(chr(0x00F7), "/")
        .replace(chr(0x2212), "-")
        .replace("\\cdot", "*")
        .replace("\u00a0", "")
    )


def _strip_outer_parentheses(expression: str) -> str:
    """Remove one balanced outer parenthesis pair without altering grouped math."""
    if not (expression.startswith("(") and expression.endswith(")")):
        return expression
    depth = 0
    for index, character in enumerate(expression):
        depth += character == "("
        depth -= character == ")"
        if depth == 0 and index != len(expression) - 1:
            return expression
    return expression[1:-1]


def _split_top_level(expression: str, operator: str) -> list[str]:
    """Split on a binary operator while preserving parentheses and exponent markers."""
    parts: list[str] = []
    depth = 0
    start = 0
    for index, character in enumerate(expression):
        if character == "(":
            depth += 1
        elif character == ")":
            depth -= 1
        elif character == operator and depth == 0:
            if operator == "*" and (
                (index and expression[index - 1] == "*")
                or (index + 1 < len(expression) and expression[index + 1] == "*")
            ):
                continue
            if operator in {"+", "-"} and (index == 0 or expression[index - 1] in "+-*/("):
                continue
            parts.append(expression[start:index])
            start = index + 1
    parts.append(expression[start:])
    return parts


def _fraction(value: str) -> Fraction | None:
    """Parse integer, decimal, and ordinary fraction literals exactly."""
    try:
        return Fraction(_strip_outer_parentheses(value))
    except (ValueError, ZeroDivisionError):
        return None


def _math_text(expression: str) -> str | None:
    """Return a SymPy-normalized arithmetic expression when it is safe to evaluate."""
    try:
        return str(simplify(sympify(expression)))
    except (SyntaxError, TypeError, ValueError):
        return None


def _equation_parts(expression: str) -> tuple[str, str] | None:
    """Split one simple equality without accepting equation chains."""
    if expression.count("=") != 1:
        return None
    left, right = expression.split("=", maxsplit=1)
    return (left, right) if left and right else None


def _simple_coefficient_product(expression: str) -> tuple[str, Fraction] | None:
    """Read coefficient-times-variable in either order for inverse-operation mistakes."""
    factors = _split_top_level(expression, "*")
    if len(factors) != 2:
        return None
    first_number, second_number = _fraction(factors[0]), _fraction(factors[1])
    if first_number is not None and re.fullmatch(r"[A-Za-z]\w*", factors[1]):
        return factors[1], first_number
    if second_number is not None and re.fullmatch(r"[A-Za-z]\w*", factors[0]):
        return factors[0], second_number
    return None


def _expanded_parts(expression: str) -> tuple[str, str, str, str] | None:
    """Read a scalar times one binomial, allowing either factor order and variable names."""
    normalized = "-1*" + expression[1:] if expression.startswith("-(") else expression
    match = re.fullmatch(r"(.+)\*\((.+)\)", normalized)
    if match is None:
        match = re.fullmatch(r"\((.+)\)\*(.+)", normalized)
        if match is None:
            return None
        inside, multiplier = match.groups()
    else:
        multiplier, inside = match.groups()
    if not re.fullmatch(r"-?(?:\d+(?:\.\d+)?|[A-Za-z]\w*)", multiplier):
        return None
    terms = _split_top_level(inside, "+")
    if len(terms) == 2:
        return multiplier, terms[0], "+", terms[1]
    terms = _split_top_level(inside, "-")
    if len(terms) == 2:
        return multiplier, terms[0], "-", terms[1]
    return None


def _two_fraction_terms(expression: str) -> tuple[str, str, str, str] | None:
    """Read two additive fraction terms, retaining algebraic numerators and denominators."""
    terms = _split_top_level(expression, "+")
    if len(terms) != 2:
        return None
    fractions: list[tuple[str, str]] = []
    for term in terms:
        pieces = _split_top_level(term, "/")
        if len(pieces) != 2 or not all(pieces):
            return None
        fractions.append((pieces[0], pieces[1]))
    return fractions[0][0], fractions[0][1], fractions[1][0], fractions[1][1]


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
    expression = _widened_compact(stem)
    if rule_id == "same_operation_not_inverse":
        equation = _equation_parts(expression)
        if equation:
            for product, result in (equation, equation[::-1]):
                parsed = _simple_coefficient_product(product)
                target = _fraction(result)
                if parsed is not None and target is not None:
                    variable, coefficient = parsed
                    return f"{variable}={_format_fraction(coefficient * target)}"
    elif rule_id == "left_to_right_priority":
        return _left_to_right(expression)
    elif rule_id == "negative_times_negative":
        factors = _split_top_level(expression, "*")
        values = [_fraction(factor) for factor in factors]
        if len(values) == 2 and all(value is not None and value < 0 for value in values):
            return _format_fraction(-abs(values[0] * values[1]))
        match = re.fullmatch(r"\((-?(?:\d+(?:\.\d+)?|\d+/\d+))\)\*\*2", expression)
        if match and (value := _fraction(match.group(1))) is not None and value < 0:
            return _format_fraction(-value * value)
    elif rule_id == "positive_negative_is_positive":
        factors = _split_top_level(expression, "*")
        normalized_factors = [_strip_outer_parentheses(factor) for factor in factors]
        numeric_factors = [_fraction(factor) for factor in normalized_factors]
        negative_indexes = [
            index for index, value in enumerate(numeric_factors) if value is not None and value < 0
        ]
        if len(factors) >= 2 and len(negative_indexes) == 1 and all(
            value is None or value > 0 or index in negative_indexes
            for index, value in enumerate(numeric_factors)
        ):
            negative_index = negative_indexes[0]
            normalized_factors[negative_index] = _format_fraction(abs(numeric_factors[negative_index]))
            predicted = "*".join(normalized_factors)
            return _math_text(predicted) or predicted
    elif rule_id in {"first_term_only_expansion", "add_instead_of_expand"}:
        parsed = _expanded_parts(expression)
        if parsed:
            multiplier, first_term, operator, second_term = parsed
            if rule_id == "first_term_only_expansion":
                return f"{multiplier}*{first_term}{operator}{second_term}"
            return f"{multiplier}+{first_term}{operator}{second_term}"
    elif rule_id == "multiply_by_index":
        match = re.fullmatch(r"(.+)\*\*\(?(-?(?:\d+(?:\.\d+)?|\d+/\d+))\)?", expression)
        if match:
            base, index_text = match.groups()
            index = _fraction(index_text)
            if index is not None and re.fullmatch(r"(?:-?\d+(?:\.\d+)?|[A-Za-z]\w*)", _strip_outer_parentheses(base)):
                return f"{_strip_outer_parentheses(base)}*{_format_fraction(index)}"
    elif rule_id == "add_fraction_denominators":
        parsed = _two_fraction_terms(expression)
        if parsed:
            numerator_one, denominator_one, numerator_two, denominator_two = parsed
            predicted = f"({numerator_one}+{numerator_two})/(({denominator_one})+({denominator_two}))"
            return _math_text(predicted) or predicted
    elif rule_id == "subtraction_is_commutative":
        parts = _split_top_level(expression, "-")
        if len(parts) == 2 and all((value := _fraction(part)) is not None for part in parts):
            left, right = (_fraction(part) for part in parts)
            return _format_fraction(right - left)
        equation = _equation_parts(expression)
        if equation:
            left, right = equation
            for variable_side, result_side, reverse_order in ((left, right, False), (right, left, True)):
                pieces = _split_top_level(variable_side, "-")
                if len(pieces) == 2 and (result := _fraction(result_side)) is not None:
                    first, second = pieces
                    if re.fullmatch(r"[A-Za-z]\w*", first) and (constant := _fraction(second)) is not None:
                        return _format_fraction(constant - result)
                    if (constant := _fraction(first)) is not None and re.fullmatch(r"[A-Za-z]\w*", second):
                        return _format_fraction(constant + result)
    elif rule_id == "double_instead_of_square":
        transformed = re.sub(r"(\([^()]+\)|-?\d+(?:\.\d+)?|[A-Za-z]\w*)\*\*2", r"2*\1", expression)
        if transformed != expression:
            equation = _equation_parts(transformed)
            if equation:
                left, right = equation
                if re.fullmatch(r"[A-Za-z]\w*", left):
                    return _math_text(right)
                if re.fullmatch(r"[A-Za-z]\w*", right):
                    return _math_text(left)
                return _math_text(left)
            return _math_text(transformed)
    elif rule_id == "division_is_commutative":
        equation = _equation_parts(expression)
        dividend = equation[0] if equation else expression
        parts = _split_top_level(dividend, "/")
        if len(parts) == 2 and all(parts):
            left, right = parts
            if _math_text(left) is not None and _math_text(right) is not None:
                return _math_text(f"({right})/({left})")
    elif rule_id == "add_instead_of_multiply":
        factors = _split_top_level(expression, "*")
        if len(factors) == 2 and all(factors):
            summed = f"({factors[0]})+({factors[1]})"
            return _math_text(summed) or summed
    elif rule_id == "reverse_inequality":
        if re.search(r"<=|>=|<|>", expression):
            reverse = {"<": ">", ">": "<", "<=": ">=", ">=": "<="}
            return re.sub(r"<=|>=|<|>", lambda match: reverse[match.group(0)], expression)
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
    normalized_left = _strip_outer_parentheses(_widened_compact(left))
    normalized_right = _strip_outer_parentheses(_widened_compact(right))
    if normalized_left == normalized_right:
        return True
    try:
        left_equation = _equation_parts(normalized_left)
        right_equation = _equation_parts(normalized_right)
        if left_equation is not None and right_equation is not None:
            left_value = sympify(left_equation[0]) - sympify(left_equation[1])
            right_value = sympify(right_equation[0]) - sympify(right_equation[1])
            return bool(simplify(left_value - right_value) == 0 or simplify(left_value + right_value) == 0)
        return bool(simplify(sympify(normalized_left) - sympify(normalized_right)) == 0)
    except (SyntaxError, TypeError, ValueError, TokenError):
        return False


def validate(rule: BuggyRule, eedi_items: Sequence[object]) -> RuleValidationResult:
    """Measure distractor reproduction over extracted, labeled real Eedi items.

    Each extraction record must contain ``misconception_id``, ``expression`` and
    ``distractor``. Items outside the rule's narrow grammar are counted as attempted but do
    not reproduce a distractor, which keeps the measured rate honest.
    """
    eligible, out_of_grammar, mismatched, reproduced = validation_buckets(rule, eedi_items)
    total = len(eligible)
    return RuleValidationResult(
        rule_id=rule.rule_id,
        n_items=total,
        n_reproduced=len(reproduced),
        reproduction_rate=len(reproduced) / total if total else 0.0,
        n_grammar_matched=len(mismatched) + len(reproduced),
        n_out_of_grammar=len(out_of_grammar),
        n_in_grammar_mismatched=len(mismatched),
    )


def validation_buckets(
    rule: BuggyRule, eedi_items: Sequence[object]
) -> tuple[list[object], list[object], list[object], list[object]]:
    """Classify cached validation items into parse misses, mismatches, and reproductions."""
    eligible = [
        item for item in eedi_items if _field(item, "misconception_id") == rule.misconception_id
    ]
    out_of_grammar: list[object] = []
    mismatched: list[object] = []
    reproduced: list[object] = []
    for item in eligible:
        predicted = apply_rule(rule.rule_id, _field(item, "expression") or "")
        if predicted is None:
            out_of_grammar.append(item)
        elif _same_math(predicted, _field(item, "distractor") or ""):
            reproduced.append(item)
        else:
            mismatched.append(item)
    return eligible, out_of_grammar, mismatched, reproduced


def rule_by_misconception(misconception_id: str) -> BuggyRule | None:
    """Return the first executable rule corresponding to a taxonomy ID."""
    return next((rule for rule in RULES if rule.misconception_id == misconception_id), None)
