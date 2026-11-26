"""Task counts arrive answer-ready: a small model must never have to add them."""

from __future__ import annotations

from chat.domain.task_counts import (
    BADIMAGERY,
    INVALIDATED,
    LOCKED_FOR_MAPPING,
    LOCKED_FOR_VALIDATION,
    MAPPED,
    READY,
    VALIDATED,
    TaskCounts,
)

# One project in every state: 8 ready, 3 sent back, 1 being mapped,
# 4 mapped, 1 being validated, 20 validated, 2 bad imagery.
COUNTS = TaskCounts(
    by_status={
        READY: 8,
        INVALIDATED: 3,
        LOCKED_FOR_MAPPING: 1,
        MAPPED: 4,
        LOCKED_FOR_VALIDATION: 1,
        VALIDATED: 20,
        BADIMAGERY: 2,
    }
)


def _line(name: str) -> str:
    return next(line for line in COUNTS.lines() if line.startswith(f"{name}:"))


def test_left_to_map_is_every_task_not_mapped_yet() -> None:
    # Ready + sent back for more mapping + being mapped now; never bad imagery.
    assert COUNTS.left_to_map == 12
    assert _line("tasks_left_to_map").startswith("tasks_left_to_map: 12 (")


def test_the_summary_sentence_adds_up_to_the_total() -> None:
    sentence = COUNTS.in_short()
    assert sentence.startswith("39 tasks in total: 12 left to map, ")
    assert "5 mapped and waiting for validation" in sentence
    assert "20 validated" in sentence and "2 marked as bad imagery" in sentence
    assert 12 + 5 + 20 + 2 == COUNTS.total
    # TM's progress bar: mapped + validated over everything but bad imagery.
    assert "Progress: 67% mapped, 54% validated." in sentence


def test_answer_ready_lines_come_first() -> None:
    names = [line.split(":", 1)[0] for line in COUNTS.lines()]
    assert names[:3] == ["in_short", "tasks_left_to_map", "tasks_awaiting_validation"]


def test_an_empty_project_says_so() -> None:
    assert TaskCounts(by_status={}).in_short() == "this project has no tasks."


def test_project_summary_and_task_lists_carry_the_same_counts() -> None:
    from chat.domain.project_tasks import ProjectTasksEvidence
    from chat.domain.stats import ProjectSummaryEvidence

    summary = ProjectSummaryEvidence(
        status="OK", project_id=7, percent_mapped=50, counts=COUNTS
    ).to_prompt_block()
    tasks = ProjectTasksEvidence(
        status="OK", project_id=7, counts=COUNTS
    ).to_prompt_block()
    for block in (summary, tasks):
        assert f"tasks_in_short: {COUNTS.in_short()}" in block
    # Live counts replace the stored percentage, which can drift.
    assert "percent_mapped: 50%" not in summary
