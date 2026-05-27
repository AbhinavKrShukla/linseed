from langchain_ollama import ChatOllama
from langchain_core.messages import SystemMessage, HumanMessage
from linseed.state import ProjectState, DEFAULT_MODEL
from linseed.settings import get_llm
from rich.console import Console
import json

console = Console()


MAP_UPDATER_SYSTEM = """
You are a project map updater. You receive the current project map and the latest agent messages.
Update ONLY the fields that have changed. Return the full updated map as a JSON object.

Return ONLY valid JSON in this exact shape, nothing else:
{
  "architecture": "string",
  "modules": {"module_name": "what it does"},
  "dependencies": ["dep1", "dep2"],
  "file_tree": {"filepath": "one line purpose"},
  "decisions": ["decision 1", "decision 2"],
  "known_issues": ["issue 1"],
  "iteration_summary": {"0": "what happened in iteration 0"}
}

Be concise. Only add new information, preserve existing entries.
"""


def map_updater_node(state: ProjectState) -> dict:
    console.print("  [dim]map_updater: updating project map...[/dim]")

    # Only look at recent messages to keep tokens low
    recent_messages = state["messages"][-5:]
    recent_str = "\n".join(
        f"{m['agent']}: {m['content']}" for m in recent_messages
    )

    current_map = state.get("project_map", {})

    messages = [
        SystemMessage(content=MAP_UPDATER_SYSTEM),
        HumanMessage(content=(
            f"Current map:\n{json.dumps(current_map, indent=2)}\n\n"
            f"Recent agent activity:\n{recent_str}"
        )),
    ]

    llm = get_llm()
    response = llm.invoke(messages)
    raw = response.content.strip()

    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
    raw = raw.strip()

    try:
        updated_map = json.loads(raw)
        console.print("  [dim]map_updater: map updated[/dim]")
        return {"project_map": updated_map}
    except json.JSONDecodeError:
        console.print("[yellow]map_updater: failed to parse, keeping existing map[/yellow]")
        return {}