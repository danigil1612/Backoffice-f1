"""Text menu. It only knows domain entities and protocol operations."""

from __future__ import annotations

import asyncio
import datetime as dt
from typing import Any

from client.connection import ServerConnection, ServerError
from domain.entities import ENTITIES, TyreUsage
from domain.validation import editable_fields, field_type

CRUD_ACTIONS = ["list", "get", "create", "update", "delete"]
RACE_RESULT_ACTIONS = ["podium", "add_tyre_usage", "list_tyre_usages"]


async def ask(prompt: str) -> str:
    """input() blocks, so it runs in a thread and the event loop stays free."""
    return (await asyncio.to_thread(input, prompt)).strip()


async def choose(title: str, options: list[str]) -> int:
    """Show a numbered menu and return the chosen number (0 means back)."""
    print(f"\n=== {title} ===")
    for number, option in enumerate(options, start=1):
        print(f"{number}. {option.replace('_', ' ').capitalize()}")
    print("0. Back / Exit")
    while True:
        answer = await ask("> ")
        if answer.isdecimal() and int(answer) <= len(options):
            return int(answer)
        print("Invalid option.")


async def ask_fields(entity_type: type) -> dict[str, Any]:
    """Ask for every field; the ones left blank are not sent."""
    print("Leave a field blank to skip it. Dates: YYYY-MM-DD.")
    values = {}
    for name in editable_fields(entity_type):
        answer = await ask(f"{name}: ")
        if answer:
            # Numbers are converted; dates travel as text because JSON has
            # no date type, and the server validates them.
            convert = field_type(entity_type, name)
            values[name] = answer if convert is dt.date else convert(answer)
    return values


async def build_payload(action: str, entity_type: type) -> dict[str, Any]:
    """Ask the user for the data that each operation needs."""
    if action == "list":
        filters = await ask_fields(entity_type)
        return {"filters": filters, "page": int(await ask("page [1]: ") or 1)}
    if action == "create":
        return {"data": await ask_fields(entity_type)}
    if action == "update":
        return {"id": int(await ask("id: ")), "data": await ask_fields(entity_type)}
    if action == "podium":
        return {"race_id": int(await ask("race_id: "))}
    if action == "add_tyre_usage":
        return {"data": await ask_fields(TyreUsage)}
    return {"id": int(await ask("id: "))}


def show(data: Any) -> None:
    if data is None:
        print("Done.")
    elif isinstance(data, list):
        print(f"{len(data)} found")
        for item in data:
            show(item)
    else:
        print(" | ".join(f"{name}={value}" for name, value in data.items()))


async def run_entity_menu(connection: ServerConnection, entity_name: str) -> None:
    actions = list(CRUD_ACTIONS)
    if entity_name == "race_result":
        actions += RACE_RESULT_ACTIONS
    while option := await choose(entity_name, actions):
        action = actions[option - 1]
        try:
            payload = await build_payload(action, ENTITIES[entity_name])
            show(await connection.send(f"{entity_name}.{action}", payload))
        except (ValueError, ServerError) as error:
            print(f"Error: {error}")


async def run_menu(connection: ServerConnection) -> None:
    names = list(ENTITIES)
    while option := await choose("Formula 1 back office", names):
        await run_entity_menu(connection, names[option - 1])
