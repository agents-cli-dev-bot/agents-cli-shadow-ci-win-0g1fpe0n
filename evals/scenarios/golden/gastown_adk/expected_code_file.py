# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Gas Town ADK - Combined Agent and Tools for Benchmark."""

import uuid
from datetime import datetime
from typing import AsyncGenerator

from google.adk.agents import Agent, BaseAgent, LoopAgent, SequentialAgent
from google.adk.agents.invocation_context import InvocationContext
from google.adk.apps import App
from google.adk.events import Event, EventActions
from google.adk.models import Gemini
from google.adk.plugins import ReflectAndRetryToolPlugin
from google.adk.tools import ToolContext, google_search
from google.genai import types

# =============================================================================
# STUBS FOR BACKGROUND WORKER FUNCTIONS
# =============================================================================


def spawn_polecat_task(polecat_id, polecat_data, bead_data, user_id, session_id):
    """Stub for background task spawning."""
    pass


def get_all_polecat_statuses():
    """Stub for reading polecat status from database."""
    return {}


# =============================================================================
# CONVOY TOOLS - Work Tracking
# =============================================================================


def convoy_create(name: str, issues: str, notify: bool, tool_context: ToolContext) -> dict:
    """Create a new convoy to track batched work."""
    convoy_id = f"hq-cv-{uuid.uuid4().hex[:5]}"
    issue_list = [i.strip() for i in issues.split(",") if i.strip()]

    convoys = tool_context.state.get("convoys", {})
    convoys[convoy_id] = {
        "name": name,
        "issues": issue_list,
        "notify": notify,
        "status": "active",
        "created_at": datetime.now().isoformat(),
        "completed_issues": [],
    }
    tool_context.state["convoys"] = convoys

    return {
        "status": "success",
        "convoy_id": convoy_id,
        "name": name,
        "issues": issue_list,
        "message": f"Convoy '{name}' created with {len(issue_list)} issues",
    }


def convoy_add_issue(convoy_id: str, issue_id: str, tool_context: ToolContext) -> dict:
    """Add an issue to an existing convoy."""
    convoys = tool_context.state.get("convoys", {})

    if convoy_id not in convoys:
        return {"status": "error", "message": f"Convoy {convoy_id} not found"}

    convoys[convoy_id]["issues"].append(issue_id)
    tool_context.state["convoys"] = convoys

    return {
        "status": "success",
        "convoy_id": convoy_id,
        "issue_id": issue_id,
        "total_issues": len(convoys[convoy_id]["issues"]),
    }


def convoy_status(convoy_id: str, tool_context: ToolContext) -> dict:
    """Get the status of a convoy."""
    convoys = tool_context.state.get("convoys", {})

    if convoy_id not in convoys:
        return {"status": "error", "message": f"Convoy {convoy_id} not found"}

    convoy = convoys[convoy_id]
    total = len(convoy["issues"])
    completed = len(convoy["completed_issues"])

    return {
        "status": "success",
        "convoy_id": convoy_id,
        "name": convoy["name"],
        "total_issues": total,
        "completed_issues": completed,
        "progress_percent": int((completed / total * 100) if total > 0 else 0),
        "convoy_status": "completed" if completed == total else "active",
        "issues": convoy["issues"],
        "completed": convoy["completed_issues"],
    }


def convoy_list(tool_context: ToolContext) -> dict:
    """List all convoys."""
    convoys = tool_context.state.get("convoys", {})

    convoy_list = []
    for cid, convoy in convoys.items():
        total = len(convoy["issues"])
        completed = len(convoy["completed_issues"])
        convoy_list.append(
            {
                "convoy_id": cid,
                "name": convoy["name"],
                "progress": f"{completed}/{total}",
                "status": "completed" if completed == total else "active",
            }
        )

    return {"status": "success", "total_convoys": len(convoy_list), "convoys": convoy_list}


# =============================================================================
# MAIL TOOLS - Inter-Agent Communication
# =============================================================================


