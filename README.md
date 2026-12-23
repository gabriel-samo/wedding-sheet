# Wedding Sheet

A wedding guest list that you change by talking to it.

You write "the Cohen family is coming, they are 5 now" and an AI agent finds the row, updates it, and tells you what it did. The list is a normal table that you can see, filter, search and export. The agent is the only thing that edits it.

![The guest list on the left and the chat with the agent on the right](docs/screenshot.jpg)

## Why I built it

I am learning AI engineering. This is a small project to practise one thing: **an agent built from scratch, directly against the model API, with no agent framework.**

The agent loop in [`agent.py`](src/wedding_sheet/agent.py) is about 20 lines and I wrote it by hand. The rest of the Python (the table, the tools, the API) is plain code without any AI in it. The web page was built with an AI coding assistant, because the page is not what this project is about.

## How it works

```
page (index.html)
   |  your message
   v
api.py      chat()        builds the list of messages
   |
   v
agent.py    run_agent()   asks the model, runs the tools it asks for, asks again
   |
   v
tools.py    run_tool()    checks the arguments the model sent
   |
   v
store.py                  changes the table (SQLite)
```

### The agent loop

The model cannot touch the table. It can only **ask** for one of four tools. The loop is what turns those requests into actions:

1. Send the conversation and the list of tools to the model.
2. If the model answers in words, that is the final answer. Stop.
3. If the model asks for tools, run each one and add the results to the conversation.
4. Go back to step 1, so the model can read the results and decide what to do next.

A step limit stops a run that does not end by itself.

This is the difference between an agent and a fixed flow: the code does not decide which tool runs or in which order. The model decides, one step at a time, from what the last tool returned. For "remove Yossi" it first calls `list_guests` to find the row id, and only then calls `remove_guest`.

### The four tools

| Tool | What it does |
|---|---|
| `add_guest` | Adds one row |
| `update_guest` | Changes some columns of one row |
| `remove_guest` | Deletes one row |
| `list_guests` | Reads the table, with an optional filter and sort |

Each tool is described to the model by a Pydantic model. The same class does two jobs: its JSON schema tells the model what to send, and it validates what the model actually sent.

### Design choices

- **The model never holds the data.** The table lives in SQLite and plain Python changes it. A wrong answer from the model cannot corrupt a row, it can only ask for a wrong action.
- **Tool errors are returned as text, not raised.** When the model sends bad arguments, it gets `{"error": ...}` back as a tool result, reads it, and tries again.
- **The page shows every tool call.** The small grey lines in the chat are the tools the agent ran, with their arguments, so you can see what it did and not only what it said.
- **A question can change the view.** When the agent calls `list_guests` with a filter or a sort, the page shows exactly those rows. "Who has not answered yet?" filters the table.

## Run it

You need [uv](https://docs.astral.sh/uv/) and an Anthropic API key.

```bash
git clone https://github.com/gabriel-samo/wedding-sheet.git
cd wedding-sheet
cp .env.example .env      # then put your key in .env
uv run wedding-sheet
```

Open http://127.0.0.1:8000 and try:

- `Add Dana Levi, 2 people, bride's side, vegetarian`
- `The Cohen family is coming, 5 people, groom's side`
- `Who has not answered yet?`
- `Sort by number of people, biggest first`

There is also a chat in the terminal, without the page:

```bash
uv run -m wedding_sheet.agent
```

## Deploy

The app runs on a small VPS at https://wedding.webstudio-os.com . It is behind a password, because every message spends API credit.

```
browser --https--> Caddy (on the server, gets the certificate)
                      |
                      v
                 app container, reachable only at 127.0.0.1:8010
                      |
                      v
                 volume with guests.db
```

On the server:

```bash
git clone https://github.com/gabriel-samo/wedding-sheet.git
cd wedding-sheet
nano .env                       # ANTHROPIC_API_KEY=... and APP_PASSWORD=...
docker compose up -d --build
```

Then one block in the Caddyfile, and a reload:

```
wedding.example.com {
        reverse_proxy 127.0.0.1:8010
}
```

To update after a push: `git pull && docker compose up -d --build`. The guest table is in a Docker volume, so it survives the rebuild.

When `APP_PASSWORD` is set, the browser shows its login box and every request needs the password (any user name). When it is empty, as on a laptop, the app is open.

## The files

| File | What is in it |
|---|---|
| `src/wedding_sheet/agent.py` | The model client, the system prompt and the agent loop |
| `src/wedding_sheet/tools.py` | The four tools: their descriptions for the model and how they run |
| `src/wedding_sheet/store.py` | The guest table in SQLite |
| `src/wedding_sheet/api.py` | The web API (FastAPI): `GET /api/guests`, `POST /api/chat` and the password check |
| `src/wedding_sheet/static/index.html` | The page |
| `Dockerfile`, `compose.yaml` | How the server builds and runs the app |

The model is `claude-haiku-5-5`, called in the OpenAI API format through Anthropic's OpenAI-compatible endpoint.

## What it does not do yet

- **One shared password, no accounts.** Everyone who has the password sees and edits the same list. There is no limit on how many messages a logged-in person can send.
- **No "are you sure?" before a delete.** The agent removes a row as soon as it decides to.
- **One list, one user.** There are no accounts and no separate weddings.
- **The model can misread a request.** For example, it may count only "invited" rows as "has not answered" and leave out the "maybe" rows. The tool calls in the chat are there so you can check.
- "Tables", "Budget" and "Vendors" in the sidebar are placeholders.

The guests in the screenshot are made up.
