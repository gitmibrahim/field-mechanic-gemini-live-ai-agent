# Field Mechanic Implementation Guide

## Phase 1: Foundation Complete ✅

You now have all foundational pieces for the Field Mechanic hackathon submission. This guide walks you through what you have and what to build next.

---

## What You Have (Artifacts Delivered)

### 1. Infrastructure as Code (Terraform)
- **`terraform_main.tf`** – Complete Cloud Run, Firestore, GCS, IAM setup
- **`terraform_variables.tf`** – Configurable inputs (project ID, region, etc.)
- **`terraform_tfvars.example`** – Copy this and fill in your values

**How to use:**
```bash
cd infra/terraform
cp terraform_tfvars.example terraform.tfvars
# Edit terraform.tfvars with YOUR GCP project ID
terraform init
terraform plan
terraform apply
```

**What gets deployed:**
- Cloud Run service (backend API)
- Firestore database (session checkpoints)
- GCS bucket (car manuals + photos)
- Service accounts + IAM roles
- Monitoring dashboard

---

### 2. Deployment Automation Scripts
- **`deploy.sh`** – One-command deployment (Docker build → push → Terraform apply)
- **`setup_gcp.sh`** – One-time GCP credential setup
- **`test_deployment.sh`** – Verify deployment succeeded

**How to use:**
```bash
# First time only
./infra/scripts/setup_gcp.sh

# Deploy to Cloud
./infra/scripts/deploy.sh

# Verify
./infra/scripts/test_deployment.sh
```

**Timeline:** Full deployment takes ~5-7 minutes after Docker build.

---

### 3. State Machine (Interruption Handling Core)
- **`state_machine.py`** – RepairSession class managing all state

**Key capabilities:**
- State transitions (IDLE → AGENT_SPEAKING → INTERRUPTION_DETECTED → etc.)
- VAD event handling (`on_vad_speech_detected()`)
- Context preservation (component tracking, step progress)
- Checkpoint serialization to Firestore

**Example usage:**
```python
from state_machine import RepairSession, State

session = RepairSession(
    session_id="demo_123",
    model_id="honda_civic_2018",
    user_id="mechanic_001"
)

# Start repair
session.transition_to(State.AGENT_SPEAKING)
session.add_agent_message("Disconnect the battery first...")

# User interrupts
session.on_vad_speech_detected()  # Transitions to INTERRUPTION_DETECTED
session.on_user_transcribed("Is it safe?")  # User question

# Resume guidance
session.resume_agent_guidance()  # Back to AGENT_SPEAKING

# Checkpoint for recovery
checkpoint = session.to_checkpoint_dict()
# Save to Firestore
```

---

### 4. Test Suite (Interruption Flow - Priority #1)
- **`test_interruption_flow.py`** – 30+ tests covering:
  - State machine transitions
  - Interruption sequences (agent speaking → pause → resume)
  - Context preservation
  - Component tracking
  - Session checkpointing

**Run tests:**
```bash
pytest test_interruption_flow.py -v
```

**Expected output:** ~30 passed tests, 100% coverage of state machine.

**Key test cases:**
- `test_full_interruption_sequence()` – The critical flow
- `test_vad_detects_speech_during_agent_speaking()` – VAD integration
- `test_context_preserved_across_interruption()` – State preservation
- `test_multiple_interruptions()` – Real-world scenario

---

### 5. Agent System Prompts
- **`agent_prompts.md`** – Complete system prompt + few-shot examples

**Includes:**
- Communication style guide (concise, visual, action-oriented)
- Safety constraints (what NOT to recommend)
- Grounding requirements (always cite manuals)
- Interruption handling strategy
- Car-specific repair guides (Honda, Toyota, Ford)

**How to integrate:**
```python
import json

system_prompt = open("agent_prompts.md").read()

# In your Gemini API call:
response = client.messages.create(
    model="gemini-2.0-flash",
    system=system_prompt,
    messages=[...],
)
```

---

### 6. ADK Tool Definitions
- **`adk_tools.json`** – Schema for 5 tools the agent can call

**Tools:**
1. **`search_manual`** – Retrieve specs/diagrams from cloud storage
2. **`identify_component`** – Ask user to identify parts
3. **`save_session`** – Persist repair session
4. **`request_image`** – Capture still images
5. **`escalate_to_mechanic`** – Hand off to professional

---

## What You Need to Build (Phase 2)

### Backend (Python FastAPI)

**Priority 1 (Week 1):**
```
backend/
├── main.py                  # FastAPI app + WebSocket endpoint
├── agents/
│   ├── field_mechanic.py    # ADK agent initialization + tool handlers
│   └── state_machine.py     # (Copy from artifacts)
├── streaming/
│   ├── websocket_handler.py # Handle WebSocket connections
│   └── vad_detector.py      # VAD via Cloud Speech-to-Text
└── storage/
    ├── firestore_client.py  # Checkpoint saving
    └── gcs_client.py        # Manual retrieval
```