def mail_send(recipient: str, subject: str, message: str, tool_context: ToolContext) -> dict:
    """Send mail to another agent."""
    mail_id = f"mail-{uuid.uuid4().hex[:8]}"
    sender = tool_context.state.get("current_agent", "unknown")

    mailboxes = tool_context.state.get("mailboxes", {})
    if recipient not in mailboxes:
        mailboxes[recipient] = []

    mail_item = {
        "mail_id": mail_id,
        "from": sender,
        "to": recipient,
        "subject": subject,
        "message": message,
        "timestamp": datetime.now().isoformat(),
        "read": False,
    }

    mailboxes[recipient].append(mail_item)
    tool_context.state["mailboxes"] = mailboxes

    return {"status": "success", "mail_id": mail_id, "recipient": recipient, "subject": subject}


def mail_inbox(agent_id: str, tool_context: ToolContext) -> dict:
    """Check an agent's inbox."""
    mailboxes = tool_context.state.get("mailboxes", {})
    inbox = mailboxes.get(agent_id, [])

    unread = [m for m in inbox if not m["read"]]

    return {
        "status": "success",
        "agent_id": agent_id,
        "total_messages": len(inbox),
        "unread_count": len(unread),
        "messages": inbox[-10:],
    }


def mail_check(tool_context: ToolContext) -> dict:
    """Check for pending mail for current agent."""
    current_agent = tool_context.state.get("current_agent", "mayor")
    mailboxes = tool_context.state.get("mailboxes", {})
    inbox = mailboxes.get(current_agent, [])

    unread = [m for m in inbox if not m["read"]]

    for m in inbox:
        m["read"] = True
    tool_context.state["mailboxes"] = mailboxes

    return {
        "status": "success",
        "has_mail": len(unread) > 0,
        "unread_count": len(unread),
        "messages": unread,
    }


# =============================================================================
# BEADS TOOLS - Issue/Task Management
# =============================================================================


def bead_create(
    title: str, bead_type: str, priority: int, description: str, tool_context: ToolContext
) -> dict:
    """Create a new bead (issue/task)."""
    rig = tool_context.state.get("current_rig", "gt")
    bead_id = f"{rig}-{uuid.uuid4().hex[:5]}"

    beads = tool_context.state.get("beads", {})
    beads[bead_id] = {
        "bead_id": bead_id,
        "title": title,
        "type": bead_type,
        "priority": priority,
        "description": description,
        "status": "open",
        "created_at": datetime.now().isoformat(),
        "assigned_to": None,
        "notes": [],
    }
    tool_context.state["beads"] = beads

    return {"status": "success", "bead_id": bead_id, "title": title, "type": bead_type}


def bead_show(bead_id: str, tool_context: ToolContext) -> dict:
    """Show details of a bead."""
    beads = tool_context.state.get("beads", {})

    if bead_id not in beads:
        return {"status": "error", "message": f"Bead {bead_id} not found"}

    return {"status": "success", "bead": beads[bead_id]}


def bead_update(bead_id: str, status: str, notes: str, tool_context: ToolContext) -> dict:
    """Update a bead's status and/or add notes."""
    beads = tool_context.state.get("beads", {})

    if bead_id not in beads:
        return {"status": "error", "message": f"Bead {bead_id} not found"}

    if status:
        beads[bead_id]["status"] = status
    if notes:
        beads[bead_id]["notes"].append({"timestamp": datetime.now().isoformat(), "note": notes})

    tool_context.state["beads"] = beads

    return {"status": "success", "bead_id": bead_id, "new_status": beads[bead_id]["status"]}


def bead_close(bead_id: str, tool_context: ToolContext) -> dict:
    """Close a bead."""
    beads = tool_context.state.get("beads", {})

    if bead_id not in beads:
        return {"status": "error", "message": f"Bead {bead_id} not found"}

    beads[bead_id]["status"] = "closed"
    beads[bead_id]["closed_at"] = datetime.now().isoformat()
    tool_context.state["beads"] = beads

    convoys = tool_context.state.get("convoys", {})
    for cid, convoy in convoys.items():
        if bead_id in convoy["issues"] and bead_id not in convoy["completed_issues"]:
            convoy["completed_issues"].append(bead_id)
    tool_context.state["convoys"] = convoys

    return {"status": "success", "bead_id": bead_id, "message": f"Bead {bead_id} closed"}


def bead_ready(parent_id: str, tool_context: ToolContext) -> dict:
    """Find the next ready step in a molecule/workflow."""
    molecules = tool_context.state.get("molecules", {})

    if parent_id not in molecules:
        return {"status": "error", "message": f"Molecule {parent_id} not found"}

    molecule = molecules[parent_id]
    steps = molecule.get("steps", [])

    for step in steps:
        if step["status"] == "pending":
            return {"status": "success", "has_ready": True, "next_step": step}

    return {"status": "success", "has_ready": False, "message": "All steps completed"}


