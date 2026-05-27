from langchain_ollama import ChatOllama
from langchain_core.messages import SystemMessage, HumanMessage
from linseed.state import DEFAULT_MODEL, ProjectState, AgentDefinition
from linseed.settings import get_llm
from rich.console import Console
import json

console = Console()

ORCHESTRATOR_SYSTEM = """
You are a software project architect. Given a project description, your job is to:
1. Identify the project type (e.g. django web app, cli tool, data pipeline)
2. Define a lean team of AI agents needed to build it

Return ONLY a valid JSON object in this exact shape, nothing else:
{
  "project_type": "short description of project type",
  "agents": [
    {
      "name": "manager",
      "role": "Project Manager",
      "focus": "coordinates the team, assigns tasks, reviews progress, decides next steps"
    },
    {
      "name": "agent_name",
      "role": "Agent Role Title",
      "focus": "one sentence describing what this agent specifically does"
    }
  ]
}

Rules:
- Always include a manager agent as the first entry
- Keep the team lean: 3 to 6 agents total
- Names must be lowercase, no spaces (use underscores)
- Tailor agents specifically to the project type
"""


def orchestrator_node(state: ProjectState) -> dict:
    """
    Runs once at the start. Asks the LLM to define the agent roster
    based on the project description.
    """
    console.print("\n[bold cyan]🌱 Orchestrator:[/bold cyan] Analyzing project and assembling team...")

    messages = [
        SystemMessage(content=ORCHESTRATOR_SYSTEM),
        HumanMessage(content=f"Project description: {state['project_description']}"),
    ]

    llm = get_llm()
    response = llm.invoke(messages)
    raw = response.content.strip()

    # Strip markdown code fences if model wraps in ```json
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
    raw = raw.strip()

    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        console.print("[red]Orchestrator failed to parse agent roster. Raw output:[/red]")
        console.print(raw)
        raise

    roster: list[AgentDefinition] = parsed["agents"]
    project_type: str = parsed["project_type"]

    # Print the roster nicely
    console.print(f"\n[green]Project type:[/green] {project_type}")
    console.print("[green]Agent team assembled:[/green]")
    for agent in roster:
        console.print(f"  [cyan]{agent['name']}[/cyan] — {agent['role']}: {agent['focus']}")

    return {
        "project_type": project_type,
        "agent_roster": roster,
        "current_agent": "manager",
        "status": "planning",
        "messages": [{
            "agent": "orchestrator",
            "iteration": 0,
            "content": f"Team assembled for {project_type}: {[a['name'] for a in roster]}"
        }],
    }