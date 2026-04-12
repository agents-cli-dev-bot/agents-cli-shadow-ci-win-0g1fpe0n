---
hide:
  - navigation
  - toc
---

<style>
  .md-typeset h1 { display: none; }
  .md-content__inner { padding-top: 0; padding-bottom: 0; margin-bottom: 0; }
  .md-content { padding-bottom: 0; }
</style>

# agents-cli

<div class="home-hero">
  <p class="headline"><strong>Skills and CLI</strong><br><span class="headline-sub">for building agents on Google Cloud</span></p>
  <p class="subheadline">Turn your favorite coding assistant into an expert at building and deploying agents.</p>
  <div class="works-with">
    <p class="works-with-text">Works with your coding agent</p>
    <div class="works-with-logos">
      <a href="https://github.com/google-gemini/gemini-cli" title="Gemini CLI"><img src="assets/logos/gemini.png" alt="Gemini CLI"></a>
      <a href="https://docs.anthropic.com/en/docs/claude-code" title="Claude Code"><img src="assets/logos/claude.png" alt="Claude Code"></a>
      <a href="https://github.com/openai/codex" title="Codex"><img src="assets/logos/openai.svg" alt="Codex"></a>
      <a href="https://antigravity.google/" title="Antigravity"><img src="assets/logos/antigravity.png" alt="Antigravity"></a>
      <span class="works-with-more">& more</span>
    </div>
  </div>
</div>

<div class="home-persona">
  <div class="segmented-toggle">
    <div class="segmented-toggle-inner">
      <span class="active" data-persona="agent">I'm an Agent</span>
      <span data-persona="human">I'm a Human</span>
    </div>
  </div>

  <div id="panel-agent" class="persona-panel active">
    <div class="panel-main">
      <h3>Quick start</h3>
      <ol class="steps">
        <li>Install the CLI and skills:
          <span class="cmd-block">uvx google-agents-cli setup</span>
        </li>
        <li>Activate the workflow skill:
          <span class="cmd-block">/google-agents-cli-workflow</span>
        </li>
        <li>Follow the skill — it covers scaffolding, building, evaluating, deploying, and all the rules</li>
      </ol>
      <p class="panel-note">If skills are not available, <a href="https://raw.githubusercontent.com/google/agents-cli/main/skills/google-agents-cli-workflow/SKILL.md">read the raw skill file instead</a>.</p>
    </div>
  </div>

  <div id="panel-human" class="persona-panel">
    <div class="panel-main">
      <h3>Get started in 3 steps</h3>
      <ol class="steps">
        <li>Install:
          <span class="cmd-block">uvx google-agents-cli setup</span>
        </li>
        <li>Open your coding agent (Gemini CLI, Claude Code, Codex, or any other)</li>
        <li>Ask it to build something — e.g. <em>"Build a support agent that answers questions from our docs"</em></li>
      </ol>
    </div>
    <div class="panel-links">
      <a href="guide/getting-started/">Quick Start Guide &rarr;</a>
      <a href="guide/quickstart-tutorial/">Build Your First Agent &rarr;</a>
      <a href="guide/deployment/">Deployment Guide &rarr;</a>
    </div>
  </div>
</div>

<div class="home-demo">
  <div class="terminal-window">
    <div class="terminal-bar">
      <div class="terminal-dots"><span></span><span></span><span></span></div>
    </div>
    <img src="assets/agents-cli-demo.gif" alt="agents-cli demo" loading="lazy">
  </div>
</div>
