# Voice-to-LLM Assistant — Architecture

A private Alexa Custom Skill that turns an Echo Dot (3rd Gen) into a voice
frontend for an LLM running locally on a MacBook, connected via Tailscale
Funnel. Nothing is installed on the Echo Dot itself — it stays a cloud client;
all custom logic lives on the Mac.

---

## 1. High-Level Flow

```
 [You speak]
     |
     v
+----------------+       audio stream        +---------------------+
|  Echo Dot       | -------------------------> |  Amazon Alexa Cloud  |
|  (3rd Gen)      | <------------------------- |  (ASR + NLU + TTS)   |
+----------------+       synthesized speech    +----------+----------+
                                                          |
                                                          | HTTPS POST
                                                          | (intent + slot JSON)
                                                          v
                                             +-------------------------+
                                             |  Tailscale Funnel         |
                                             |  (public HTTPS endpoint,  |
                                             |   tailscaled daemon)      |
                                             +------------+--------------+
                                                          |
                                                          | forwarded to localhost
                                                          v
                                             +-------------------------+
                                             |  MacBook — Skill Backend  |
                                             |  (Python + ASK SDK)       |
                                             +------------+--------------+
                                                          |
                                                          | local API call
                                                          v
                                             +-------------------------+
                                             |  Local LLM Server       |
                                             |  (Ollama)               |
                                             +-------------------------+
```

---

## 2. Components

### 2.1 Echo Dot (3rd Gen)
- Pure voice I/O device: wake word detection, streams audio to Amazon's
  cloud, plays back synthesized speech.
- It's registered to your Amazon developer
  account, which is what makes the private skill available on it.

### 2.2 Alexa Cloud (Amazon-managed) -> nothing to change here
- **ASR (Automatic Speech Recognition):** converts your spoken audio to text.
- **NLU (Natural Language Understanding):** matches the text against your
  skill's interaction model (invocation name, intents, slots) to figure out
  which skill and intent to invoke.
- **Skill routing:** sends a structured JSON request to your skill's
  configured HTTPS endpoint.
- **TTS (Text-to-Speech):** converts the JSON response's `outputSpeech` text
  back into audio and plays it on the Dot.

### 2.3 Alexa Custom Skill (configuration)
Defined in the Alexa Developer Console:
- **Invocation name** — e.g. "my assistant"
- **Interaction model** — one primary intent (e.g. `Ask AI`) with a
  free-form slot (`AMAZON.SearchQuery` or custom slot type) to capture the
  spoken question
- **Endpoint** — set to HTTPS, pointing at your Tailscale Funnel URL
- **Distribution stage** — kept in "Development," never submitted for
  certification, so it's private to your Amazon account only

### 2.4 Tailscale Funnel
- `tailscaled` daemon running on the Mac; `tailscale funnel 3000` exposes
  the local backend server as a public HTTPS URL with a valid, Alexa-trusted
  TLS certificate. Free for personal use, no domain purchase required.
- The public hostname is fixed (`<machine-name>.<tailnet>.ts.net`) and does
  **not** change on restart — no URL-rotation script needed.
- **Cloudflare Tunnel (quick tunnel mode) was tried first and rejected.**
  It worked for requests originating near the Mac's own network, but
  external callers (verified via a third-party fetch, and matching the
  "unable to reach skill" errors Alexa itself reported) got HTTP 530 —
  Cloudflare's free/anonymous quick tunnels have no uptime guarantee and
  are explicitly documented as dev/testing-only, not reliably reachable
  from arbitrary external networks. Tailscale Funnel doesn't have this
  failure mode and was substituted in without needing a purchased domain.
- Named Cloudflare tunnels (permanent subdomain, requires owning a domain)
  remain rejected for the same reason as before — not worth the recurring
  cost when Tailscale Funnel gives a free, stable alternative.

### 2.5 Skill Backend (on the Mac)
- A small server (Python) using the **ASK SDK** to handle the Alexa request/response envelope.
- Responsibilities:
  1. Verify the incoming request is genuinely from Alexa, using the ASK
     SDK's built-in signature verification (SignatureCertChainUrl +
     timestamp). Requests that fail verification are rejected — the
     Tailscale Funnel URL is public, so this is the only thing stopping
     arbitrary callers from reaching the local LLM.
  2. Parse the incoming JSON request from Alexa (intent name + slot values).
  3. Extract the spoken query text.
  4. Call the local LLM server with that query.
  5. Wrap the LLM's text response into a valid Alexa response JSON
     (`outputSpeech`, optionally `shouldEndSession`).
- Runs as a local process on the Mac; only reachable from the outside via
  Tailscale Funnel.
- Stateless — no memory of prior queries in v1 (see §5).

### 2.6 Local LLM Server
- **Ollama**, running locally.
- Accepts a plain text query, returns a plain text (or JSON) answer.
- Fully decoupled from Alexa specifics — the skill backend is the only
  thing that speaks "Alexa JSON" to it.

## 3. Operational Behavior

- The Mac is **not** required to stay awake at all times — no `caffeinate`
  or Energy Saver changes are mandated by this design.
- If the Mac is asleep or the backend/LLM doesn't respond in time, the
  skill backend returns a fallback `outputSpeech` (e.g. "I can't reach the
  assistant right now") rather than letting the request hang or fail
  silently. This must complete within Alexa's request timeout (~8s).

## 4. Privacy / Access Scope

- The skill stays in **Development** stage — never submitted for
  certification or publication.
- A skill in Development is automatically available only on Alexa devices
  registered to the **same Amazon developer account** that created it.
- No public listing, no discoverability by other users.
- Request signature verification (§2.5) prevents non-Alexa callers from
  using the public tunnel URL directly.

## 5. Possible Extensions not to be done now

- Add session attributes/memory to support multi-turn follow-up questions
  ("continue" without re-invoking the skill each time).
- Add SSML formatting for more natural-sounding responses (pauses, emphasis).
- Swap in a hosted LLM API instead of a local model if you want faster
  responses without depending on the Mac being awake.
- Add a second intent for a specific structured task (e.g. reading back a
  local dashboard) alongside the general LLM query intent.