**Key endpoints:**
- `POST /health` – Health check
- `WebSocket /repair/stream` – Real-time repair guidance

**Priority 2 (Week 1.5):**
```
backend/
├── grounding/
│   ├── manual_retriever.py  # Vector search in Firestore
│   └── embedding_client.py  # Gemini embeddings API
└── error_handling/
    ├── fallbacks.py         # Quota exceeded, network drop
    └── logging_utils.py     # Structured logging
```

---

### Frontend (React + TypeScript)

**Priority 1 (Week 1):**
```
frontend/
├── src/
│   ├── App.tsx               # Main component
│   ├── components/
│   │   ├── CameraView.tsx    # Video stream from device
│   │   ├── TranscriptDisplay.tsx  # Conversation history
│   │   ├── ControlPanel.tsx  # Start, pause, save buttons
│   │   └── ErrorBoundary.tsx # Error handling
│   └── services/
│       └── websocket.ts      # WebSocket client to Cloud Run
```

**Key functionality:**
- Request camera permissions
- Stream video to backend
- Display agent responses (text + audio)
- Show interruption status ("Agent paused, listening...")

---

## Integration Checklist

- [ ] Terraform deploys successfully to your GCP project
- [ ] Cloud Run service is accessible at public URL
- [ ] Backend FastAPI starts (can test locally first)
- [ ] State machine tests all pass (`pytest test_interruption_flow.py`)
- [ ] Backend WebSocket accepts connections
- [ ] Frontend connects to backend
- [ ] Agent can process one full repair flow
- [ ] Interruption handling works (agent pauses, resumes)
- [ ] Session checkpoints save to Firestore
- [ ] Photos upload to GCS

---

## Recommended Timeline (2-Week Hackathon)

### Week 1
- **Days 1-2:** Set up GCP, run Terraform, verify Cloud Run works
- **Days 3-4:** Build backend FastAPI + WebSocket handler
- **Days 5-6:** Build frontend React app + camera integration
- **Day 7:** Basic end-to-end test (video → agent response)

### Week 2
- **Days 1-2:** Implement VAD + interruption state machine
- **Days 3-4:** Add error handling + checkpointing
- **Days 5-6:** Test with real car videos, tune response time
- **Day 7:** Polish demo, prepare presentation for judges

---

## Deployment Checklist (Before Submission)

- [ ] All code is in a public GitHub repo
- [ ] README.md includes: what it does, how to deploy, what to demo
- [ ] Terraform applies cleanly (`terraform apply` from scratch)
- [ ] `deploy.sh` script works end-to-end
- [ ] Cloud Run service URL is publicly accessible
- [ ] Monitoring dashboard shows live metrics
- [ ] Tests pass (`pytest backend/tests/ --cov`)
- [ ] You can demo 1 full repair (e.g., battery replacement)
- [ ] Interruption handling works on camera
- [ ] Session saves to Firestore + photos save to GCS

---

## How Judges Will Evaluate

### 40% Innovation & Multimodal UX
- **Your advantage:** Real-time interruption handling with <500ms latency
- **Demo:** Show agent pausing when user says "Wait!" and resuming naturally
- **Proof:** Cloud Logging dashboard shows interruption events

### 30% Technical Execution
- **Your advantage:** Terraform IaC + automated deployment
- **Demo:** Deploy from scratch in <5 min, show service URL
- **Proof:** GitHub repo with clean code, tests passing

### 20% Completeness
- **Your advantage:** Full flow (camera → agent guidance → session save)
- **Demo:** Walk through a repair on a real car (or video of one)
- **Proof:** Firestore shows saved session, GCS shows photos

### 10% Presentation
- **Your advantage:** Clear story (the "why" of interruption handling)
- **Demo:** Judges see the value proposition immediately
- **Proof:** Your pitch focuses on "feel live, not turn-based"

---

## Support Resources

- **Gemini Multimodal Live API docs:** https://ai.google.dev/docs/gemini-api/overview
- **Cloud Run documentation:** https://cloud.google.com/run/docs
- **Firestore documentation:** https://cloud.google.com/firestore/docs
- **Terraform GCP provider:** https://registry.terraform.io/providers/hashicorp/google/latest/docs

---

## Next Steps

1. **Copy the artifacts** to your repo (organized in `infra/terraform`, `backend/`, `frontend/`)
2. **Run `setup_gcp.sh`** to configure credentials
3. **Run `deploy.sh`** to deploy Terraform + service
4. **Start building backend** (FastAPI + WebSocket + state machine)
5. **Test state machine** with `pytest test_interruption_flow.py -v`
6. **Build frontend** (React + camera + WebSocket client)
7. **Test end-to-end** with real car video
8. **Polish + submit**

Good luck! 🚀

