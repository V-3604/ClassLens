"""Typed data model for ClassLens.

Structured records passed between pipeline stages. Fully defined; extend as needed.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Question:
    question_id: str
    text: str
    correct_answer: str
    options: dict[str, str] = field(default_factory=dict)  # e.g. {"A": "12", "B": "13"}
    standard: str | None = None  # e.g. a CCSS code, if the export provides one


@dataclass
class StudentResponse:
    student_id: str
    question_id: str
    chosen_answer: str
    explanation: str | None = None  # optional free-text reasoning


@dataclass
class Misconception:
    misconception_id: str
    text: str


@dataclass
class MisconceptionMatch:
    student_id: str
    question_id: str
    chosen_answer: str
    misconception: Misconception | None  # None if it looks like a careless slip / no clear match
    confidence: float
    is_slip: bool = False
    rationale: str = ""
    candidate_ids: list[str] = field(default_factory=list)


@dataclass
class ClassProfile:
    n_students: int
    ranked_misconceptions: list[tuple[Misconception, float]] = field(default_factory=list)  # (misconception, prevalence 0..1)
    affected_students: dict[str, list[str]] = field(default_factory=dict)  # misconception_id -> [student_id]
    per_question: dict[str, list[MisconceptionMatch]] = field(default_factory=dict)  # question_id -> matches


@dataclass
class BrokenQuestionFlag:
    question_id: str
    reason: str
    fraction_wrong: float


@dataclass
class ReteachPlan:
    misconception: Misconception
    worked_example: str
    counterexample: str
    practice_problems: list[str]
    recheck_item: str  # drawn from the verified factory (see GeneratedItem)


@dataclass
class BuggyRule:
    """An executable misconception: a buggy Algebra-1 transform.

    `misconception_id` links to the Eedi misconception this rule enacts.
    `apply` takes a parsed SymPy expression and returns the wrong result the
    misconception produces (implemented in buggy_rules.py, not here).
    """

    rule_id: str
    misconception_id: str
    description: str


@dataclass
class RuleValidationResult:
    rule_id: str
    n_items: int  # labeled Eedi items tried
    n_reproduced: int  # items where the rule reproduced the real human-authored distractor
    reproduction_rate: float
    n_grammar_matched: int = 0  # extracted expressions accepted by this rule's narrow grammar
    n_out_of_grammar: int = 0
    n_in_grammar_mismatched: int = 0

    @property
    def conditional_reproduction_rate(self) -> float:
        """Return reproduction among grammar-compatible extractions only."""
        return self.n_reproduced / self.n_grammar_matched if self.n_grammar_matched else 0.0

    @property
    def coverage_rate(self) -> float:
        """Return the share of eligible cached extractions accepted by the rule grammar."""
        return self.n_grammar_matched / self.n_items if self.n_items else 0.0


@dataclass
class GeneratedItem:
    misconception_id: str
    stem: str
    correct_answer: str  # SymPy-computed
    distractor: str  # produced by the buggy rule, not the LLM
    verified: bool  # passed blind round-trip re-diagnosis
    attempts: int  # generation attempts until accepted (or given up)
    retrieval_hit: bool | None = None
    rejection_reason: str | None = None


@dataclass
class FactoryResult:
    misconception_id: str
    accepted: list[GeneratedItem] = field(default_factory=list)
    rejected: list[GeneratedItem] = field(default_factory=list)
    acceptance_rate: float = 0.0
    n_retrieval_hits: int = 0
    n_retrieval_misses: int = 0

    @property
    def retrieval_recall(self) -> float:
        """Return target-label recall among viable factory attempts."""
        total = self.n_retrieval_hits + self.n_retrieval_misses
        return self.n_retrieval_hits / total if total else 0.0


@dataclass
class BenchmarkResult:
    n_items: int
    accuracy_at_1_embed_only: float
    accuracy_at_3_embed_only: float
    accuracy_at_1_with_rerank: float
    accuracy_at_3_with_rerank: float
    accuracy_at_1_with_hypothesis_rerank: float = 0.0
    accuracy_at_3_with_hypothesis_rerank: float = 0.0
    recall_at_25_embed_only: float = 0.0
    recall_at_25_with_hypothesis: float = 0.0
    embedding_model: str = ""
    n_items_rerank: int = 0
    n_items_hypothesis_rerank: int = 0
    correct_at_1_embed_only: int = 0
    correct_at_3_embed_only: int = 0
    correct_at_1_embed_for_rerank: int = 0
    correct_at_1_with_rerank: int = 0
    correct_at_3_with_rerank: int = 0
    correct_at_1_with_hypothesis_rerank: int = 0
    correct_at_3_with_hypothesis_rerank: int = 0

    @property
    def lift_at_1(self) -> float:
        return self.accuracy_at_1_with_rerank - self.accuracy_at_1_embed_only

    @property
    def hypothesis_lift_at_1(self) -> float:
        """Improvement of the complete hypothesis-plus-rerank arm over local retrieval."""
        return self.accuracy_at_1_with_hypothesis_rerank - self.accuracy_at_1_embed_only
