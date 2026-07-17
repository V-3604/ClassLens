"""Tests for executable misconception rules."""

from __future__ import annotations

from classlens.buggy_rules import _same_math, apply_rule, registry, validate


def test_registry_has_ten_or_more_rules() -> None:
    assert len(registry()) >= 10


def test_rules_create_expected_distractors() -> None:
    assert apply_rule("left_to_right_priority", "2 + 3 * 4") == "20"
    assert apply_rule("left_to_right_priority", "18 - 6 / 3") == "4"
    assert apply_rule("add_fraction_denominators", "1/2 + 1/3") == "2/5"
    assert apply_rule("first_term_only_expansion", "2*(x+3)") == "2*x+3"
    assert apply_rule("negative_times_negative", "(-2)*(-3)") == "-6"


def test_widened_grammars_preserve_the_existing_buggy_transforms() -> None:
    assert _same_math(
        apply_rule("first_term_only_expansion", "2*(5*x + 2)") or "", "10*x+2"
    )
    assert _same_math(apply_rule("multiply_by_index", "m^3") or "", "3*m")
    assert _same_math(
        apply_rule("positive_negative_is_positive", "5*x*(-3)") or "", "15*x"
    )
    assert _same_math(
        apply_rule("subtraction_is_commutative", "0.26 - 0.6") or "", "0.34"
    )


def test_validation_counts_real_extraction_records() -> None:
    rule = next(rule for rule in registry() if rule.rule_id == "left_to_right_priority")
    result = validate(
        rule,
        [
            {"misconception_id": "1507", "expression": "2+3*4", "distractor": "20"},
            {"misconception_id": "1507", "expression": "2+3*4", "distractor": "14"},
            {"misconception_id": "217", "expression": "1/2+1/3", "distractor": "2/5"},
        ],
    )
    assert result.n_items == 2
    assert result.n_reproduced == 1
    assert result.reproduction_rate == 0.5
    assert result.n_grammar_matched == 2
    assert result.conditional_reproduction_rate == 0.5


def test_validation_accepts_equivalent_fraction_notation() -> None:
    rule = next(rule for rule in registry() if rule.rule_id == "add_fraction_denominators")
    result = validate(
        rule,
        [{"misconception_id": "217", "expression": "2/9+1/3", "distractor": "3/12"}],
    )
    assert result.n_reproduced == 1
