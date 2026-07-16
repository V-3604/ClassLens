# ClassLens class report

Illustrative composition of real Eedi answers for 30 learners. This illustrative artifact was rendered in local-only mode; measured GPT-5.6 evidence is shown above.

## Measured diagnosis quality

Best three-hypothesis + GPT-5.6 arm (n=716): 41.1% @1 (95% CI 37.5%–44.7%) and 55.4% @3 (95% CI 51.8%–59.0%). Against local retrieval (7.5% @1; 95% CI 5.8%–9.7%), the measured lift is +33.5% (conservative 95% CI +27.8%–+38.9%).

Supplementary rerank-only decomposition: 30.7% @1 / 41.3% @3 on n=75; it is not the headline comparison.

## Class misconception profile

- **Thinks a divide and a negative sign next to each other makes a minus** — 14 students (47%): Amina C., Brandon L., Carmen R., DeShawn P., Elena M., Farah K., Gavin T., Hana S., Isaac W., Jules N., Kai B., Lena G., Mateo D., Nora H.
- **Does not know how to find the next term in a sequence** — 10 students (33%): Amina C., Brandon L., Carmen R., DeShawn P., Elena M., Farah K., Gavin T., Hana S., Isaac W., Jules N.
- **Does not know how to write a fraction - just given an integer answer** — 10 students (33%): Amina C., Brandon L., Carmen R., DeShawn P., Elena M., Farah K., Gavin T., Hana S., Isaac W., Jules N.
- **Thinks the nth term is when the value of the term is n** — 10 students (33%): Amina C., Brandon L., Carmen R., DeShawn P., Elena M., Farah K., Gavin T., Hana S., Isaac W., Jules N.
- **Simplifies a fraction by adding or subtracting the same amount from the numerator  and denominator** — 8 students (27%): Amina C., Brandon L., Carmen R., DeShawn P., Elena M., Farah K., Gavin T., Hana S.

## Symbolic grounding

- Named misconception diagnoses: 52
- Symbolically identified slips / non-misconception responses: 0

## Per-question breakdown

### Question 27: If \( d=-2 \) what is the value of \( 10-2 d \) ?
- Answer `B`: **Thinks a divide and a negative sign next to each other makes a minus** (GPT-5.6 confidence 70%; 14 learner(s)). Alternates: Assumes a negative number is not rational, Thinks a divide and a negative sign next to each other makes a plus.

### Question 29: Solve
\[
2 n+3 \leq 3 n-7
\]
- Answer `A`: **Thinks the nth term is when the value of the term is n** (GPT-5.6 confidence 68%; 6 learner(s)). Alternates: Assumes there are only 2 terms in the nth term formula for a quadratic sequence, Does not know how to solve linear equations involving fractions.
- Answer `D`: **Thinks the nth term is when the value of the term is n** (GPT-5.6 confidence 67%; 4 learner(s)). Alternates: Does not think that -n + n = 0, Assumes a negative number is not rational.

### Question 38: Write this as a single fraction as simply as possible:
\(
\frac{3}{2 x}+\frac{4}{x}
\)
- Answer `B`: **Does not know how to write a fraction - just given an integer answer** (GPT-5.6 confidence 77%; 10 learner(s)). Alternates: Simplifies a fraction by adding or subtracting the same amount from the numerator  and denominator, Converts a fraction to a percentage by writing the numerator followed by the denominator.

### Question 86: Work out:
\(
\frac{4}{11}+\frac{7}{11}
\)
Write your answer in its simplest form.
- Answer `A`: **Simplifies a fraction by adding or subtracting the same amount from the numerator  and denominator** (GPT-5.6 confidence 72%; 4 learner(s)). Alternates: Does not know how to write a fraction - just given an integer answer, Mixes up the terms for the parts of a fraction.
- Answer `B`: **Simplifies a fraction by adding or subtracting the same amount from the numerator  and denominator** (GPT-5.6 confidence 73%; 4 learner(s)). Alternates: When adding fractions, uses addition of the denominators as a common denominator, When asked to multiply fractions, uses the method for adding instead.

### Question 189: What is the \( 15 \) th term of this sequence? \( u_{n}=1-3 n \)
- Answer `D`: **Does not know how to find the next term in a sequence** (GPT-5.6 confidence 75%; 10 learner(s)). Alternates: Thinks n=0 for the first term in a sequence, Thinks the nth term is when the value of the term is n.

## Teacher review flags

- Question 29: Local fallback review: this item had the least certain wrong-answer diagnoses; check wording, key, and distractors before acting on it.

## Reteach plan

## Thinks a divide and a negative sign next to each other makes a minus

### Worked example
Start with one teacher-selected example that makes the named misconception visible. Ask learners to annotate each operation before calculating.

### Counterexample
Contrast the tempting incorrect move with a value or representation that shows why it changes the result.

### Practice
- Name the operation or feature that matters before solving.
- Solve a parallel item and explain why the tempting shortcut fails.
- Create a check that would catch this misconception.

### Verified recheck
What is the value of the product of negative 6 and negative 4? Correct answer: 24. Diagnostic distractor: -24.

## Recheck quiz

- What is the value of the product of negative 6 and negative 4?
  Correct answer: 24
  Diagnostic distractor: -24

- What is the value of the product of -4 and -3?
  Correct answer: 12
  Diagnostic distractor: -12

- Simplify the sum of the two fractions.
  Correct answer: 5/6
  Diagnostic distractor: 2/5

- What is the value of the product (-4)(-3)?
  Correct answer: 12
  Diagnostic distractor: -12

- Evaluate the product of negative four and negative three.
  Correct answer: 12
  Diagnostic distractor: -12

- Evaluate the product of negative seven and negative three.
  Correct answer: 21
  Diagnostic distractor: -21

- What is the value of the product of -6 and -4?
  Correct answer: 24
  Diagnostic distractor: -24

- What is the value of the product of -6 and -4?
  Correct answer: 24
  Diagnostic distractor: -24

- What is the sum of the two fractions? Write your answer in simplest form.
  Correct answer: 7/12
  Diagnostic distractor: 2/7

- What is the sum of the fractions shown?
  Correct answer: 11/12
  Diagnostic distractor: 3/7
