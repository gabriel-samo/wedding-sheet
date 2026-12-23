"""The web API. The page in static/ talks to these two addresses."""

import base64
import json
import os
import secrets
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request, Response
from fastapi.staticfiles import StaticFiles
from openai import APIError
from pydantic import BaseModel

from wedding_sheet import agent, store
from wedding_sheet.tools import WRITE_TOOLS

app = FastAPI(title="Wedding Sheet")

# On a public server, set APP_PASSWORD. Every request must then carry it.
# When it is empty (on your own laptop), the app is open.
APP_PASSWORD = os.environ.get("APP_PASSWORD", "")


@app.middleware("http")
async def require_password(request: Request, call_next):
    """Runs before every request: the page, the table and the chat."""
    if APP_PASSWORD and not password_ok(request.headers.get("Authorization", "")):
        # 401 plus this header makes the browser show its own login box.
        return Response(
            "Password needed",
            status_code=401,
            headers={"WWW-Authenticate": 'Basic realm="Wedding Sheet"'},
        )
    return await call_next(request)


def password_ok(header: str) -> bool:
    """Check a header of the form: Basic <base64 of "user:password">. Any user name is accepted."""
    try:
        scheme, encoded = header.split(" ", 1)
        _user, password = base64.b64decode(encoded).decode().split(":", 1)
    except ValueError:
        return False
    # compare_digest takes the same time for a right and a wrong password,
    # so the time of the answer does not leak how close a guess was.
    return scheme.lower() == "basic" and secrets.compare_digest(
        password.encode(), APP_PASSWORD.encode()
    )


class Turn(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class ChatRequest(BaseModel):
    message: str
    history: list[Turn] = []


@app.get("/api/guests")
def get_guests() -> list[dict]:
    return store.list_guests()


@app.post("/api/chat")
def chat(request: ChatRequest) -> dict:
    """Send one user message to the agent and report what it did."""
    messages: list = [
        {"role": "system", "content": agent.SYSTEM_PROMPT},
        *[turn.model_dump() for turn in request.history],
        {"role": "user", "content": request.message},
    ]
    before = len(messages)

    try:
        reply = agent.run_agent(messages)
    except APIError as error:
        reply = f"The call to the model failed: {error}"

    # Everything after `before` was added by the agent while it worked.
    steps = collect_steps(messages[before:])
    return {
        "reply": reply,
        "steps": steps,
        "guests": store.list_guests(),
        "view": pick_view(steps),
    }


def collect_steps(new_messages: list) -> list[dict]:
    """Turn the agent's messages into a simple list: which tool, which arguments, what result."""
    steps: list[dict] = []
    by_id: dict[str, dict] = {}
    for message in new_messages:
        # The agent may add the model's message as a dict or as the SDK's object.
        if not isinstance(message, dict):
            message = message.model_dump()

        if message["role"] == "assistant":
            for call in message.get("tool_calls") or []:
                step = {
                    "tool": call["function"]["name"],
                    "args": parse(call["function"]["arguments"]),
                    "result": None,
                }
                steps.append(step)
                by_id[call["id"]] = step

        if message["role"] == "tool" and message["tool_call_id"] in by_id:
            by_id[message["tool_call_id"]]["result"] = parse(message["content"])
    return steps


def pick_view(steps: list[dict]) -> list[dict] | None:
    """Decide which rows the page shows.

    When the agent asked for a filtered or sorted list, the page shows those rows,
    so "who has not answered?" filters the sheet.
    When the agent changed the table, or only looked at all of it, the page shows
    the whole table. None means "the whole table".
    """
    if any(step["tool"] in WRITE_TOOLS for step in steps):
        return None
    for step in reversed(steps):
        result = step["result"]
        if step["tool"] == "list_guests" and isinstance(result, dict) and "guests" in result:
            args = step["args"] if isinstance(step["args"], dict) else {}
            filtered = args.get("status") or args.get("side")
            sorted_ = args.get("sort_by", "id") != "id" or args.get("descending")
            return result["guests"] if filtered or sorted_ else None
    return None


def parse(text: str) -> object:
    try:
        return json.loads(text)
    except (TypeError, ValueError):
        return text


# The page itself. This line comes last, so the /api addresses above win.
app.mount("/", StaticFiles(directory=Path(__file__).parent / "static", html=True))
