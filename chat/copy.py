from __future__ import annotations

LOW_CONFIDENCE_ANSWER = (
    "I couldn't find relevant information for that question in the Tasking Manager "
    "knowledge base. Try rephrasing with more specific Tasking Manager terms like "
    "mapping, validation, projects, teams, or permissions."
)

DOMAIN_UNAVAILABLE_ANSWER = (
    "I couldn't retrieve live Tasking Manager data for that request. The project "
    "may not exist, or you may not have access to it. Check the project ID, or ask "
    "me a documentation question about mapping, validation, projects, or teams."
)

DOMAIN_TEMPORARY_ANSWER = "I couldn't reach live Tasking Manager data right now. Please try again in a moment."

BLOCKED_ANSWER = "I can't help with that."

OUT_OF_SCOPE_ANSWER = (
    "I can help with Tasking Manager questions — projects, tasks, mapping, "
    "validation, teams, and organisations. I can't answer general knowledge "
    "questions. If you meant a Tasking Manager project, give me the project ID "
    "or a country."
)


MISSING_DETAIL_ANSWER = (
    "I don't have that detail in the available data. Asking about a specific "
    "project ID (for example tasks.hotosm.org/projects/123) usually helps."
)

GENERATION_FAILED_ANSWER = (
    "I couldn't put an answer together just now. Please try again in a moment."
)

# The user asked the assistant to do something in the Tasking Manager. It can
# only read and explain: the preface says so, then the docs explain how.
ACTION_REQUEST_PREFACE = (
    "I can't make changes in the Tasking Manager for you — I can only look things "
    "up and explain them. Here is how you can do it yourself:"
)

ACTION_REQUEST_ANSWER = (
    "I can't make changes in the Tasking Manager for you — I can only look things "
    "up and explain them. I couldn't find instructions for that in the knowledge "
    "base; the project page and the Learn section of the Tasking Manager show the "
    "available actions."
)
