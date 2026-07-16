"""Smoke tests: the package imports and the CLI parser builds.

Real logic tests are added in Codex alongside each pipeline stage.
"""

from classlens.cli import build_parser


def test_parser_builds() -> None:
    parser = build_parser()
    args = parser.parse_args(
        ["diagnose", "--responses", "r.csv", "--questions", "q.csv"]
    )
    assert args.command == "diagnose"
    assert str(args.out) == "report.html"


def test_subcommands_build() -> None:
    parser = build_parser()
    for cmd in ("bench", "validate-rules"):
        assert parser.parse_args([cmd]).command == cmd
    factory_args = parser.parse_args(["factory", "--misconception", "m1"])
    assert factory_args.command == "factory"
    assert factory_args.n == 5
