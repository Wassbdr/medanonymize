"""Mesure du rappel de pseudonymisation sur le corpus annoté."""

from __future__ import annotations

from dataclasses import dataclass, field

from medanonymize.pipeline import DEFAULT_DATE_MODE, anonymize_text
from tests.corpus import Case


def anonymize(text: str, nlp=None, date_mode: str = DEFAULT_DATE_MODE) -> str:
    return anonymize_text(
        text, nlp, require_model=False, date_mode=date_mode, seed="tests"
    )


@dataclass
class CaseReport:
    case: str
    leaked: list[str] = field(default_factory=list)
    destroyed: list[str] = field(default_factory=list)
    expected: int = 0
    output: str = ""

    @property
    def caught(self) -> int:
        return self.expected - len(self.leaked)

    @property
    def ok(self) -> bool:
        return not self.leaked and not self.destroyed


def evaluate_case(case: Case, nlp=None, date_mode: str = DEFAULT_DATE_MODE) -> CaseReport:
    """
    Vérifier qu'aucune chaîne identifiante ne subsiste et qu'aucun terme clinique
    n'a été détruit.

    Les dates changent de camp selon `date_mode` : attendues absentes en mode `tag`,
    attendues présentes en mode `keep`.
    """
    output = anonymize(case.text, nlp, date_mode)
    expected_leaks = case.leaks_for(date_mode)
    return CaseReport(
        case=case.name,
        leaked=[leak for leak in expected_leaks if leak in output],
        destroyed=[term for term in case.keep_for(date_mode) if term not in output],
        expected=len(expected_leaks),
        output=output,
    )


def evaluate(
    cases: list[Case], nlp=None, date_mode: str = DEFAULT_DATE_MODE
) -> list[CaseReport]:
    return [evaluate_case(case, nlp, date_mode) for case in cases]


def recall(reports: list[CaseReport]) -> float:
    expected = sum(report.expected for report in reports)
    if not expected:
        return 1.0
    return sum(report.caught for report in reports) / expected


def label_recall(
    cases: list[Case], nlp=None, date_mode: str = DEFAULT_DATE_MODE
) -> dict[str, tuple[int, int]]:
    """Rappel par label attendu : `{label: (détectés, attendus)}`."""
    tally: dict[str, list[int]] = {}
    for case in cases:
        report = evaluate_case(case, nlp, date_mode)
        for label in case.labels:
            slot = tally.setdefault(label, [0, 0])
            slot[1] += report.expected
            slot[0] += report.caught
    return {label: (found, total) for label, (found, total) in tally.items()}
