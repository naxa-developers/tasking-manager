from __future__ import annotations

import importlib
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable, Dict, Optional, Tuple

# Handlers have one of four call shapes, decided by ``scope``.
Fetcher = Callable[..., Awaitable[Any]]


def _loader(module: str, function: str) -> Callable[[], Fetcher]:
    """Resolve a fetcher lazily so importing this table stays cheap."""

    def load() -> Fetcher:
        mod = importlib.import_module(f"chat.domain.{module}")
        return getattr(mod, function)  # type: ignore[no-any-return]

    return load


@dataclass(frozen=True)
class Op:
    """One read-only capability the router may select."""

    name: str
    instruction: str
    scope: str
    load: Callable[[], Fetcher]
    required_filters: Tuple[str, ...] = ()
    allowlisted_filters: Tuple[str, ...] = field(default_factory=tuple)
    # Seconds, for ops whose cold read is slow but then cached for minutes;
    # None uses the default per-op budget (RAG_DOMAIN_TIMEOUT).
    timeout: Optional[float] = None

    @property
    def needs_project_id(self) -> bool:
        return self.scope in ("project", "project_filter")

    @property
    def takes_filters(self) -> bool:
        return self.scope in ("filter", "project_filter")


# Project-scoped ops also accept a project *name*, resolved to one project the
# asker can read before they run (chat.domain.project_lookup).
_PROJECT_NAME = ("project_name",)


def _project_op(name: str, instruction: str, module: str, function: str) -> Op:
    return Op(
        name,
        instruction,
        "project",
        _loader(module, function),
        allowlisted_filters=_PROJECT_NAME,
    )


