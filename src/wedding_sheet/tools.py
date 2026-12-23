"""The tools the model may ask for: what each one is called, what it needs, and how it runs."""

import json
from typing import Literal

from pydantic import BaseModel, Field, ValidationError

from wedding_sheet import store

Status = Literal["invited", "coming", "not_coming", "maybe"]


class AddGuestArgs(BaseModel):
    name: str = Field(description="Name of the guest or the family, as the user wrote it.")
    people: int = Field(default=1, ge=1, description="How many people this row covers.")
    side: str = Field(
        default="",
        description="Whose guest this is, one short lowercase word: 'bride', 'groom', 'friends', 'work'.",
    )
    status: Status = Field(default="invited", description="Did they answer the invitation?")
    notes: str = Field(default="", description="Anything else: food needs, children, a plus one.")


class UpdateGuestArgs(BaseModel):
    guest_id: int = Field(description="The id of the row, taken from list_guests.")
    name: str | None = None
    people: int | None = Field(default=None, ge=1)
    side: str | None = None
    status: Status | None = None
    notes: str | None = None


class RemoveGuestArgs(BaseModel):
    guest_id: int = Field(description="The id of the row, taken from list_guests.")


class ListGuestsArgs(BaseModel):
    status: Status | None = Field(default=None, description="Keep only rows with this status.")
    side: str | None = Field(default=None, description="Keep only rows of this side.")
    sort_by: Literal["id", "name", "people", "side", "status"] = "id"
    descending: bool = False


def schema(name: str, description: str, args_model: type[BaseModel]) -> dict:
    """Describe one tool in the shape the API expects."""
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": args_model.model_json_schema(),
        },
    }


# This list is sent to the model with every call. It is all the model knows about the tools.
TOOL_SCHEMAS = [
    schema("add_guest", "Add one new row to the guest list.", AddGuestArgs),
    schema(
        "update_guest",
        "Change one existing row. Send only the columns that change.",
        UpdateGuestArgs,
    ),
    schema("remove_guest", "Delete one row from the guest list.", RemoveGuestArgs),
    schema(
        "list_guests",
        "Read the guest list. Can keep only some rows and can sort them.",
        ListGuestsArgs,
    ),
]

# The tools that change the table. The API uses this to know when to refresh the page.
WRITE_TOOLS = {"add_guest", "update_guest", "remove_guest"}


def run_tool(name: str, arguments: str) -> str:
    """Run one tool the model asked for.

    `arguments` is the JSON text the model wrote. The result is always text,
    because it goes back to the model as a message. This function never raises:
    a problem comes back as {"error": ...} so the model can read it and try again.
    """
    try:
        if name == "add_guest":
            new = AddGuestArgs.model_validate_json(arguments)
            return to_text(store.add_guest(**new.model_dump()))

        if name == "update_guest":
            update = UpdateGuestArgs.model_validate_json(arguments)
            changes = update.model_dump(exclude={"guest_id"}, exclude_none=True)
            row = store.update_guest(update.guest_id, changes)
            return to_text(row or {"error": f"No guest with id {update.guest_id}"})

        if name == "remove_guest":
            remove = RemoveGuestArgs.model_validate_json(arguments)
            row = store.remove_guest(remove.guest_id)
            if row is None:
                return to_text({"error": f"No guest with id {remove.guest_id}"})
            return to_text({"removed": row})

        if name == "list_guests":
            query = ListGuestsArgs.model_validate_json(arguments)
            rows = store.list_guests(**query.model_dump())
            return to_text({"count": len(rows), "guests": rows})

        return to_text({"error": f"Unknown tool: {name}"})
    except ValidationError as error:
        return to_text({"error": f"Bad arguments for {name}: {error}"})


def to_text(data: dict) -> str:
    # ensure_ascii=False keeps Hebrew names readable instead of \u05d3 codes.
    return json.dumps(data, ensure_ascii=False)
