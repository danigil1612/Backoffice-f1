"""Text menu. It only knows domain entities and protocol operations."""

from __future__ import annotations

import datetime as dt
from typing import Any

from client.connection import ServerConnection, ServerError
from domain.entities import ENTITIES, TyreUsage
from domain.validation import editable_fields, field_type

CRUD_ACTIONS = ["list", "get", "create", "update", "delete"]
RACE_RESULT_ACTIONS = ["podium", "add_tyre_usage", "list_tyre_usages"]


def choose(title: str, options: list[str]) -> int:
    """Show a numbered menu and return the chosen number (0 means back)."""
    print(f"\n=== {title} ===")
    for number, option in enumerate(options, start=1):
        print(f"{number}. {option.replace('_', ' ').capitalize()}")
    print("0. Back / Exit")
    while True:
        answer = input("> ").strip()
        if answer.isdecimal() and int(answer) <= len(options):
            return int(answer)
        print("Invalid option.")


def ask_fields(entity_type: type) -> dict[str, Any]:
    """Ask for every field; the ones left blank are not sent."""
    print("Leave a field blank to skip it. Dates: YYYY-MM-DD.")
    values = {}
    for name in editable_fields(entity_type):
        answer = input(f"{name}: ").strip()
        if answer:
            # Numbers are converted; dates travel as text because JSON has
            # no date type, and the server validates them.
            convert = field_type(entity_type, name)
            values[name] = answer if convert is dt.date else convert(answer)
    return values


def build_payload(action: str, entity_type: type) -> dict[str, Any]:
    """Ask the user for the data that each operation needs."""
    if action == "list":
        filters = ask_fields(entity_type)
        return {"filters": filters, "page": int(input("page [1]: ") or 1)}
    if action == "create":
        return {"data": ask_fields(entity_type)}
    if action == "update":
        return {"id": int(input("id: ")), "data": ask_fields(entity_type)}
    if action == "podium":
        return {"race_id": int(input("race_id: "))}
    if action == "add_tyre_usage":
        return {"data": ask_fields(TyreUsage)}
    return {"id": int(input("id: "))}


def show(data: Any) -> None:
    if data is None:
        print("Done.")
    elif isinstance(data, list):
        print(f"{len(data)} found")
        for item in data:
            show(item)
    else:
        print(" | ".join(f"{name}={value}" for name, value in data.items()))


def run_entity_menu(connection: ServerConnection, entity_name: str) -> None:
    actions = list(CRUD_ACTIONS)
    if entity_name == "race_result":
        actions += RACE_RESULT_ACTIONS
    while option := choose(entity_name, actions):
        action = actions[option - 1]
        try:
            payload = build_payload(action, ENTITIES[entity_name])
            show(connection.send(f"{entity_name}.{action}", payload))
        except (ValueError, ServerError) as error:
            print(f"Error: {error}")


def run_menu(connection: ServerConnection) -> None:
    names = list(ENTITIES)
    while option := choose("Formula 1 back office", names):
        run_entity_menu(connection, names[option - 1])
