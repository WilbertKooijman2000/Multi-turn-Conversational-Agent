"""
Example multi-turn conversations to test the agent.
Run after starting the server: python examples/conversations.py
"""
import httpx, time

BASE = "http://localhost:8000"


def chat(session_id: str, message: str) -> dict:
    r = httpx.post(f"{BASE}/chat", json={
        "session_id": session_id,
        "message": message,
    }, timeout=30)
    return r.json()


def new_session(persona: str, first_message: str) -> dict:
    r = httpx.post(f"{BASE}/chat", json={
        "message": first_message,
        "persona": persona,
    }, timeout=30)
    return r.json()


def print_turn(turn: int, role: str, content: str):
    icon = "👤" if role == "user" else "🤖"
    print(f"\n  {icon} [{role.upper()}] Turn {turn}")
    print(f"  {content[:300]}{'...' if len(content) > 300 else ''}")


if __name__ == "__main__":

    # ── Demo 1: Tutor persona — builds on previous explanation ────────────────
    print("\n" + "="*60)
    print("DEMO 1: TUTOR PERSONA — AI concepts")
    print("="*60)

    resp = new_session("tutor", "Can you explain what a transformer is?")
    sid = resp["session_id"]
    print_turn(1, "user", "Can you explain what a transformer is?")
    print_turn(1, "assistant", resp["reply"])

    time.sleep(1)
    resp = chat(sid, "How does the attention mechanism work within that?")
    print_turn(2, "user", "How does the attention mechanism work within that?")
    print_turn(2, "assistant", resp["reply"])

    time.sleep(1)
    resp = chat(sid, "Can you give me a simple analogy for what we just discussed?")
    print_turn(3, "user", "Can you give me a simple analogy for what we just discussed?")
    print_turn(3, "assistant", resp["reply"])

    # ── Demo 2: Support persona — tracks issue across turns ───────────────────
    print("\n" + "="*60)
    print("DEMO 2: SUPPORT PERSONA — Issue tracking")
    print("="*60)

    resp = new_session("support", "Hi, my order #45823 hasn't arrived and it's been 3 weeks.")
    sid2 = resp["session_id"]
    print_turn(1, "user", "Hi, my order #45823 hasn't arrived and it's been 3 weeks.")
    print_turn(1, "assistant", resp["reply"])

    time.sleep(1)
    resp = chat(sid2, "I already contacted support twice, they keep saying it's in transit.")
    print_turn(2, "user", "I already contacted support twice, they keep saying it's in transit.")
    print_turn(2, "assistant", resp["reply"])

    time.sleep(1)
    resp = chat(sid2, "I just want a refund at this point.")
    print_turn(3, "user", "I just want a refund at this point.")
    print_turn(3, "assistant", resp["reply"])

    print(f"\n✅ Session {sid2} had {resp['turn_number']} turns")
    print(f"   History contains {len(resp['history'])} messages")
