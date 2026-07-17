# ClassLens class report

Illustrative composition of real Eedi answers for 30 learners. An illustrative composition of real Eedi answers, rendered in local-only mode. The measured GPT-5.6 hold-out evidence is shown below.

## Measured diagnosis quality

GPT-5.6 best arm: **41.1% @1** (95% CI 37.5%-44.7%) and **55.4% @3** on n=716; measured lift over local retrieval: **+33.5%**.

## Self-verification

Grammar coverage: **41.1%** (106/258); in-grammar fidelity: **67.0%** (71/106); strict reproduction: **27.5%** (71/258).

Blind factory round-trip acceptance: **30.3%** (10/33); **23** attempts were visibly rejected.

## Class misconception profile

- **Believes multiplying two negatives gives a negative answer** — 14 students (47%): Amina C., Carmen R., Elena M., Gavin T., Isaac W., Lena G., Nora H., Priya V., Riley F., Theo I., Victor Z., Xavier Q., Avery P., Casey R.
- **Does not know how to find the next term in a sequence** — 10 students (33%): Amina C., DeShawn P., Gavin T., Kai B., Omar J., Theo I., Xavier Q., Blake C., Casey R., Drew M.
- **Does not know how to write a fraction - just given an integer answer** — 10 students (33%): Carmen R., Farah K., Isaac W., Lena G., Omar J., Riley F., Willow Y., Zane U., Blake C., Drew M.
- **Simplifies a fraction by adding or subtracting the same amount from the numerator  and denominator** — 8 students (27%): Brandon L., DeShawn P., Gavin T., Jules N., Mateo D., Priya V., Sofia E., Yara X.

## Symbolic grounding

- Named misconception diagnoses: 52
- Symbolically identified slips / non-misconception responses: 1

## Per-question breakdown

### Question 27: A student thinks multiplying two negative numbers gives a negative answer. Evaluate (-6) * (-4).
- Answer `B`: **Believes multiplying two negatives gives a negative answer** (Retrieval match score 85%; 14 learner(s)). Alternates: Believes multiplying two positives gives a negative answer, Believes dividing a negative by a negative gives a negative answer.

### Question 29: Solve
\[
2 n+3 \leq 3 n-7
\]
- Answer `A`: **Thinks the nth term is when the value of the term is n** (Retrieval match score 68%; 6 learner(s)). Alternates: Assumes there are only 2 terms in the nth term formula for a quadratic sequence, Does not know how to solve linear equations involving fractions.
- Answer `D`: **Thinks the nth term is when the value of the term is n** (Retrieval match score 67%; 4 learner(s)). Alternates: Does not think that -n + n = 0, Assumes a negative number is not rational.

### Question 38: Write this as a single fraction as simply as possible:
\(
\frac{3}{2 x}+\frac{4}{x}
\)
- Answer `B`: **Does not know how to write a fraction - just given an integer answer** (Retrieval match score 77%; 10 learner(s)). Alternates: Simplifies a fraction by adding or subtracting the same amount from the numerator  and denominator, Converts a fraction to a percentage by writing the numerator followed by the denominator.

### Question 86: Work out:
\(
\frac{4}{11}+\frac{7}{11}
\)
Write your answer in its simplest form.
- Answer `A`: **Simplifies a fraction by adding or subtracting the same amount from the numerator  and denominator** (Retrieval match score 72%; 4 learner(s)). Alternates: Does not know how to write a fraction - just given an integer answer, Mixes up the terms for the parts of a fraction.
- Answer `B`: **Simplifies a fraction by adding or subtracting the same amount from the numerator  and denominator** (Retrieval match score 73%; 4 learner(s)). Alternates: When adding fractions, uses addition of the denominators as a common denominator, When asked to multiply fractions, uses the method for adding instead.

### Question 189: What is the \( 15 \) th term of this sequence? \( u_{n}=1-3 n \)
- Answer `D`: **Does not know how to find the next term in a sequence** (Retrieval match score 75%; 10 learner(s)). Alternates: Thinks n=0 for the first term in a sequence, Thinks the nth term is when the value of the term is n.

## Teacher review flags

- Question 29: Least-certain diagnoses in the class — review this item's wording, key, and distractors before reteaching.

## Reteach plan

## Believes multiplying two negatives gives a negative answer

### Worked example
Tempting wrong move: multiply the numbers 3 and 2, then keep a negative sign because both factors are negative. Correct the sign first: a negative times a negative is positive, so (-3)(-2)=+6. Check with the pattern (-3)(2)=-6, (-3)(1)=-3, (-3)(0)=0, (-3)(-1)=3, (-3)(-2)=6.

### Counterexample
(-1)(-1)=1, not -1. Using the distributive property, 0=(-1)(0)=(-1)[1+(-1)]=(-1)(1)+(-1)(-1)=-1+(-1)(-1), so (-1)(-1)=1.

### Practice
- (-4)(-3)
- (-7)(-2)
- (-5)(-6)

### Verified recheck
Evaluate (-6) * (-4). Correct answer: 24. Diagnostic distractor: -24.

## Recheck quiz

Only misconceptions with executable rules are eligible for a factory-generated recheck item. Duplicate rule targets are omitted.

- Evaluate (-6) * (-4).
  Canonical expression: (-6) * (-4)
  Correct answer: 24
  Diagnostic distractor: -24

- Evaluate 1/2 + 1/3.
  Canonical expression: 1/2 + 1/3
  Correct answer: 5/6
  Diagnostic distractor: 2/5
