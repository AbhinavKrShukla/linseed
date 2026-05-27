from langchain_core.messages import SystemMessage, HumanMessage
from linseed.agents.base import BaseAgent
from linseed.state import ProjectState, DEFAULT_MODEL
from rich.console import Console
import json

console = Console()

WORKER_PLAN_SYSTEM = """
You are {name}, a {role}.
Your focus: {focus}

Given a task, first plan which files you need to create or modify.

Return ONLY valid JSON:
{{
  "thoughts": "brief reasoning",
  "task_completed": "one line of what you will do",
  "files": ["relative/path/file1.py", "relative/path/file2.py"],
  "notes": "anything important for other agents"
}}

If no files are needed, return an empty list for files.
"""

WORKER_FILE_SYSTEM = """
You are {name}, a {role}.
Your focus: {focus}

Write the complete content for the file: {filepath}

Project context:
{context}

Task: {instruction}

Rules:
- Output ONLY the raw file content
- No explanations, no markdown, no code fences
- Write complete, working code
- Start writing immediately
"""


class WorkerAgent(BaseAgent):

    def __init__(self, name: str, role: str, focus: str, model: str = DEFAULT_MODEL):
        super().__init__(name=name, role=role, focus=focus)

    def run(self, state: ProjectState) -> dict:
        context = self._format_context(state)
        instruction = self._find_my_instruction(state)

        console.print(f"  [dim]Task:[/dim] {instruction}")

        # -- Step 1: Get the plan (clean JSON, no code) --
        plan_system = WORKER_PLAN_SYSTEM.format(
            name=self.name,
            role=self.role,
            focus=self.focus,
        )

        plan_response = self.llm.invoke([
            SystemMessage(content=plan_system),
            HumanMessage(content=(
                f"Project context:\n{context}\n\n"
                f"Your task: {instruction}"
            )),
        ])

        plan = self._parse_json(plan_response.content)

        if not plan:
            console.print(f"  [yellow]{self.name}: failed to produce plan, skipping.[/yellow]")
            return self._skip_task(state)

        files = plan.get("files", [])
        task_completed = plan.get("task_completed", "")
        notes = plan.get("notes", "")
        thoughts = plan.get("thoughts", "")

        console.print(f"  [dim]Thoughts:[/dim] {thoughts}")
        console.print(f"  [dim]Files to write:[/dim] {files}")

        # -- Step 2: Write each file separately as plain text --
        new_artifacts = {}
        file_system = WORKER_FILE_SYSTEM.format(
            name=self.name,
            role=self.role,
            focus=self.focus,
            filepath="{filepath}",  # filled per file below
            context=context,
            instruction=instruction,
        )

        for filepath in files:
            console.print(f"  [dim]Writing:[/dim] {filepath}")
            file_response = self.llm.invoke([
                SystemMessage(content=file_system.replace("{filepath}", filepath)),
                HumanMessage(content=f"Write the complete content for: {filepath}"),
            ])
            content = file_response.content.strip()

            # Strip accidental code fences
            if content.startswith("```"):
                lines = content.split("\n")
                content = "\n".join(lines[1:-1]) if lines[-1].strip() == "```" else "\n".join(lines[1:])

            new_artifacts[filepath] = content
            console.print(f"  [green]✓[/green] {filepath} ({len(content)} chars)")

        merged_artifacts = {**state.get("artifacts", {}), **new_artifacts}

        task_queue = list(state.get("task_queue", []))
        completed = list(state.get("completed_tasks", []))
        if task_queue:
            done = task_queue.pop(0)
            completed.append(done)

        return {
            "artifacts": merged_artifacts,
            "task_queue": task_queue,
            "completed_tasks": completed,
            "current_agent": "manager",
            "messages": [self._log_message(state, (
                f"Completed: {task_completed}. "
                f"Files: {list(new_artifacts.keys())}. "
                f"Notes: {notes}"
            ))],
        }

    def _skip_task(self, state: ProjectState) -> dict:
        """Gracefully skip a task when the agent fails completely."""
        task_queue = list(state.get("task_queue", []))
        completed = list(state.get("completed_tasks", []))
        if task_queue:
            skipped = task_queue.pop(0)
            completed.append(f"[SKIPPED] {skipped}")
        return {
            "task_queue": task_queue,
            "completed_tasks": completed,
            "current_agent": "manager",
            "messages": [self._log_message(state, f"{self.name} skipped task due to failure")],
        }

    def _find_my_instruction(self, state: ProjectState) -> str:
        messages = state.get("messages", [])
        for msg in reversed(messages):
            if msg.get("agent") == "manager" and self.name in msg.get("content", ""):
                return msg["content"]
        task_queue = state.get("task_queue", [])
        if task_queue:
            return task_queue[0]
        return f"Continue working on the project as {self.role}."