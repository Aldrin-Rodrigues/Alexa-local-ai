# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Status

Under implementation, following `implementation.md`'s task list (gitignored — local tracking only, not in version control). The skill backend (`backend/app.py`) exists and runs; there's no test suite or lint config yet.

Read `architecture.md` in full before making changes — it is the single source of truth for the system design. Do not duplicate its content here; this file only adds context architecture.md doesn't cover (decisions, constraints, working conventions).

To run the backend: `./venv/bin/python backend/app.py` (listens on `localhost:3000`).

## What This Project Is

A private Alexa Custom Skill that turns an Echo Dot (3rd Gen) into a voice frontend for an LLM running locally on a MacBook. Flow: Echo Dot → Alexa Cloud (ASR/NLU/TTS) → Tailscale Funnel → Python skill backend (ASK SDK) on the Mac → Ollama (local LLM). Nothing is installed on the Echo Dot; all custom logic lives in the Mac-side backend.

Stack: **Python** (venv, 3.12) with the **ASK SDK** + Flask, **Tailscale Funnel** for tunneling, and **Ollama** as the local LLM server.

## Locked Design Decisions

These were deliberately decided and should not be silently reverted or "improved away":

- **Stateless v1.** No multi-turn/session memory. Deferred intentionally — don't add session attributes unless asked.
- **Signature verification is mandatory.** The skill backend must verify incoming requests are genuinely from Alexa (ASK SDK's built-in verifier, SignatureCertChainUrl + timestamp) before processing them. The Tailscale Funnel URL is public; this is the only access control on the endpoint. (Not yet implemented — currently disabled in `backend/app.py` for local testing; see Task 8.)
- **Tailscale Funnel, not a purchased domain.** No domain is owned and none should be purchased. Cloudflare Tunnel (quick tunnel mode) was tried first and rejected — its free/anonymous tunnels returned HTTP 530 for requests from outside the Mac's own network, so Alexa's servers couldn't reach it. Tailscale Funnel's free tier gives a stable hostname (fixed per-machine, doesn't change on restart) with reliable external routing — don't revert to Cloudflare Tunnel or introduce a URL-rotation script; the stability that script would have solved is no longer a problem.
- **Mac is not required to stay awake 24/7.** Don't add `caffeinate`/Energy Saver changes as a fix for reachability. Instead, unreachable Mac/LLM must degrade to a fallback `outputSpeech` response within Alexa's ~8s request timeout — never let a request hang.
- **LLM server is Ollama specifically** — not llama.cpp, not a hosted API. A hosted API would defeat the local-only premise of the project.
- **Skill stays in Alexa "Development" distribution stage** — never submit for certification/publication. This is what keeps it private to one Amazon developer account.

## Working Conventions

- Keep the design minimal — this is a single-user personal project, not a product. Avoid adding abstractions, config options, or extensibility points beyond what's described in architecture.md.
- If a change conflicts with a locked decision above, flag it explicitly rather than resolving it silently.