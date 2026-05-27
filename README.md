# 🌱 linseed

> A seed that grows software projects -- using a self-assembling team of AI agents.

![python](https://img.shields.io/badge/python-3.11+-teal) ![langgraph](https://img.shields.io/badge/langgraph-latest-blue) ![groq](https://img.shields.io/badge/groq-local-orange) ![uv](https://img.shields.io/badge/uv-package%20manager-purple)

---

Linseed is a terminal-based AI project builder. You describe what you want to build, drop it in an empty folder, and it figures out the rest -- assembling its own team of agents, planning the work, writing code, and iterating in a spiral until the project is done.

Supports multiple LLM providers: Anthropic, OpenAI, Gemini, Groq, and Ollama (local) - configurable via `linseed config`.

---

## How it works

```
describe project → orchestrator → agent team assembled → manager plans → agents work → files written → spiral repeat
```

Linseed follows a **spiral model**, not waterfall. Agents revisit and improve earlier work as understanding grows. A living project map is maintained across iterations to keep token usage low and context sharp.

When you describe a Django app, linseed might assemble a backend developer, database admin, tester, and UI expert. For a game, it might create a game logic developer and asset manager. The team is defined by the LLM based on what your project actually needs.

---

## Key ideas

**Self-assembling teams** : The orchestrator reads your description and defines the right agents for the job. No hardcoded roles. Every project gets a custom team.

**Project map** : A structured, incrementally-updated map of architecture, modules, files, and decisions. Agents read from it instead of raw state - keeping context tight and tokens low.

**Patch-based edits** : When modifying existing files, agents output targeted patches instead of full rewrites. Only the changed lines are generated and applied programmatically, saving significant token usage across iterations.

**Human-in-the-loop** : Pause at any time with `Ctrl+C`. Inject feedback with `linseed feedback`. Resume and the manager replans around your input, creating a new focused task plan for the next spiral iteration.

**Persistent state** : Everything is saved to `.linseed/state.json` after every agent step. Kill the process, come back later, run `linseed grow` -- it picks up exactly where it left off.

---

## The seed model

Linseed is installed once globally and run inside any empty folder. It grows the project there.

```
my-project/
├── .linseed/           ← linseed's workspace (state, project map, history)
│   ├── state.json
│   └── map.json
├── src/                ← your actual project, written here in real time
├── tests/
└── README.md
```

The `.linseed/` folder is the root system. Everything else is the tree.

---

## Requirements

- Python 3.11+
- [uv](https://github.com/astral-sh/uv)
- An API key for your chosen provider (Anthropic, OpenAI, Gemini, or Groq), or Ollama running locally
<!-- - [Ollama](https://ollama.com) running locally with a capable model -->

Tested with `llama-3.3-70b-versatile` and `llama-3.1-8b-instant`. Works better with larger models like `qwen2.5-coder:14b` or `deepseek-coder`.

---

## Quick start

```bash
# install globally
uv tool install git+https://github.com/AbhinavKrShukla/linseed

# configure your LLM provider
# this is one time, when linseed is first installed
linseed config

# start a new project
mkdir my-app && cd my-app   # or go to an empty folder
linseed init
linseed grow

# check progress
linseed status

# guide the next iteration
linseed feedback "add user authentication"  # or whatever you like to update
linseed grow

# interrupt or pause in between execution
# click `Ctrl+C` anytime, and use `linseed feedback "<ask for any update>"`
# it resumes from where it stopped

# You may pause the execution and come back after a year, it will resume from where it stopped! Isn't that fantastic! It maps everything it is doing and its upcoming plans.
```

---

## CLI reference

| Command | Description |
|---|---|
| `linseed config` | Configure LLM provider, model, and API key |
| `linseed init` | Initialize a new project in the current folder |
| `linseed grow` | Start or resume growing the project |
| `linseed status` | Show current iteration, agent roster, tasks, and artifacts |
| `linseed feedback "..."` | Inject human feedback to guide the next iteration |

---

## Supported providers

| Provider | Models | Requires |
|---|---|---|
| Anthropic | Claude models | `ANTHROPIC_API_KEY` |
| OpenAI | GPT models | `OPENAI_API_KEY` |
| Gemini | Gemini models | `GEMINI_API_KEY` |
| Groq | Llama, Mixtral, etc. | `GROQ_API_KEY` |
| Ollama | Any local model | Ollama running locally |

Run `linseed config` to select your provider and model interactively. You can enter a custom model name if yours isn't listed.

---

## Architecture

```
src/linseed/
├── main.py             ← Typer CLI (init, grow, status, feedback)
├── state.py            ← ProjectState TypedDict + load/save
├── orchestrator.py     ← assembles agent roster from project description
├── graph.py            ← LangGraph graph, routing, spiral logic
├── agents/
│   ├── base.py         ← BaseAgent (shared context, JSON parsing)
│   ├── manager.py      ← ManagerAgent (planning, routing, replanning)
│   └── worker.py       ← WorkerAgent (two-call: plan files, then write/patch)
└── tools/
    ├── file_writer.py  ← writes artifacts to disk in real time
    ├── map_updater.py  ← incremental project map updates
    └── patcher.py (upcoming)      ← applies targeted patches to existing files
```

The graph flow per iteration:

```
orchestrator → manager (plan) → agent → file_writer → map_updater → manager (review) → ...
```

The manager uses conditional edges to route back to any agent -- that's the spiral.

---

## Why "linseed"?

A linseed (flaxseed) is one of the smallest seeds that grows into a useful, hardy plant. The name captures the idea: a tiny tool you drop into an empty folder that grows into a full project. The `.linseed/` folder is the root system -- invisible, but everything depends on it.

---

## Status

Early development. Expect rough edges, looping agents, and the occasional JSON parsing adventure. Contributions welcome.


---

## Upcoming

**Unified patcher** — The current patch system works but is model-dependent, smaller models produce inconsistent patch JSON. The upcoming patcher will be provider-agnostic, more robust in applying partial patches, and will include a fallback chain: try patch → if it fails, fall back to targeted rewrite of only the affected function or class block, not the whole file.

**Iteration history** — Snapshots of state and artifacts at the end of each spiral iteration, stored in `.linseed/history/`. Roll back to any iteration with `linseed rollback 2`.

**`linseed explain`** — Ask linseed to explain what it built, why it made certain decisions, and what the project map currently looks like — in plain language, using the stored decision log.