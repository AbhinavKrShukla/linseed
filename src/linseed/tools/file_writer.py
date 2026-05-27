from linseed.state import ProjectState, save_state
from rich.console import Console
from pathlib import Path

console = Console()


def file_writer_node(project_root: Path):
    """
    Returns a node function that writes state artifacts to disk.
    Only writes files that are new or changed.
    """
    # Track what we've already written
    written: dict[str, str] = {}

    def node(state: ProjectState) -> dict:
        artifacts = state.get("artifacts", {})
        new_writes = []

        for filepath, content in artifacts.items():
            # Skip if content hasn't changed
            if written.get(filepath) == content:
                continue

            full_path = project_root / filepath
            full_path.parent.mkdir(parents=True, exist_ok=True)

            with open(full_path, "w") as f:
                f.write(content)

            written[filepath] = content
            new_writes.append(filepath)
            console.print(f"  [dim]📄 wrote:[/dim] {filepath}")

        if not new_writes:
            console.print("  [dim]file_writer: nothing new to write[/dim]")

        return {}  # file_writer doesn't update state, just side effects

    return node