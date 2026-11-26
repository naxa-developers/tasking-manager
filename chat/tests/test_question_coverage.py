"""Evidence for questions that used to need guessing or arithmetic."""

from __future__ import annotations

from chat.domain.global_stats import GlobalStatsEvidence
from chat.domain.stats import ProjectSummaryEvidence
from chat.domain.user_contributions import _month_change
from chat.domain.user_orgs import OrgProjectGroup, UserOrgProjectsEvidence
from chat.router import _validate_filters


def test_month_comparison_is_worked_out_and_marked_partial() -> None:
    assert _month_change(30, 20, 12) == (
        "change_vs_last_month: +10 (+50%) (this month so far, day 12 of the "
        "month, against the whole of last month)"
    )
    assert _month_change(5, 8, 3).startswith("change_vs_last_month: -3 (-38%)")
    # No percentage against an empty month.
    assert _month_change(4, 0, 9).startswith("change_vs_last_month: +4 (this month")


def test_a_category_word_becomes_the_interest_filter() -> None:
    filters = _validate_filters({"interest": "Health-oriented"}, ["project_search"])
    assert filters == {"interest": "health"}
    assert _validate_filters(
        {"interest": "Disaster response projects"}, ["project_search"]
    ) == {"interest": "disaster response"}


def test_rankings_of_published_projects_by_country_and_organisation() -> None:
    lines = GlobalStatsEvidence(
        status="OK",
        user_id=7,
        published_by_country=(("Nepal", 12), ("Kenya", 9)),
        published_by_organisation=(),
    ).to_prompt_block()
    assert (
        "countries_with_most_published_projects (public projects, highest first): Nepal: 12; Kenya: 9"
        in lines
    )
    assert (
        "organisations_with_most_published_projects (public projects, highest first): none"
        in lines
    )
    unavailable = GlobalStatsEvidence(status="OK", user_id=7).to_prompt_block()
    assert (
        "countries_with_most_published_projects (public projects, highest first): could not be loaded right now"
        in unavailable
    )
    assert "not tracked" not in unavailable


def test_project_contact_names_the_creator_and_the_discussion() -> None:
    block = ProjectSummaryEvidence(
        status="OK", project_id=42, author="mapper_ana"
    ).to_prompt_block()
    assert 'created_by: "mapper_ana"' in block
    assert (
        "contact: post in the project's Questions and Comments section and @mention mapper_ana"
        in block
    )
    assert "/projects/42#questionsAndComments" in block


def test_organisations_through_teams_for_people_who_manage_none() -> None:
    block = UserOrgProjectsEvidence(
        status="OK",
        user_id=7,
        groups=(OrgProjectGroup(organisation="HOT", total_projects=3),),
        organisations_total=1,
        relation="teams",
    ).to_prompt_block()
    assert "organisations_of_your_teams: 1 (the asker manages no organisation" in block
    assert 'organisation: "HOT" | published_projects: 3' in block