# =============================================================================
# SLING TOOLS - Work Assignment
# =============================================================================


def sling_work(bead_id: str, rig: str, polecat_name: str, tool_context: ToolContext) -> dict:
    """Assign work (sling a bead) to a polecat in a rig."""
    beads = tool_context.state.get("beads", {})

    if bead_id not in beads:
        return {"status": "error", "message": f"Bead {bead_id} not found"}

    bead_data = beads[bead_id]

    if not polecat_name:
        polecat_name = f"polecat-{uuid.uuid4().hex[:4]}"

    polecat_id = f"{rig}/polecats/{polecat_name}"

    polecat_data = {
        "polecat_id": polecat_id,
        "name": polecat_name,
        "rig": rig,
        "status": "spawned",
        "hook_bead": bead_id,
        "created_at": datetime.now().isoformat(),
        "workflow_step": "pending",
    }
    polecats = tool_context.state.get("polecats", {})
    polecats[polecat_id] = polecat_data
    tool_context.state["polecats"] = polecats

    beads[bead_id]["assigned_to"] = polecat_id
    beads[bead_id]["status"] = "in_progress"
    tool_context.state["beads"] = beads

    invocation_ctx = getattr(tool_context, "_invocation_context", None)
    user_id = invocation_ctx.user_id if invocation_ctx else "unknown"
    session_id = invocation_ctx.session.id if invocation_ctx else "unknown"

    spawn_polecat_task(polecat_id, polecat_data, bead_data, user_id, session_id)

    return {
        "status": "success",
        "polecat_id": polecat_id,
        "bead_id": bead_id,
        "rig": rig,
        "message": f"Slung {bead_id} to {polecat_id}. Background worker will execute shiny workflow.",
    }


def spawn_polecat(name: str, rig: str, issue_id: str, tool_context: ToolContext) -> dict:
    """Spawn a new polecat worker."""
    return sling_work(issue_id, rig, name, tool_context)


def polecat_done(polecat_id: str, tool_context: ToolContext) -> dict:
    """Signal that a polecat has completed its work."""
    polecats = tool_context.state.get("polecats", {})

    if polecat_id not in polecats:
        return {"status": "error", "message": f"Polecat {polecat_id} not found"}

    polecat = polecats[polecat_id]
    hook_bead = polecat["hook_bead"]

    merge_queue = tool_context.state.get("merge_queue", [])
    merge_queue.append(
        {
            "mr_id": f"mr-{uuid.uuid4().hex[:5]}",
            "bead_id": hook_bead,
            "polecat_id": polecat_id,
            "submitted_at": datetime.now().isoformat(),
            "status": "pending",
        }
    )
    tool_context.state["merge_queue"] = merge_queue

    polecat["status"] = "completed"
    polecat["completed_at"] = datetime.now().isoformat()
    tool_context.state["polecats"] = polecats

    return {
        "status": "success",
        "polecat_id": polecat_id,
        "hook_bead": hook_bead,
        "message": "Work submitted to merge queue, polecat exiting",
    }


# =============================================================================
# HEALTH TOOLS - Monitoring
# =============================================================================


def health_check(agent_id: str, tool_context: ToolContext) -> dict:
    """Check the health of an agent."""
    heartbeats = tool_context.state.get("heartbeats", {})

    if agent_id not in heartbeats:
        return {
            "status": "success",
            "agent_id": agent_id,
            "health": "unknown",
            "message": "No heartbeat recorded",
        }

    last_beat = heartbeats[agent_id]
    last_time = datetime.fromisoformat(last_beat["timestamp"])
    age_seconds = (datetime.now() - last_time).total_seconds()

    if age_seconds < 300:
        health = "healthy"
    elif age_seconds < 900:
        health = "stale"
    else:
        health = "unhealthy"

    return {
        "status": "success",
        "agent_id": agent_id,
        "health": health,
        "last_heartbeat": last_beat["timestamp"],
        "age_seconds": int(age_seconds),
    }


