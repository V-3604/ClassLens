# ClassLens class report

30 learners. An illustrative composition of real Eedi answers, diagnosed with the benchmark-selected GPT-5.6 best arm: three cached misconception hypotheses, hybrid retrieval, then rerank and verification.

## Measured diagnosis quality

GPT-5.6 best arm: **41.1% @1** (95% CI 37.5%-44.7%) and **55.4% @3** on n=716; measured lift over local retrieval: **+33.5%**.

## Self-verification

Grammar coverage: **41.1%** (106/258); in-grammar fidelity: **67.0%** (71/106); strict reproduction: **27.5%** (71/258).

Blind factory round-trip acceptance: **30.3%** (10/33); **23** attempts were visibly rejected.

## Class misconception profile

- **Believes multiplying two negatives gives a negative answer** — 13 students (43%): Amina C., Brandon L., Carmen R., DeShawn P., Hana S., Kai B., Nora H., Priya V., Quinn A., Sofia E., Uma O., Willow Y., Avery P.
- **When adding fractions, adds the numerators and denominators** — 11 students (37%): Brandon L., DeShawn P., Farah K., Gavin T., Isaac W., Jules N., Omar J., Theo I., Xavier Q., Zane U., Drew M.
- **Mixes up squaring and multiplying by 2 or doubling** — 7 students (23%): Elena M., Jules N., Nora H., Riley F., Uma O., Yara X., Casey R.
- **Carries out operations from left to right regardless of priority order** — 6 students (20%): Amina C., DeShawn P., Gavin T., Lena G., Sofia E., Willow Y.
- **Only multiplies the first term in the expansion of a bracket** — 6 students (20%): Carmen R., Elena M., Kai B., Priya V., Victor Z., Avery P.
- **Confuses the order of operations, believes addition comes before division** — 3 students (10%): Brandon L., Isaac W., Blake C.
- **Does not consider the denominator when adding/ subtracting fractions. Adds/subtracts the numerator and makes the denominator the one with the highest value.** — 3 students (10%): Elena M., Riley F., Casey R.
- **When expanding brackets, multiplies out the first term correctly but adds together the number outside the bracket with the second term inside the bracket.** — 3 students (10%): Farah K., Mateo D., Yara X.

## Symbolic grounding

- Named misconception diagnoses: 60
- Symbolically identified slips / non-misconception responses: 1

## Per-question breakdown

### Question 695: \( 18 \div 2+2 \times 2= \)
- Answer `C`: **Carries out operations from left to right regardless of priority order** (GPT-5.6 confidence 98%; 6 learner(s)). Alternates: Carries out operations from left to right regardless of priority order, unless brackets are used, Confuses the order of operations, believes addition comes before multiplication .
- Answer `A`: **Confuses the order of operations, believes addition comes before division** (GPT-5.6 confidence 68%; 3 learner(s)). Alternates: Unable to equate a division and multiplication to a single division, Thinks the multiplication sign means to add.

### Question 960: Expand \( 4(3 c+2) \)
- Answer `D`: **Only multiplies the first term in the expansion of a bracket** (GPT-5.6 confidence 99%; 6 learner(s)). Alternates: Does not correctly apply the distributive property of multiplication, Does not know the distributive property.
- Answer `C`: **When expanding brackets, multiplies out the first term correctly but adds together the number outside the bracket with the second term inside the bracket.** (GPT-5.6 confidence 99%; 3 learner(s)). Alternates: Adds instead of multiplies when multiplying algebraic terms, Does not understand how to multiply algebraic terms.

### Question 136: The product of two numbers is \( -24 \).
What could the two numbers be?
- Answer `A`: **Believes multiplying two negatives gives a negative answer** (GPT-5.6 confidence 98%; 7 learner(s)). Alternates: Thinks multiplying two or more negative numbers together always gives a positive answer, regardless of how many negative numbers there are in the sum, When multiplying with negative numbers, assumes any negative sign can be ignored.

### Question 328: Calculate:
\(
\frac{2}{9}+\frac{1}{3}
\)
- Answer `B`: **When adding fractions, adds the numerators and denominators** (GPT-5.6 confidence 99%; 6 learner(s)). Alternates: When adding fractions, uses addition of the denominators as a common denominator, When adding fractions, adds the numerators and multiplies the denominators.
- Answer `C`: **Does not consider the denominator when adding/ subtracting fractions. Adds/subtracts the numerator and makes the denominator the one with the highest value.** (GPT-5.6 confidence 98%; 3 learner(s)). Alternates: When adding fractions, changes to common denominator but leaves numerators the same, When adding fractions, adds the numerators and denominators.

### Question 511: Express the following as a single fraction, writing your answer as simply as possible: \( \frac{t}{s}+\frac{2 s}{t} \)
- Answer `B`: **When adding fractions, adds the numerators and denominators** (GPT-5.6 confidence 99%; 5 learner(s)). Alternates: When adding fractions, uses addition of the denominators as a common denominator, Does not find a common denominator when adding/subtracting fractions.

### Question 1190: Solve the equation:
\(
-5=p+10
\)
- Answer `A`: **Confuses the inverse operations of addition and subtraction when rearranging equations** (GPT-5.6 confidence 86%; 8 learner(s)). Alternates: When solving an equation, uses the same operation rather than the inverse., Subtracts instead of adds when using inverse operations to solve an equation.

### Question 351: \( (16)^{2}=? \)
- Answer `B`: **Mixes up squaring and multiplying by 2 or doubling** (GPT-5.6 confidence 98%; 7 learner(s)). Alternates: Thinks index notation represents repeated addition rather than repeated multiplication, Thinks multiplying by a number is the same as raising to the power of that number.

### Question R1: Evaluate (-6) * (-4).
- Answer `B`: **Believes multiplying two negatives gives a negative answer** (GPT-5.6 confidence 99%; 6 learner(s)). Alternates: When multiplying with negative numbers, assumes any negative sign can be ignored, Ignores the negative sign.

## Teacher review flags

- Question 1190: Least-certain diagnoses in the class — review this item's wording, key, and distractors before reteaching.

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