OPS: Tuple[Op, ...] = (
    _project_op(
        "stats",
        "Live task counts and progress for one project: ready, being mapped, "
        "awaiting validation, validated, needing more mapping, bad imagery, "
        "percent mapped and validated.",
        "stats",
        "get_project_stats_evidence",
    ),
    _project_op(
        "summary",
        "One project's overview: name, status, organisation, who created it and "
        "how to contact them, difficulty, priority, progress, dates, countries, "
        "campaigns, editors.",
        "stats",
        "get_project_summary_evidence",
    ),
    _project_op(
        "project_instructions",
        "How to map one project: its own instructions, what to map, imagery, "
        "editors, and who may map or validate it.",
        "project_instructions",
        "get_project_instructions_evidence",
    ),
    _project_op(
        "can_i_contribute",
        "Whether the asker can map or validate one project right now, and why not.",
        "can_contribute",
        "get_contribution_permissions_evidence",
    ),
    Op(
        "task_detail",
        "One task of one project (needs the task number as task_id): its status, "
        "who mapped, validated or locked it, its history and comments.",
        "project_filter",
        _loader("task_detail", "get_task_detail_evidence"),
        required_filters=("task_id",),
        allowlisted_filters=("task_id", "project_name"),
    ),
    _project_op(
        "teams",
        "Teams assigned to one project and what each team may do there.",
        "teams",
        "get_project_teams_evidence",
    ),
    _project_op(
        "chat",
        "One project's Questions and Comments discussion (not comments on tasks).",
        "project_chat",
        "get_project_chat_evidence",
    ),
    _project_op(
        "project_activity",
        "Latest task events on one project: locks, mapped, validated, sent back.",
        "project_activity",
        "get_project_activity_evidence",
    ),
    _project_op(
        "project_contributions",
        "Who contributed to one project (tasks each person mapped or validated) "
        "and activity per day.",
        "project_contributions",
        "get_project_contributions_evidence",
    ),
    _project_op(
        "project_tasks",
        "Task lists for one project: each mapper's tasks and where they stand "
        "now, tasks awaiting validation, tasks needing more mapping.",
        "project_tasks",
        "get_project_tasks_evidence",
    ),
    _project_op(
        "project_mapping_issues",
        "Mapping issues validators flagged on one project's tasks.",
        "project_mapping_issues",
        "get_project_mapping_issues_evidence",
    ),
    _project_op(
        "project_annotations",
        "Machine-generated task annotations from external tools on one project.",
        "project_annotations",
        "get_project_annotations_evidence",
    ),
    _project_op(
        "similar_projects",
        "Published projects similar to one project.",
        "similar_projects",
        "get_similar_projects_evidence",
    ),
    _project_op(
        "project_partners",
        "Partner organisations supporting one project.",
        "project_partners",
        "get_project_partners_evidence",
    ),
    Op(
        "campaigns",
        "Campaigns of one project, or site campaigns that have published projects.",
        "optional_project",
        _loader("campaigns", "get_campaigns_evidence"),
    ),
    Op(
        "favorites",
        "The asker's saved (favorite) projects, or whether one project is a favorite.",
        "optional_project",
        _loader("favorites", "get_favorites_evidence"),
    ),
    Op(
        "user_tasks",
        "What happened to tasks the asker mapped: validated, awaiting "
        "validation, or sent back, with validator comments.",
        # Two-arg handler: it reads the asker's tasks, not one project's.
        "personal",
        _loader("user_tasks", "get_user_tasks_evidence"),
    ),
    Op(
        "mywork",
        "Tasks the asker has locked right now and when each lock expires.",
        "personal",
        _loader("mywork", "get_mywork_evidence"),
    ),
    Op(
        "user_profile",
        "The asker's mapping level, badges, and progress to the next level.",
        "personal",
        _loader("user_profile", "get_user_profile_evidence"),
    ),
    Op(
        "user_contributions",
        "The asker's all-time contribution totals, monthly activity, hours, "
        "and projects contributed to.",
        "personal",
        _loader("user_contributions", "get_user_contribution_evidence"),
    ),
    Op(
        "user_projects_created",
        "Projects the asker created, any status.",
        "personal",
        _loader("user_projects", "get_user_projects_created_evidence"),
    ),
    Op(
        "user_org_projects",
        "Published projects of the asker's organisations: the ones they manage, "
        "else the organisations of their teams.",
        "personal",
        _loader("user_orgs", "get_user_org_projects_evidence"),
    ),
    Op(
        "user_activity",
        "The asker's contribution streak and mapping vs validation split.",
        "personal",
        _loader("user_activity", "get_user_activity_evidence"),
    ),
    Op(
        "user_teams",
        "Teams the asker belongs to, their role in each, and pending join requests.",
        "personal",
        _loader("user_teams", "get_user_teams_evidence"),
    ),
    Op(
        "user_interests",
        "The asker's selected interests and the interest mix of the projects "
        "they contributed to.",
        "personal",
        _loader("user_interests", "get_user_interests_evidence"),
    ),
    Op(
        "user_osm_stats",
        "The asker's OpenStreetMap account age or changeset count.",
        "personal",
        _loader("user_osm_stats", "get_user_osm_stats_evidence"),
    ),
    Op(
        "notifications",
        "The asker's Tasking Manager inbox: unread count and latest messages.",
        "personal",
        _loader("notifications", "get_notifications_evidence"),
    ),
    Op(
        "global_stats",
        "Site-wide totals: users, projects, tasks mapped or validated, "
        "organisations, campaigns; which countries and organisations have the "
        "most published projects.",
        "personal",
        _loader("global_stats", "get_global_stats_evidence"),
        timeout=15.0,
    ),
    Op(
        "featured_projects",
        "Projects featured on the Tasking Manager home page.",
        "personal",
        _loader("featured_projects", "get_featured_projects_evidence"),
    ),
    Op(
        "active_projects",
        "Projects with task activity in the last 24 hours.",
        "personal",
        _loader("active_projects", "get_active_projects_evidence"),
    ),
    Op(
        "trending_projects",
        "Projects with the most contributors over the last 90 days.",
        "personal",
        _loader("trending", "get_trending_projects_evidence"),
        timeout=15.0,
    ),
    Op(
        "user_recommendations",
        "Projects recommended for the asker from their campaigns and mapping level.",
        "personal",
        _loader("recommendations", "get_user_recommendation_evidence"),
    ),
    Op(
        "project_search",
        "Find or count projects by country, difficulty, organisation, campaign, "
        "category (interest, e.g. health), expiry, mappers, or needing validation.",
        "filter",
        _loader("project_discovery", "get_project_search_evidence"),
        allowlisted_filters=(
            "difficulty",
            "based_on_skill",
            "expiring_days",
            "short_on_mappers",
            "text_search",
            "interest",
            "action",
            "country",
            "organisation",
            "campaign",
        ),
    ),
    Op(
        "organisation_info",
        "One organisation by name (full or partial): profile, project counts, campaigns.",
        "filter",
        _loader("organisation_info", "get_organisation_info_evidence"),
        required_filters=("organisation",),
        allowlisted_filters=("organisation",),
    ),
    Op(
        "team_detail",
        "One team by number: details and active members.",
        "filter",
        _loader("team_detail", "get_team_detail_evidence"),
        required_filters=("team_id",),
        allowlisted_filters=("team_id",),
    ),
)

OPS_BY_NAME: Dict[str, Op] = {op.name: op for op in OPS}

# Operations that cannot run without a single grounded project id.
PROJECT_OPS: Tuple[str, ...] = tuple(op.name for op in OPS if op.needs_project_id)

MAX_OPS_PER_TURN = 4


def prompt_catalogue() -> str:
    """The op catalogue exactly as the router model sees it."""
    return "\n".join(f"- {op.name}: {op.instruction}" for op in OPS)


def resolve(op_name: str) -> Op:
    """Registry entry for ``op_name``; raises KeyError when unknown."""
    return OPS_BY_NAME[op_name]
