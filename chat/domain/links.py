"""Public Tasking Manager links rendered into evidence."""

from __future__ import annotations


def _base_url() -> str:
    from backend.config import settings

    return str(settings.APP_BASE_URL).rstrip("/")


def project_url(project_id: int) -> str:
    return f"{_base_url()}/projects/{int(project_id)}"


def task_url(project_id: int, task_id: int) -> str:
    return f"{_base_url()}/projects/{int(project_id)}/tasks?search={int(task_id)}"


def team_url(team_id: int) -> str:
    return f"{_base_url()}/teams/{int(team_id)}"


def inbox_url() -> str:
    return f"{_base_url()}/inbox"
