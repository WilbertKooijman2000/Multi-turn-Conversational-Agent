# Project 05 — Multi-Turn Conversational Agent

A stateful conversational agent with session management, persistent history, and swappable personas. The agent remembers everything said in a session and uses it to inform every subsequent reply.

## What this teaches you

| Concept | Where to look |
|---|---|
| How LLM memory actually works | `chat()` — full history sent every call |
| Session management without a database | `sessions` dict + `create_session()` |
| System prompts as persistent behavior | `PERSONAS` dict |
| Multi-turn history structure | `history` list of `{role, content}` |
| Stateful REST API design | `/chat`, `/sessions`, `/sessions/{id}` |

## The key insight about LLM memory

Claude has **zero memory between API calls**. Every call is stateless. "Memory" is an illusion we create by:

1. Storing the conversation history ourselves (in RAM, Redis, a DB)
2. Sending the **entire history** on every new API call

```python
# Every turn sends the full history:
messages = [{"role": m["role"], "content": m["content"]} for m in history]
response = client.messages.create(messages=messages, ...)
```

This means longer conversations cost more tokens — a 20-turn conversation sends 20x more tokens than a 1-turn one. In production you'd implement context window management (summarizing old turns, sliding window, etc.)

## Architecture

```
POST /chat  {session_id, message}
        │
        ├── no session_id → create new session (uuid)
        │
        ▼
  get history from sessions dict
        │
        ▼
  append user message to history
        │
        ▼
  send FULL history to Claude API
  with system prompt (persona)
        │
        ▼
  append assistant reply to history
        │
        ▼
  return reply + full history
```

## Quickstart

```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...
uvicorn app.main:app --reload

# Start a new conversation (no session_id = new session)
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "My name is Wilbert and I study data science.", "persona": "tutor"}'

# Continue the conversation (use session_id from above response)
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"session_id": "abc12345", "message": "What is my name?"}'

# Run full multi-turn demo
python examples/conversations.py

# List all active sessions
curl http://localhost:8000/sessions
```

## Personas

| Persona | Behavior |
|---|---|
| `assistant` | General helpful assistant with context awareness |
| `tutor` | Patient teacher, builds on previous explanations |
| `analyst` | Data-focused, references earlier findings |
| `support` | Tracks issue across turns, never makes user repeat themselves |

## Production considerations

- **Context window limits**: At ~200k tokens for Claude, very long sessions eventually hit limits. Solution: summarize old turns.
- **Persistence**: The `sessions` dict is in-memory — it resets on server restart. Replace with Redis or PostgreSQL for production.
- **Cost**: Each turn sends the full history. A 50-turn conversation costs ~50x a 1-turn one. Budget accordingly.
- **Concurrency**: The current dict is not thread-safe at scale. Use proper async storage in production.
