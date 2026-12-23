"""The agent: one function that lets the model use the tools until it has an answer."""

import os

from dotenv import load_dotenv
from openai import OpenAI

from wedding_sheet.tools import TOOL_SCHEMAS, run_tool

load_dotenv()

client = OpenAI(
    api_key=os.environ.get("ANTHROPIC_API_KEY"),
    base_url="https://api.anthropic.com/v1/",
)

MODEL = "claude-haiku-5-5"
MAX_STEPS = 8

SYSTEM_PROMPT = """You manage the guest list of a wedding.

The list is a table that you can reach only through the tools.
- Never guess what is in the table. Call list_guests to look.
- To change or remove a guest you need the row id. Look it up first.
- If a request is unclear, for example two rows match the name, ask the user. Do not guess.
- After a change, say in one short sentence what you did.

The user sees the table on a page next to this chat.
- When they ask to see, filter or sort rows, call list_guests with the matching filter and sort.
  The page then shows exactly the rows of that call.
- Do not repeat the rows in your answer. One or two sentences are enough.
- Write plain text, no Markdown.
- Answer in the language the user writes in."""


def run_agent(messages: list) -> str:
    """Let the model work on the last user message and return its final answer.

    `messages` is the conversation so far (system, user, assistant, tool).
    This function adds to that list while it works.
    """
    counted_steps = 0
    while counted_steps <= MAX_STEPS:
        response = client.chat.completions.create(
            model=MODEL,
            messages=messages,
            tools=TOOL_SCHEMAS,
        )
        message = response.choices[0].message
        messages.append(message.model_dump(exclude_none=True))
        if message.tool_calls is not None and len(message.tool_calls) > 0:
            for call in message.tool_calls:
                result = run_tool(call.function.name, call.function.arguments)
                messages.append(
                    {"role": "tool", "tool_call_id": call.id, "content": result}
                )
                counted_steps += 1
        else:
            break
    print(f"Model took {counted_steps} steps")
    return message.content


if __name__ == "__main__":
    # A chat in the terminal, to try the agent without the web page.
    conversation: list = [{"role": "system", "content": SYSTEM_PROMPT}]
    while True:
        text = input("you> ")
        if text in {"exit", "quit", "q"}:
            break
        conversation.append({"role": "user", "content": text})
        answer = run_agent(conversation)
        print(f"agent> {answer}")
