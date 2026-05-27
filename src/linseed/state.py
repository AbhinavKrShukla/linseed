from typing import TypedDict, Annotated
import operator
import json
from pathlib import Path

LINSEED_DIR = ".linseed"
STATE_FILE = f"{LINSEED_DIR}/state.json"
# Model config — change this to switch models globally
DEFAULT_MODEL = "llama3.2:3b"

class AgentDefinition(TypedDict):
    name: str          # e.g. "coder"
    role: str          # e.g. "Senior Python Developer"
    focus: str         # e.g. "writes and edits source code"


class ProjectMap(TypedDict):
    # Structure
    architecture: str          # e.g. "Django MVC with REST API, Postgres DB"
    modules: dict[str, str]    # module_name -> what it does
    dependencies: list[str]    # e.g. ["django", "celery", "psycopg2"]
    file_tree: dict[str, str]  # filepath -> one-line purpose

    # Progress
    decisions: list[str]       # key decisions made so far
    known_issues: list[str]    # things flagged but not fixed yet
    iteration_summary: dict[str, str]  # iteration number -> what changed


class ProjectState(TypedDict):
    # -- Project identity --
    project_description: str
    project_type: str              # e.g. "django web app"

    # -- Agent team --
    agent_roster: list[AgentDefinition]

    # -- Work tracking --
    iteration: int                 # which spiral loop we're on
    status: str                    # planning | working | reviewing | done | paused
    task_queue: list[str]          # pending tasks
    completed_tasks: list[str]     # done tasks

    # -- The tree (artifacts) --
    artifacts: dict[str, str]      # filename -> content (relative to project root)

    # -- Communication --
    messages: Annotated[list[dict], operator.add]   # append-only log
    current_agent: str
    human_feedback: str            # injected feedback if user interrupts

    # -- Project Map --
    project_map: ProjectMap        # helps analyze the full project in detail with least tokens


def save_state(state: ProjectState, project_root: Path) -> None:
    linseed_dir = project_root / LINSEED_DIR
    linseed_dir.mkdir(exist_ok=True)
    state_path = project_root / STATE_FILE
    with open(state_path, "w") as f:
        json.dump(state, f, indent=2)


def load_state(project_root: Path) -> ProjectState | None:
    state_path = project_root / STATE_FILE
    if not state_path.exists():
        return None
    with open(state_path, "r") as f:
        return json.load(f)


def state_exists(project_root: Path) -> bool:
    return (project_root / STATE_FILE).exists()