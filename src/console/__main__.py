"""Entry point: menu, business operations and database access in one program."""

from __future__ import annotations

from typing import Any

from sqlalchemy.exc import IntegrityError

from console.forms import FORMS, TYRE_USAGE_FORM, EntityForm
from domain.repositories import UnitOfWork

ACTIONS = ["List", "Get by id", "Create", "Update", "Delete"]


def choose(title: str, options: list[str]) -> int:
    """Show a numbered menu and return the chosen number (0 means back)."""
    print(f"\n=== {title} ===")
    for number, option in enumerate(options, start=1):
        print(f"{number}. {option}")
    print("0. Back / Exit")
    while True:
        answer = input("> ").strip()
        if answer.isdecimal() and int(answer) <= len(options):
            return int(answer)
        print("Invalid option.")


def ask_fields(form: EntityForm) -> dict[str, Any]:
    """Ask for every field; the ones left blank are not returned."""
    print("Leave a field blank to skip it. Dates: YYYY-MM-DD.")
    values = {}
    for name, convert in form.fields.items():
        answer = input(f"{name}: ").strip()
        if answer:
            values[name] = convert(answer)
    return values


def show(form: EntityForm, entity: Any) -> None:
    names = ["id", *form.fields] if hasattr(entity, "id") else list(form.fields)
    print(" | ".join(f"{name}={getattr(entity, name)}" for name in names))


def get_or_fail(repository: Any, entity_id: int) -> Any:
    entity = repository.get(entity_id)
    if entity is None:
        raise ValueError(f"There is no entity with id {entity_id}")
    return entity


def run_crud_action(form: EntityForm, action: str) -> None:
    with UnitOfWork() as uow:
        repository = getattr(uow, form.repository_name)
        if action == "List":
            for entity in repository.find(ask_fields(form)):
                show(form, entity)
        elif action == "Create":
            entity = repository.add(form.model(**ask_fields(form)))
            uow.commit()
            show(form, entity)
        else:
            entity = get_or_fail(repository, int(input("id: ")))
            if action == "Update":
                for name, value in ask_fields(form).items():
                    setattr(entity, name, value)
                repository.update(entity)
                uow.commit()
            elif action == "Delete":
                repository.delete(entity)
                uow.commit()
                print("Deleted:")
            show(form, entity)


def show_podium(form: EntityForm) -> None:
    race_id = int(input("race_id: "))
    with UnitOfWork() as uow:
        for result in uow.race_results.get_podium(race_id):
            show(form, result)


def add_tyre_usage() -> None:
    values = ask_fields(TYRE_USAGE_FORM)
    with UnitOfWork() as uow:
        usage = uow.race_results.add_tyre_usage(TYRE_USAGE_FORM.model(**values))
        uow.commit()
        show(TYRE_USAGE_FORM, usage)


def show_tyre_usages() -> None:
    result_id = int(input("result_id: "))
    with UnitOfWork() as uow:
        for usage in get_or_fail(uow.race_results, result_id).tyre_usages:
            show(TYRE_USAGE_FORM, usage)


def run_entity_menu(form: EntityForm) -> None:
    actions = list(ACTIONS)
    if form.repository_name == "race_results":
        actions += ["Podium", "Add tyre usage", "List tyre usages"]
    while option := choose(form.label, actions):
        action = actions[option - 1]
        try:
            if action == "Podium":
                show_podium(form)
            elif action == "Add tyre usage":
                add_tyre_usage()
            elif action == "List tyre usages":
                show_tyre_usages()
            else:
                run_crud_action(form, action)
        except ValueError as error:
            print(f"Error: {error}")
        except IntegrityError:
            print("Error: duplicated value, missing field or unknown related id")


def main() -> None:
    labels = [form.label for form in FORMS]
    while option := choose("Formula 1 back office", labels):
        run_entity_menu(FORMS[option - 1])


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print("\nBye!")
