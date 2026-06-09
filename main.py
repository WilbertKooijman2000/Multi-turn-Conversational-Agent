from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional
import anthropic
import uuid
from datetime import datetime

app = FastAPI(title="Multi-Turn Conversational Agent", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

client = anthropic.Anthropic()

# ── In-memory session store ────────────────────────────────────────────────────
# In production this would be Redis or a database.
# Key insight: the ENTIRE conversation history is sent to the API on every turn.
# Claude has no memory between calls — we maintain it ourselves.

sessions: dict[str, dict] = {}


# ── Models ─────────────────────────────────────────────────────────────────────

class Message(BaseModel):
    role: str    # "user" or "assistant"
    content: str


class ChatRequest(BaseModel):
    session_id: Optional[str] = None   # None = start new session
    message: str
    persona: Optional[str] = "assistant"  # assistant | tutor | analyst | support


class ChatResponse(BaseModel):
    session_id: str
    reply: str
    turn_number: int
    history: list[Message]


class SessionInfo(BaseModel):
    session_id: str
    persona: str
    turn_number: int
    created_at: str
    last_message: str


# ── Personas (system prompts) ──────────────────────────────────────────────────
# Each persona shapes how the agent behaves across the ENTIRE conversation.

PERSONAS = {
    "assistant": """You are a helpful, knowledgeable assistant. 
You maintain context across the conversation and refer back to earlier points when relevant.
Be concise but thorough. If the user asks follow-up questions, connect them to what was discussed before.""",

    "tutor": """You are a patient, encouraging tutor specializing in data science and AI engineering.
You explain concepts clearly with examples, check understanding, and build on previous explanations.
Track what the student has learned in this session and adapt your explanations accordingly.
When a student struggles, try a different explanation approach.""",

    "analyst": """You are a sharp data analyst and business intelligence expert.
You help users explore data, identify patterns, and draw actionable insights.
Maintain context about the dataset or problem being discussed throughout the conversation.
Ask clarifying questions when needed. Reference earlier findings when they're relevant.""",

    "support": """You are an empathetic, efficient customer support agent.
Track the user's issue throughout the conversation — never make them repeat themselves.
Escalate urgency appropriately. If you cannot resolve an issue, clearly say so and suggest next steps.
Always end responses by confirming whether the issue is resolved or what the next step is.""",
}


# ── Session management ─────────────────────────────────────────────────────────

def create_session(persona: str) -> str:
    session_id = str(uuid.uuid4())[:8]
    sessions[session_id] = {
        "persona": persona,
        "history": [],
        "created_at": datetime.utcnow().isoformat(),
        "turn_number": 0,
    }
    return session_id


def get_session(session_id: str) -> dict:
    if session_id not in sessions:
        raise HTTPException(status_code=404, detail=f"Session '{session_id}' not found")
    return sessions[session_id]


# ── Core chat logic ────────────────────────────────────────────────────────────

def chat(session_id: str, user_message: str) -> str:
    session = get_session(session_id)
    persona = session["persona"]
    history = session["history"]

    # Add user message to history
    history.append({"role": "user", "content": user_message})

    # Build the full message list for the API
    # THIS is the key pattern: we send the complete history every time
    messages = [{"role": m["role"], "content": m["content"]} for m in history]

    response = client.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=1024,
        system=PERSONAS[persona],      # persona persists across all turns
        messages=messages,             # full history sent every call
    )

    assistant_reply = response.content[0].text.strip()

    # Add assistant reply to history
    history.append({"role": "assistant", "content": assistant_reply})

    # Update session
    session["turn_number"] += 1

    return assistant_reply


# ── Endpoints ──────────────────────────────────────────────────────────────────

@app.post("/chat", response_model=ChatResponse)
async def chat_endpoint(req: ChatRequest):
    if not req.message.strip():
        raise HTTPException(status_code=400, detail="message cannot be empty")

    # Start new session if no session_id provided
    if not req.session_id:
        persona = req.persona if req.persona in PERSONAS else "assistant"
        session_id = create_session(persona)
    else:
        session_id = req.session_id
        get_session(session_id)  # validate it exists

    reply = chat(session_id, req.message)
    session = sessions[session_id]

    return ChatResponse(
        session_id=session_id,
        reply=reply,
        turn_number=session["turn_number"],
        history=[Message(**m) for m in session["history"]],
    )


@app.get("/sessions/{session_id}", response_model=SessionInfo)
async def get_session_info(session_id: str):
    session = get_session(session_id)
    last_user_msg = next(
        (m["content"][:80] for m in reversed(session["history"]) if m["role"] == "user"),
        "No messages yet"
    )
    return SessionInfo(
        session_id=session_id,
        persona=session["persona"],
        turn_number=session["turn_number"],
        created_at=session["created_at"],
        last_message=last_user_msg,
    )


@app.delete("/sessions/{session_id}")
async def clear_session(session_id: str):
    get_session(session_id)  # validate exists
    sessions.pop(session_id)
    return {"deleted": session_id}


@app.get("/sessions", response_model=list[SessionInfo])
async def list_sessions():
    result = []
    for sid, session in sessions.items():
        last_user_msg = next(
            (m["content"][:80] for m in reversed(session["history"]) if m["role"] == "user"),
            "No messages yet"
        )
        result.append(SessionInfo(
            session_id=sid,
            persona=session["persona"],
            turn_number=session["turn_number"],
            created_at=session["created_at"],
            last_message=last_user_msg,
        ))
    return result


@app.get("/personas")
async def list_personas():
    return {"personas": list(PERSONAS.keys())}


@app.get("/health")
async def health():
    return {"status": "ok"}
