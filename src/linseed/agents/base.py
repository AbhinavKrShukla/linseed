# from langchain_ollama import ChatOllama
from linseed.state import DEFAULT_MODEL, ProjectState
from linseed.settings import get_llm
from pathlib import Path
import json
from rich.console import Console
import json

console = Console()


class BaseAgent:
    """All linseed agents inherit from this."""

    def __init__(self, name: str, role: str, focus: str, llm=None):
        self.name = name
        self.role = role
        self.focus = focus
        self.llm = get_llm()

    def _build_system_prompt(self) -> str:
        return (
            f"You are {self.name}, a {self.role}.\n"
            f"Your focus: {self.focus}\n"
            f"You are part of a collaborative AI team building a software project together.\n"
            f"Be precise, practical, and output only what is asked of you."
        )

    def _format_context(self, state: ProjectState) -> str:
        lines = [
            f"Project: {state['project_description']}",
            f"Type: {state['project_type']}",
            f"Iteration: {state['iteration']}",
            f"Status: {state['status']}",
        ]

        pm = state.get("project_map", {})

        if pm.get("architecture"):
            lines.append(f"Architecture: {pm['architecture']}")

        if pm.get("modules"):
            modules = ", ".join(f"{k} ({v})" for k, v in pm["modules"].items())
            lines.append(f"Modules: {modules}")

        if pm.get("dependencies"):
            lines.append(f"Dependencies: {', '.join(pm['dependencies'])}")

        if pm.get("file_tree"):
            files = ", ".join(f"{k}: {v}" for k, v in pm["file_tree"].items())
            lines.append(f"Files: {files}")

        if pm.get("known_issues"):
            lines.append(f"Known issues: {', '.join(pm['known_issues'])}")

        if pm.get("decisions"):
            lines.append(f"Key decisions: {', '.join(pm['decisions'])}")

        # Fall back to raw task info
        if state.get("task_queue"):
            task_strs = [
                t.get("description", str(t)) if isinstance(t, dict) else str(t)
                for t in state["task_queue"]
            ]
            lines.append("Pending: " + ", ".join(task_strs))

        if state.get("completed_tasks"):
            done_strs = [
                t.get("description", str(t)) if isinstance(t, dict) else str(t)
                for t in state["completed_tasks"]
            ]
            lines.append("Completed: " + ", ".join(done_strs))

        if state.get("human_feedback"):
            lines.append(f"Human feedback: {state['human_feedback']}")

        return "\n".join(lines)

    def _log_message(self, state: ProjectState, content: str) -> dict:
        """Build a message dict to append to state['messages']."""
        return {
            "agent": self.name,
            "iteration": state["iteration"],
            "content": content,
        }
    
    def _parse_json(self, raw: str) -> dict:
        raw = raw.strip()
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
        raw = raw.strip()
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            console.print("[red]Manager failed to parse JSON. Raw:[/red]")
            console.print(raw)
            return {}

    def run(self, state: ProjectState) -> dict:
        """
        Override this in each agent subclass.
        Must return a dict of state keys to update.
        """
        raise NotImplementedError