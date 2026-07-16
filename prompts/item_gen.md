Generate one original, age-appropriate Algebra-1 multiple-choice item for the named misconception.

Return JSON only:
{
  "stem": "Student-facing question, including the task but not answer choices.",
  "expression": "A compact ASCII expression whose exact correct answer SymPy can compute."
}

The expression must be compatible with the supplied rule ID. Use only integer constants, x,
parentheses, +, -, *, /, **, and =. Do not provide an answer or distractor. Do not reuse Eedi
wording. Favor a clear single-step diagnostic over a word problem.
