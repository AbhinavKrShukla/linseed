from langchain_core.messages import SystemMessage, HumanMessage
from linseed.agents.base import BaseAgent
from linseed.state import ProjectState, DEFAULT_MODEL
from linseed.settings import get_llm
from rich.console import Console
import json

console = Console()

MANAGER_PLANNING_PROMPT = """
You are the project manager. Based on the project description and your team, create an initial task plan.

Return ONLY a valid JSON object:
{{
  "tasks": [
    "task description 1",
    "task description 2"
  ],
  "first_agent": "agent_name who should handle the first task",
  "first_task": "specific instruction for the first agent"
}}

Keep tasks concrete and small. Each task should be doable by one agent in one step.
Do not over-plan. 4 to 8 tasks for the first iteration.
Names must match the available agent roster exactly.
"""

# =======================================================================================================================

MANAGER_REVIEW_PROMPT = """
You are the project manager reviewing progress after a work step.

Look at what has been completed, what is pending, and any human feedback.
Decide what happens next.

Return ONLY a valid JSON object:
{
  "decision": "continue | revise | done",
  "next_agent": "exact agent name from the roster (e.g. coder, tester) or empty string if done",
  "next_instruction": "specific instruction for the next agent",
  "reason": "why you made this decision"
}

RULES:
- "next_agent" must be ONLY the agent's short name (e.g. "coder"), never a task description
- "continue" means move forward to the next pending task
- "revise" means something needs to be fixed — route back to an earlier agent  
- "done" means the project is complete for this iteration
- Always pick the most appropriate agent from the available roster for the next task
"""


