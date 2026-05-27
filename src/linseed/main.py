import typer
from rich.console import Console
from rich.panel import Panel
from rich.tree import Tree
from pathlib import Path
import json

from linseed.state import (
    ProjectState,
    save_state,
    load_state,
    state_exists,
    LINSEED_DIR,
)

from linseed.graph import build_graph
from linseed.orchestrator import orchestrator_node

app = typer.Typer(help="Linseed — grow projects from a seed.")
console = Console()


@app.command()
def init(
    description: str = typer.Option(None, "--description", "-d", help="Project description"),
):
    """Initialize a new linseed project in the current directory."""
    project_root = Path.cwd()

    if state_exists(project_root):
        console.print("[yellow]A linseed project already exists here. Use `linseed grow` to continue.[/yellow]")
        raise typer.Exit()

    if not description:
        description = typer.prompt("Describe your project")

    # Seed the initial state
    initial_state: ProjectState = {
        "project_description": description,
        "project_type": "",
        "agent_roster": [],
        "iteration": 0,
        "status": "planning",
        "task_queue": [],
        "completed_tasks": [],
        "artifacts": {},
        "messages": [],
        "current_agent": "",
        "human_feedback": "",

        # -- Project Map --
        "project_map": {
            "architecture": "",
            "modules": {},
            "dependencies": [],
            "file_tree": {},
            "decisions": [],
            "known_issues": [],
            "iteration_summary": {},
        },
    }

    save_state(initial_state, project_root)

    console.print(Panel(
        f"[green]Linseed initialized.[/green]\n\n"
        f"[bold]Project:[/bold] {description}\n"
        f"[dim]Workspace:[/dim] {project_root / LINSEED_DIR}",
        title="🌱 Linseed",
        border_style="green",
    ))
    console.print("\nRun [bold]linseed grow[/bold] to start growing your project.")


@app.command()
def grow():
    """Start or resume growing the project."""
    project_root = Path.cwd()

    if not state_exists(project_root):
        console.print("[red]No linseed project found. Run `linseed init` first.[/red]")
        raise typer.Exit()

    state = load_state(project_root)

    # Guard: already done; if human feedback is there then replan and continue to grow
    if state["status"] == "done":
        if not state.get("human_feedback", "").strip():
            console.print("[green]This project is fully grown. Use `linseed feedback` to guide the next iteration.[/green]")
            raise typer.Exit()
        else:
            # Feedback exists — start a new iteration
            state["status"] = "working"
            state["iteration"] += 1
            state["task_queue"] = []
            state["completed_tasks"] = []
            save_state(state, project_root)
            console.print(f"[cyan]Starting iteration {state['iteration']} with feedback...[/cyan]")

    console.print(Panel(
        f"[bold]Project:[/bold] {state['project_description']}\n"
        f"[bold]Iteration:[/bold] {state['iteration']}\n"
        f"[bold]Status:[/bold] {state['status']}",
        title="🌱 Growing...",
        border_style="cyan",
    ))

    # First run — no roster yet, run orchestrator first
    if not state["agent_roster"]:
        console.print("[dim]Running orchestrator to assemble team...[/dim]")
        updates = orchestrator_node(state)
        merged = {**state, **updates}
        merged["messages"] = state["messages"] + updates.get("messages", [])
        save_state(merged, project_root)
        state = merged

    graph = build_graph(state, project_root)

    try:
        final_state = graph.invoke(state)
        save_state(final_state, project_root)
        console.print(Panel(
            "[green]Linseed finished this iteration.[/green]",
            title="🌳 Done",
            border_style="green",
        ))
    except KeyboardInterrupt:
        # Save whatever state we have at interrupt time
        current_state = load_state(project_root)
        current_state["status"] = "paused"
        save_state(current_state, project_root)
        console.print("\n[yellow]Paused. Run `linseed grow` to resume or `linseed feedback` to inject guidance.[/yellow]")


@app.command()
def status():
    """Show current project state."""
    project_root = Path.cwd()

    if not state_exists(project_root):
        console.print("[red]No linseed project found here.[/red]")
        raise typer.Exit()

    state = load_state(project_root)

    # Project info
    console.print(Panel(
        f"[bold]Description:[/bold] {state['project_description']}\n"
        f"[bold]Type:[/bold] {state['project_type'] or 'not determined yet'}\n"
        f"[bold]Status:[/bold] {state['status']}\n"
        f"[bold]Iteration:[/bold] {state['iteration']}",
        title="🌱 Linseed Status",
        border_style="cyan",
    ))

    # Agent roster
    if state["agent_roster"]:
        roster_tree = Tree("[bold]Agent Roster[/bold]")
        for agent in state["agent_roster"]:
            roster_tree.add(f"[cyan]{agent['name']}[/cyan] — {agent['role']}")
        console.print(roster_tree)

    # Tasks
    if state["task_queue"]:
        task_tree = Tree("[bold]Pending Tasks[/bold]")
        for task in state["task_queue"]:
            task_tree.add(f"[yellow]{task}[/yellow]")
        console.print(task_tree)

    if state["completed_tasks"]:
        done_tree = Tree("[bold]Completed Tasks[/bold]")
        for task in state["completed_tasks"]:
            done_tree.add(f"[green]✓[/green] {task}")
        console.print(done_tree)

    # Artifacts
    if state["artifacts"]:
        artifact_tree = Tree("[bold]Artifacts[/bold]")
        for filename in state["artifacts"]:
            artifact_tree.add(f"[dim]{filename}[/dim]")
        console.print(artifact_tree)


@app.command()
def feedback(
    message: str = typer.Argument(..., help="Feedback to inject into the current run"),
):
    """Inject human feedback into a paused project."""
    project_root = Path.cwd()

    if not state_exists(project_root):
        console.print("[red]No linseed project found here.[/red]")
        raise typer.Exit()

    state = load_state(project_root)

    if state["status"] != "paused":
        console.print(f"[yellow]Project is not paused (current status: {state['status']}). Feedback will be stored anyway.[/yellow]")

    state["human_feedback"] = message
    save_state(state, project_root)

    console.print(f"[green]Feedback stored:[/green] {message}")
    console.print("Run [bold]linseed grow[/bold] to resume.")


if __name__ == "__main__":
    app()