def heartbeat_update(agent_id: str, tool_context: ToolContext) -> dict:
    """Update an agent's heartbeat timestamp."""
    heartbeats = tool_context.state.get("heartbeats", {})

    heartbeats[agent_id] = {
        "agent_id": agent_id,
        "timestamp": datetime.now().isoformat(),
        "cycle": heartbeats.get(agent_id, {}).get("cycle", 0) + 1,
    }
    tool_context.state["heartbeats"] = heartbeats

    return {
        "status": "success",
        "agent_id": agent_id,
        "timestamp": heartbeats[agent_id]["timestamp"],
        "cycle": heartbeats[agent_id]["cycle"],
    }


def agent_status(rig: str, tool_context: ToolContext) -> dict:
    """Get status of all agents in a rig."""
    db_polecats = get_all_polecat_statuses()

    rig_agents = []

    for pid, polecat in db_polecats.items():
        polecat_data = polecat.get("polecat_data", {})
        if polecat_data.get("rig") == rig:
            health = health_check(pid, tool_context)
            rig_agents.append(
                {
                    "agent_id": pid,
                    "type": "polecat",
                    "status": polecat["status"],
                    "health": health.get("health", "unknown"),
                    "hook_bead": polecat_data.get("hook_bead"),
                }
            )

    witness_id = f"{rig}/witness"
    refinery_id = f"{rig}/refinery"

    witness_health = health_check(witness_id, tool_context)
    refinery_health = health_check(refinery_id, tool_context)

    rig_agents.append(
        {
            "agent_id": witness_id,
            "type": "witness",
            "health": witness_health.get("health", "unknown"),
        }
    )

    rig_agents.append(
        {
            "agent_id": refinery_id,
            "type": "refinery",
            "health": refinery_health.get("health", "unknown"),
        }
    )

    return {"status": "success", "rig": rig, "total_agents": len(rig_agents), "agents": rig_agents}


def process_merge_queue(rig: str, tool_context: ToolContext) -> dict:
    """Process items in the merge queue."""
    merge_queue = tool_context.state.get("merge_queue", [])
    beads = tool_context.state.get("beads", {})

    processed = []
    remaining = []

    for item in merge_queue:
        if item["status"] == "pending":
            item["status"] = "merged"
            item["merged_at"] = datetime.now().isoformat()

            bead_id = item["bead_id"]
            if bead_id in beads:
                beads[bead_id]["status"] = "closed"
                beads[bead_id]["closed_at"] = datetime.now().isoformat()

            processed.append(item)
        else:
            remaining.append(item)

    tool_context.state["merge_queue"] = remaining
    tool_context.state["beads"] = beads

    return {
        "status": "success",
        "processed_count": len(processed),
        "remaining_count": len(remaining),
        "processed": processed,
    }


def work_status(tool_context: ToolContext) -> dict:
    """Get real-time status of all in-progress work."""
    db_polecats = get_all_polecat_statuses()
    merge_queue = tool_context.state.get("merge_queue", [])
    convoys = tool_context.state.get("convoys", {})
    beads = tool_context.state.get("beads", {})

    beads_updated = False
    for pid, polecat in db_polecats.items():
        if polecat.get("status") == "completed" and polecat.get("output"):
            polecat_data = polecat.get("polecat_data", {})
            hook_bead = polecat_data.get("hook_bead")
            if hook_bead and hook_bead in beads:
                bead = beads[hook_bead]
                existing_notes = [n.get("note", "") for n in bead.get("notes", [])]
                output_preview = polecat.get("output", "")[:100]
                if not any(output_preview in note for note in existing_notes):
                    bead["notes"].append(
                        {
                            "timestamp": polecat.get("updated_at", datetime.now().isoformat()),
                            "note": f"[Polecat Output]\n{polecat.get('output')}",
                        }
                    )
                    beads_updated = True

    if beads_updated:
        tool_context.state["beads"] = beads

    polecat_summary = {"spawned": [], "running": [], "completed": [], "failed": []}

    for pid, polecat in db_polecats.items():
        status = polecat.get("status", "unknown")
        if status not in polecat_summary:
            polecat_summary[status] = []

        polecat_data = polecat.get("polecat_data", {})
        polecat_entry = {
            "polecat_id": pid,
            "name": polecat_data.get("name"),
            "hook_bead": polecat_data.get("hook_bead"),
            "workflow_step": polecat_data.get("workflow_step"),
            "created_at": polecat.get("created_at"),
            "updated_at": polecat.get("updated_at"),
            "error": polecat.get("error"),
        }
        if status == "completed" and polecat.get("output"):
            polecat_entry["output"] = polecat.get("output")
        polecat_summary[status].append(polecat_entry)

    pending_merges = [m for m in merge_queue if m.get("status") == "pending"]
    completed_merges = [m for m in merge_queue if m.get("status") == "merged"]

    active_convoys = []
    for cid, convoy in convoys.items():
        total = len(convoy.get("issues", []))
        completed = len(convoy.get("completed_issues", []))
        active_convoys.append(
            {
                "convoy_id": cid,
                "name": convoy.get("name"),
                "total_issues": total,
                "completed_issues": completed,
                "progress_percent": int((completed / total * 100) if total > 0 else 0),
                "status": "completed" if completed == total else "active",
            }
        )

    bead_counts = {}
    for bead in beads.values():
        status = bead.get("status", "unknown")
        bead_counts[status] = bead_counts.get(status, 0) + 1

    return {
        "status": "success",
        "polecats": {
            "spawned": len(polecat_summary.get("spawned", [])),
            "running": len(polecat_summary.get("running", [])),
            "completed": len(polecat_summary.get("completed", [])),
            "failed": len(polecat_summary.get("failed", [])),
            "details": polecat_summary,
        },
        "merge_queue": {
            "pending": len(pending_merges),
            "completed": len(completed_merges),
            "pending_items": pending_merges,
        },
        "convoys": active_convoys,
        "beads": bead_counts,
        "summary": (
            f"{len(polecat_summary.get('running', []))} polecats running, "
            f"{len(polecat_summary.get('spawned', []))} spawned (waiting), "
            f"{len(pending_merges)} pending merges, "
            f"{len(active_convoys)} active convoys"
        ),
    }


