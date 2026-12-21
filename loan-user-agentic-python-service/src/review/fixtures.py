"""Named offline examples shared by the CLI and the graph."""

REQUIRED = ("application form", "income summary", "business profile", "cash-flow summary")

# Each fixture supplies the available documents and the number of scripted timeouts.
SCENARIOS = {
    "complete": (REQUIRED, 0),
    "missing": (REQUIRED[:-1], 0),
    "retry": (REQUIRED, 1),
    "outage": (REQUIRED, 2),
}