class ManagerAgent(BaseAgent):

    def __init__(self, model: str = DEFAULT_MODEL):
        super().__init__(
            name="manager",
            role="Project Manager",
            focus="coordinates the team, plans tasks, reviews progress, drives the spiral",
            llm=get_llm(),
        )

    def run(self, state: ProjectState) -> dict:
        context = self._format_context(state)
        status = state["status"]

        if status == "planning":
            return self._plan(state, context)
        else:
            return self._review(state, context)

    def _plan(self, state: ProjectState, context: str) -> dict:
        console.print("\n[bold cyan]Manager:[/bold cyan] Creating initial task plan...")

        roster_str = ", ".join(
            f"{a['name']} ({a['role']})" for a in state["agent_roster"]
        )

        messages = [
            SystemMessage(content=MANAGER_PLANNING_PROMPT),
            HumanMessage(content=(
                f"{context}\n\n"
                f"Available agents: {roster_str}"
            )),
        ]

        response = self.llm.invoke(messages)
        parsed = self._parse_json(response.content)

        raw_tasks = parsed.get("tasks", [])

        # Normalize: LLM sometimes returns dicts instead of strings
        tasks = []
        for t in raw_tasks:
            if isinstance(t, dict):
                tasks.append(t.get("description", str(t)))
            else:
                tasks.append(str(t))

        console.print(f"[green]Plan created:[/green] {len(tasks)} tasks")
        for t in tasks:
            console.print(f"  [dim]•[/dim] {t}")

        first_agent = parsed.get("first_agent", "")
        roster_names = [a["name"] for a in state["agent_roster"] if a["name"] != "manager"]
        if first_agent not in roster_names:
            first_agent = roster_names[0] if roster_names else "manager"

        return {
            "task_queue": tasks,
            "status": "working",
            "current_agent": first_agent,       # ← go directly to first agent
            "messages": [self._log_message(state, f"Plan created: {tasks}")],
        }

    def _review(self, state: ProjectState, context: str) -> dict:
        console.print("\n[bold cyan]Manager:[/bold cyan] Reviewing progress...")

        # If there's human feedback and task queue is empty, replan
        feedback = state.get("human_feedback", "").strip()
        task_queue = state.get("task_queue", [])

        if feedback and not task_queue:
            console.print(f"[cyan]Manager: Human feedback detected, replanning...[/cyan]")
            # Clear feedback and replan
            new_plan = self._replan_from_feedback(state, feedback)
            return new_plan

        # Pass the roster explicitly so the LLM knows valid names
        roster_names = [
            a["name"] for a in state.get("agent_roster", [])
            if a["name"] != "manager"
        ]
        roster_str = ", ".join(roster_names)

        # Detect if we're stuck on the same task with the same agent
        messages_log = state.get("messages", [])
        task_queue = state.get("task_queue", [])
        current_task = task_queue[0] if task_queue else ""
        current = state.get("current_agent", "")

        # Count how many times this agent was assigned THIS specific task recently
        recent_assignments = [
            m for m in messages_log[-10:]
            if m.get("agent") == "manager"
            and current in m.get("content", "")
            and current_task[:30] in m.get("content", "")
        ]

        if len(recent_assignments) >= 3:
            console.print(f"[yellow]Loop detected on {current} + task, forcing skip.[/yellow]")
            completed = list(state.get("completed_tasks", []))
            if task_queue:
                task_queue = list(task_queue)
                skipped = task_queue.pop(0)
                completed.append(f"[SKIPPED] {skipped}")
            roster_names = [a["name"] for a in state.get("agent_roster", []) if a["name"] != "manager"]
            next_agent = roster_names[0] if roster_names else ""
            return {
                "task_queue": task_queue,
                "completed_tasks": completed,
                "current_agent": next_agent,
                "status": "working" if task_queue else "done",
                "messages": [self._log_message(state, f"Skipped stuck task, moving to {next_agent}")]
            }

        messages = [
            SystemMessage(content=MANAGER_REVIEW_PROMPT),
            HumanMessage(content=(
                f"{self._format_context(state)}\n\n"
                f"Available agents (use ONLY these names): {roster_str}"
            )),
        ]

        response = self.llm.invoke(messages)
        parsed = self._parse_json(response.content)

        decision = parsed.get("decision", "continue")
        next_agent = parsed.get("next_agent", "").strip()
        reason = parsed.get("reason", "")
        next_instruction = parsed.get("next_instruction", "")

        # Guard: if next_agent is not a valid roster name, pick the first pending
        if decision != "done" and next_agent not in roster_names:
            console.print(f"[yellow]Manager returned invalid agent '{next_agent}', defaulting to first available.[/yellow]")
            next_agent = roster_names[0] if roster_names else ""

        console.print(f"[green]Decision:[/green] {decision} — {reason}")

        if decision == "done":
            return {
                "status": "done",
                "current_agent": "",
                "messages": [self._log_message(state, f"Project marked done. Reason: {reason}")],
            }

        return {
            "status": "working",
            "current_agent": next_agent,
            "messages": [self._log_message(state, f"Routing to {next_agent}: {next_instruction}")]
        }

    def _replan_from_feedback(self, state: ProjectState, feedback: str) -> dict:
        roster_names = [
            a["name"] for a in state["agent_roster"]
            if a["name"] != "manager"
        ]
        roster_str = ", ".join(
            f"{a['name']} ({a['role']})" for a in state["agent_roster"]
            if a["name"] != "manager"
        )

        messages = [
            SystemMessage(content=MANAGER_PLANNING_PROMPT),
            HumanMessage(content=(
                f"{self._format_context(state)}\n\n"
                f"Available agents: {roster_str}\n\n"
                f"The project was previously completed. The user now wants changes.\n"
                f"Human feedback: {feedback}\n\n"
                f"Create a focused task plan to address this feedback only."
            )),
        ]

        response = self.llm.invoke(messages)
        parsed = self._parse_json(response.content)

        raw_tasks = parsed.get("tasks", [])
        tasks = []
        for t in raw_tasks:
            if isinstance(t, dict):
                tasks.append(t.get("description", str(t)))
            else:
                tasks.append(str(t))

        console.print(f"[green]Replan created:[/green] {len(tasks)} tasks for iteration {state['iteration']}")
        for t in tasks:
            console.print(f"  [dim]•[/dim] {t}")

        # Ask LLM which agent should handle the first task
        first_agent = roster_names[0]
        if parsed.get("first_agent") in roster_names:
            first_agent = parsed["first_agent"]

        return {
            "task_queue": tasks,
            "status": "working",
            "human_feedback": "",
            "current_agent": first_agent,        # route directly, skip review loop
            "messages": [self._log_message(state, f"Replanned for iteration {state['iteration']}: {tasks}")],
        }
    