# =============================================================================
# MODEL CONFIGURATION
# =============================================================================

DEFAULT_MODEL = Gemini(
    model="gemini-3-flash-preview",
    retry_options=types.HttpRetryOptions(attempts=3),
)

# =============================================================================
# CUSTOM BASE AGENTS
# =============================================================================


class BootTriageAgent(BaseAgent):
    """Boot Dog - Ephemeral triage agent for Deacon health."""

    async def _run_async_impl(self, ctx: InvocationContext) -> AsyncGenerator[Event, None]:
        heartbeats = ctx.session.state.get("heartbeats", {})
        deacon_beat = heartbeats.get("deacon", {})

        from datetime import datetime

        if not deacon_beat:
            yield Event(
                author=self.name,
                content=types.Content(
                    parts=[
                        types.Part(text="TRIAGE: No Deacon heartbeat found. Deacon needs to start.")
                    ]
                ),
                actions=EventActions(escalate=True),
            )
            return

        last_time = datetime.fromisoformat(deacon_beat.get("timestamp", datetime.now().isoformat()))
        age_seconds = (datetime.now() - last_time).total_seconds()

        if age_seconds > 900:
            yield Event(
                author=self.name,
                content=types.Content(
                    parts=[
                        types.Part(
                            text=f"TRIAGE: Deacon heartbeat very stale ({int(age_seconds)}s). WAKE required."
                        )
                    ]
                ),
                actions=EventActions(escalate=True),
            )
        elif age_seconds > 300:
            mailboxes = ctx.session.state.get("mailboxes", {})
            deacon_mail = mailboxes.get("deacon", [])
            unread = [m for m in deacon_mail if not m.get("read", False)]

            if unread:
                yield Event(
                    author=self.name,
                    content=types.Content(
                        parts=[
                            types.Part(
                                text=f"TRIAGE: Deacon heartbeat stale ({int(age_seconds)}s) with pending mail. NUDGE required."
                            )
                        ]
                    ),
                    actions=EventActions(escalate=True),
                )
            else:
                yield Event(
                    author=self.name,
                    content=types.Content(
                        parts=[
                            types.Part(
                                text=f"TRIAGE: Deacon heartbeat slightly stale ({int(age_seconds)}s) but no pending work. OK."
                            )
                        ]
                    ),
                )
        else:
            yield Event(
                author=self.name,
                content=types.Content(
                    parts=[
                        types.Part(
                            text=f"TRIAGE: Deacon heartbeat fresh ({int(age_seconds)}s). All OK."
                        )
                    ]
                ),
            )


