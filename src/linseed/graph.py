from langgraph.graph import StateGraph, END
from linseed.state import ProjectState, save_state, DEFAULT_MODEL
from linseed.orchestrator import orchestrator_node
from linseed.agents.manager import ManagerAgent
from linseed.agents.base import BaseAgent
from linseed.tools.map_updater import map_updater_node
from linseed.tools.file_writer import file_writer_node
from linseed.agents.worker import WorkerAgent
from rich.console import Console
from pathlib import Path
from langchain_core.messages import SystemMessage, HumanMessage
import json

console = Console()


# -- Dynamic agent node factory --

def make_agent_node(agent: BaseAgent, project_root: Path):
    """
    Wraps an agent's run() into a LangGraph node function.
    Also saves state to disk after every agent step.
    """
    def node(state: ProjectState) -> dict:
        console.print(f"\n[bold magenta]{agent.name}:[/bold magenta] Running...")
        updates = agent.run(state)

        # Merge updates into state and persist
        merged = {**state, **updates}
        # messages are append-only so handle separately
        if "messages" in updates:
            merged["messages"] = state["messages"] + updates["messages"]
        save_state(merged, project_root)

        return updates
    return node


# -- Routing logic --

def route_after_manager(state: ProjectState) -> str:
    """
    Conditional edge after manager runs.
    Routes to the next agent, or ends if done/paused.
    """
    if state["status"] == "done":
        return END
    if state["status"] == "paused":
        return END

    next_agent = state.get("current_agent", "")

    if not next_agent or next_agent == "manager":
        return "manager"

    # Route to the named agent if it exists as a node
    return next_agent


def route_after_agent(state: ProjectState) -> str:
    """
    After any non-manager agent runs, always go to:
    file_writer -> map_updater -> manager
    """
    return "file_writer"


# -- Graph builder --

def build_graph(state: ProjectState, project_root: Path) -> StateGraph:
    """
    Dynamically builds the graph based on the agent roster in state.
    Called after orchestrator has run and roster is known.
    """
    builder = StateGraph(ProjectState)

    # -- Static nodes --
    builder.add_node("orchestrator", orchestrator_node)
    builder.add_node("file_writer", file_writer_node(project_root))
    builder.add_node("map_updater", map_updater_node)

    manager = ManagerAgent(model=DEFAULT_MODEL)
    builder.add_node("manager", make_agent_node(manager, project_root))

    # -- Dynamic agent nodes from roster --
    for agent_def in state.get("agent_roster", []):
        if agent_def["name"] == "manager":
            continue

        agent = WorkerAgent(
            name=agent_def["name"],
            role=agent_def["role"],
            focus=agent_def["focus"],
            model=DEFAULT_MODEL,
        )
        builder.add_node(agent_def["name"], make_agent_node(agent, project_root))
        builder.add_edge(agent_def["name"], "file_writer")

    # -- Edges --
    if state.get("agent_roster"):
        builder.set_entry_point("manager")
    else:
        builder.set_entry_point("orchestrator")
        builder.add_edge("orchestrator", "manager")

    agent_names = [
        a["name"] for a in state.get("agent_roster", [])
        if a["name"] != "manager"
    ]

    builder.add_conditional_edges(
        "manager",
        route_after_manager,
        {
            "manager": "manager",
            "file_writer": "file_writer",
            END: END,
            **{name: name for name in agent_names},
        }
    )

    builder.add_edge("file_writer", "map_updater")
    builder.add_edge("map_updater", "manager")

    return builder.compile()