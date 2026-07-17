"""Tests for the report's dependency-free LaTex renderer."""

from __future__ import annotations

from classlens.report import latex_to_html


def test_latex_to_html_renders_algebraic_fraction_and_operators() -> None:
    rendered = latex_to_html(r"\(\frac{3}{2x} + u_{n}^{2} \leq -4 * 5 / 2 \geq -9\)")

    assert '<span class="frac">' in rendered
    assert '<span class="num">3</span>' in rendered
    assert '<span class="den">2<span class="mvar">x</span></span>' in rendered
    assert '<sub><span class="mvar">n</span></sub>' in rendered
    assert '<sup>2</sup>' in rendered
    assert '&le;' in rendered
    assert '&ge;' in rendered
    assert '&minus;' in rendered
    assert '&times;' in rendered
    assert '&divide;' in rendered
    assert r"\(" not in rendered
    assert r"\frac" not in rendered