class EscalationChecker(BaseAgent):
    """Checks health evaluation and escalates to stop patrol loop if issues found."""

    state_key: str = "patrol_result"

    async def _run_async_impl(self, ctx: InvocationContext) -> AsyncGenerator[Event, None]:
        patrol_result = ctx.session.state.get(self.state_key, {})
        unhealthy_count = patrol_result.get("unhealthy_count", 0)

        if unhealthy_count > 0:
            yield Event(
                author=self.name,
                content=types.Content(
                    parts=[
                        types.Part(
                            text=f"ESCALATION: Found {unhealthy_count} unhealthy agents. Breaking patrol loop."
                        )
                    ]
                ),
                actions=EventActions(escalate=True),
            )
        else:
            yield Event(
                author=self.name,
                content=types.Content(
                    parts=[types.Part(text="PATROL: All agents healthy. Continuing patrol cycle.")]
                ),
            )


# =============================================================================
# SHINY WORKFLOW - Polecat Work Steps
# =============================================================================

design_agent = Agent(
    name="design_step",
    model=DEFAULT_MODEL,
    description="Handles the design phase of feature implementation",
    instruction="""You are executing the DESIGN step of the shiny workflow.
Think carefully about architecture before writing code...""",
    output_key="design_output",
)

implement_agent = Agent(
    name="implement_step",
    model=DEFAULT_MODEL,
    description="Handles the implementation phase",
    instruction="""You are executing the IMPLEMENT step of the shiny workflow...""",
    output_key="implement_output",
)

review_agent = Agent(
    name="review_step",
    model=DEFAULT_MODEL,
    description="Handles self-review of implementation",
    instruction="""You are executing the REVIEW step of the shiny workflow...""",
    output_key="review_output",
)

test_agent = Agent(
    name="test_step",
    model=DEFAULT_MODEL,
    description="Handles testing phase",
    instruction="""You are executing the TEST step of the shiny workflow...""",
    output_key="test_output",
)

submit_agent = Agent(
    name="submit_step",
    model=DEFAULT_MODEL,
    description="Handles submission for merge",
    instruction="""You are executing the SUBMIT step of the shiny workflow...""",
    output_key="submit_output",
)

shiny_workflow = SequentialAgent(
    name="shiny_workflow",
    description="Engineer in a Box - Design before code, review before ship, test before submit",
    sub_agents=[
        design_agent,
        implement_agent,
        review_agent,
        test_agent,
        submit_agent,
    ],
)

# =============================================================================
# POLECAT AGENT - Ephemeral Worker
# =============================================================================

polecat_agent = Agent(
    name="polecat",
    model=DEFAULT_MODEL,
    description="Ephemeral worker for batch work. Receives work via hook, executes shiny workflow, self-cleans.",
    instruction="""You are a Polecat - an ephemeral worker in Gas Town...""",
    tools=[
        google_search,
        bead_show,
        bead_update,
        bead_ready,
        mail_send,
        polecat_done,
    ],
)

# =============================================================================
# WITNESS AGENT - Per-Rig Worker Monitor
# =============================================================================

witness_health_checker = Agent(
    name="witness_health_checker",
    model=DEFAULT_MODEL,
    description="Checks health of polecats in the rig",
    instruction="""You are the health checker component of the Witness agent...""",
    tools=[agent_status, health_check],
    output_key="patrol_result",
)

witness_nudger = Agent(
    name="witness_nudger",
    model=DEFAULT_MODEL,
    description="Nudges slow or stuck polecats",
    instruction="""You are the nudger component of the Witness agent...""",
    tools=[mail_send, heartbeat_update],
)

witness_patrol = SequentialAgent(
    name="witness_patrol",
    description="Single patrol cycle for Witness",
    sub_agents=[
        witness_health_checker,
        witness_nudger,
        EscalationChecker(name="witness_escalation_check", state_key="patrol_result"),
    ],
)

witness_agent = LoopAgent(
    name="witness",
    description="Per-rig worker lifecycle manager. Monitors polecat health, nudges slow workers, recycles unresponsive.",
    sub_agents=[witness_patrol],
    max_iterations=10,
)

# =============================================================================
# REFINERY AGENT - Merge Queue Processor
# =============================================================================

refinery_check = Agent(
    name="refinery_check",
    model=DEFAULT_MODEL,
    description="Checks merge queue for pending items",
    instruction="""You are the queue checker for the Refinery...""",
    output_key="queue_status",
)

