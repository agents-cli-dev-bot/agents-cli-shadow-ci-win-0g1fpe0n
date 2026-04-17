# Use Cases

Inspiration for what you can build with agents-cli. These examples show patterns that go beyond traditional automation: agents that reason, adapt, and collaborate. Not an exhaustive list, but a starting point for your own ideas.

---

## Research & Synthesis

Agents that investigate, analyze, and synthesize information across multiple sources.

### Technical Investigation Agent

Give it a question like "Why did latency spike in the payments service last month?" and let it investigate asynchronously. Reads logs, traces code changes, correlates with deployment history, searches past incidents, interviews relevant engineers via Slack. Produces a complete report with timeline, root cause analysis, and prevention recommendations.

### Competitive Analysis Agent

Tracks competitor products, documentation changes, job postings, GitHub activity, and conference talks over time. Builds a knowledge graph of their technical direction. Flags when they ship features you are planning, or when their public roadmap reveals strategic shifts.

---

## Adaptive & Learning Systems

Agents that improve their performance by learning from their own outputs and outcomes.

### Self-Tuning Support Agent

Starts with baseline responses. After each interaction, runs eval and identifies gaps in its knowledge. Drafts new eval cases, flags ambiguous documentation, requests clarification on policies. Over time, builds comprehensive coverage of real questions customers ask: not generic ones you would have guessed.

### Self-Improving Sales Agent

Handles technical sales calls and learns from outcomes. Analyzes which capability questions lead to closed deals versus stalls, which objections are real versus negotiating tactics. Refines its responses based on what actually worked. Flags high-quality leads and surfaces winning talking points to the sales team.

---

## Multi-Agent Collaboration

Multiple specialized agents working together via the A2A protocol to solve complex problems.

### Distributed Code Migration (A2A)

Large-scale framework migration across thousands of files. Deploy specialist agents: one analyzes data models, one handles API contracts, one updates tests, one validates migrations. They coordinate via A2A protocol, share findings about breaking changes, negotiate conflict resolution. Parallelizes work that would otherwise require sequential team effort.

### Incident Response Coordination

During outages, multiple agents collaborate in real-time. One bisects recent changes, another correlates error patterns across services, a third checks for similar past incidents, one more analyzes customer impact and drafts communications. Parallel investigation surfaces root cause faster than sequential troubleshooting.

---

## Ambient Intelligence

Scheduled agents that run in the background via Cloud Scheduler or Pub/Sub, monitoring and analyzing without manual triggers.

### Personalized Daily News Bot

A simple scheduled agent that runs every morning. You give it a static list of specific topics, RSS feeds, or companies you care about. It fetches the latest headlines, uses the LLM to filter out the noise and summarize the top 5 most important updates into bullet points, and sends you a clean, simple email or Slack message to start your day.

### Organizational Memory 

Runs nightly via Cloud Scheduler. Scans Slack, email, design docs, and meeting notes for decisions. Builds searchable index of "what was decided, when, why". When someone proposes "let's use Redis for sessions", surfaces the thread from six months ago where the team chose Postgres instead and explains why.

### Regression Pattern Detector 

Analyzes metrics, logs, and error rates every night. Learns which gradual degradations historically preceded outages. Detects when current patterns match pre-incident signatures: "API latency is creeping up the same way it did before the Q3 outage". Files preventive bugs before customers notice.

---

## Enterprise Knowledge (Gemini Enterprise)

Agents deployed in Gemini Enterprise with secure access to company data across Drive, Slack, email, and other systems.

### Institutional Memory Navigator

Deployed in Gemini Enterprise with permissioned access to Drive, Slack, email, Confluence. New engineer asks "How do I get production database access?" Agent provides both official documentation and actual practice: "Process says file a ticket, but ops team prefers Slack #db-access since the ticket system broke in March".

### Due Diligence Agent

M&A target has 500K lines of code to evaluate. Agent analyzes technical debt, identifies security vulnerabilities, checks license compliance, rates deployment complexity, estimates maintenance burden. Produces risk assessment with specific evidence: line numbers, dependency graphs, security findings with CVE references.

---

## Long-Running Autonomous Tasks

Agents that execute complex workflows over extended periods (days to months) with checkpointing and recovery.

### Security Audit Agent

Autonomously analyzes your entire codebase to verify compliance with GDPR, HIPAA, or SOC2 requirements. Maps data flows, traces sensitive data from ingestion through processing to storage and deletion. Identifies gaps like "User data in analytics logs persists beyond retention policy" and builds complete audit trail automatically.

### RFP Response Generator

Receives engineering proposal requests and assembles comprehensive responses asynchronously. Analyzes project scope, pulls relevant past project data, identifies team availability, estimates timeline and budget, drafts technical approach. Produces complete proposal package with risk assessment and resource allocation for review.

### Silicon Design Automation

Handles multi-day electronic design automation workflows. Runs synthesis, place-and-route, timing analysis, and verification tasks that span consecutive days. Monitors progress, checkpoints intermediate results, recovers from failures, produces final design files with complete provenance trail.

### Multi-Month Regulatory Workflow

Orchestrates pharmaceutical compliance workflows spanning four to six months. Manages document preparation, regulatory submission, approval tracking, and response cycles. Pauses at FDA review stages, resumes when feedback arrives, maintains full audit trail of all decisions and changes.

---

## What's Not Ready Yet

**Real-time voice/video**: Requires the Live API. Build manually using ADK's live agent guide.

**Non-Python agents**: Go, Java, and TypeScript support exists in ADK but not exposed through `agents-cli create`.

**Multi-cloud deployments**: Built for Google Cloud. Other cloud providers require custom infrastructure.

---

## Getting Started

Pick a pattern that solves a real problem for your team. Scaffold with `agents-cli create`, add domain-specific tools and data, run eval to validate behavior. The ambitious ones will need iteration: start simple and expand as you learn what works.