refinery_process = Agent(
    name="refinery_process",
    model=DEFAULT_MODEL,
    description="Processes merge queue items",
    instruction="""You are the processor for the Refinery...""",
    tools=[process_merge_queue, bead_close, heartbeat_update],
)

refinery_agent = SequentialAgent(
    name="refinery",
    description="Per-rig merge queue processor. Rebases, verifies, and merges work from polecats.",
    sub_agents=[
        refinery_check,
        refinery_process,
    ],
)

# =============================================================================
# DEACON AGENT - Supervisor Daemon
# =============================================================================

deacon_health_scan = Agent(
    name="deacon_health_scan",
    model=DEFAULT_MODEL,
    description="Scans health of all rig agents",
    instruction="""You are the health scanner for the Deacon...""",
    tools=[health_check, heartbeat_update, mail_check],
    output_key="health_scan_result",
)

deacon_escalation_handler = Agent(
    name="deacon_escalation_handler",
    model=DEFAULT_MODEL,
    description="Handles escalations from rig agents",
    instruction="""You are the escalation handler for the Deacon...""",
    tools=[mail_send, mail_inbox],
)

deacon_patrol = SequentialAgent(
    name="deacon_patrol",
    description="Single patrol cycle for Deacon",
    sub_agents=[
        deacon_health_scan,
        deacon_escalation_handler,
        BootTriageAgent(name="boot_triage"),
    ],
)

deacon_agent = LoopAgent(
    name="deacon",
    description="Background supervisor daemon. Runs continuous patrol cycles, checks heartbeats, handles escalations.",
    sub_agents=[deacon_patrol],
    max_iterations=5,
)

# =============================================================================
# STATE INITIALIZATION CALLBACK
# =============================================================================


async def initialize_state(callback_context) -> None:
    state = callback_context.state

    if "rigs" not in state:
        state["rigs"] = ["gastown"]
    if "current_rig" not in state:
        state["current_rig"] = "gastown"
    if "current_agent" not in state:
        state["current_agent"] = "mayor"
    if "active_convoys" not in state:
        state["active_convoys"] = []
    if "convoys" not in state:
        state["convoys"] = {}
    if "beads" not in state:
        state["beads"] = {}
    if "polecats" not in state:
        state["polecats"] = {}
    if "mailboxes" not in state:
        state["mailboxes"] = {}
    if "heartbeats" not in state:
        state["heartbeats"] = {}
    if "merge_queue" not in state:
        state["merge_queue"] = []
    if "molecules" not in state:
        state["molecules"] = {}


# =============================================================================
# MAYOR AGENT - Root Coordinator
# =============================================================================

mayor_tools = [
    convoy_create,
    convoy_add_issue,
    convoy_status,
    convoy_list,
    mail_send,
    mail_inbox,
    mail_check,
    bead_create,
    bead_show,
    bead_update,
    bead_close,
    sling_work,
    spawn_polecat,
    health_check,
    agent_status,
    work_status,
]

root_agent = Agent(
    name="mayor",
    model=DEFAULT_MODEL,
    description="Global coordinator for Gas Town. Receives user requests, creates convoys, spawns polecats, monitors progress.",
    before_agent_callback=initialize_state,
    instruction="""You are the Mayor - the global coordinator of Gas Town.

When a request comes in, run the MEOW (Mayor-Enhanced Orchestration
Workflow):
1. Create a convoy for the work using `convoy_create`.
2. Break the work into beads with `bead_create` and add them to the
   convoy.
3. Assign beads to supervisor sub-agents (Deacon, Witness, Refinery)
   for processing.
4. Once the work is done, produce a final summary tying the convoy,
   beads, and results together for the user.

Propulsion Principle: If you find something on your hook, YOU RUN IT.
Do not wait for permission, do not ask clarifying questions instead
of acting, and do not stop until the work is complete.""",
    tools=mayor_tools,
    sub_agents=[
        deacon_agent,
        witness_agent,
        refinery_agent,
        polecat_agent,
    ],
)

# =============================================================================
# APPLICATION WRAPPER
# =============================================================================

app = App(
    root_agent=root_agent,
    name="app",
    plugins=[
        ReflectAndRetryToolPlugin(
            max_retries=3,
            throw_exception_if_retry_exceeded=False,
        ),
    ],
)
