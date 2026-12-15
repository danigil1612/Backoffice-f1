"""Router: finds the service method that corresponds to each operation."""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import asdict, is_dataclass
from typing import Any

from domain.entities import ENTITIES
from domain.errors import BackOfficeError, UnknownOperationError
from protocol.messages import Request, Response, decode_request, encode
from server.services import CrudService, RaceResultService, UnitOfWorkFactory

logger = logging.getLogger(__name__)

Handler = Callable[[dict[str, Any]], Any]


def to_serializable(result: Any) -> Any:
    """Convert entities (or lists of entities) to dictionaries."""
    if isinstance(result, list):
        return [to_serializable(item) for item in result]
    return asdict(result) if is_dataclass(result) else result


class Router:
    def __init__(self) -> None:
        self._handlers: dict[str, Handler] = {}

    def register(self, operation: str, handler: Handler) -> None:
        self._handlers[operation] = handler

    def dispatch(self, request: Request) -> Response:
        """Run one operation; every error becomes an error response."""
        try:
            handler = self._handlers.get(request.operation)
            if handler is None:
                raise UnknownOperationError(f"Unknown operation: {request.operation}")
            result = to_serializable(handler(request.payload))
            return Response.success(result, request.request_id)
        except BackOfficeError as error:
            return Response.failure(error, request.request_id)
        except Exception:
            # Details stay in the server log and are not sent to the client.
            logger.exception("Unexpected error in %s", request.operation)
            error = BackOfficeError("Internal server error")
            return Response.failure(error, request.request_id)

    def handle_line(self, line: bytes) -> bytes:
        """Process one received message and return the bytes to send back."""
        try:
            response = self.dispatch(decode_request(line))
        except BackOfficeError as error:
            response = Response.failure(error)
        return encode(response)


def create_router(unit_of_work_factory: UnitOfWorkFactory) -> Router:
    """Register every operation offered by the server."""
    race_results = RaceResultService(unit_of_work_factory)
    services: dict[str, CrudService] = {
        name: CrudService(unit_of_work_factory, entity_type, f"{name}s")
        for name, entity_type in ENTITIES.items()
    }
    services["race_result"] = race_results

    router = Router()
    for name, service in services.items():
        router.register(f"{name}.create", service.create)
        router.register(f"{name}.get", service.get)
        router.register(f"{name}.list", service.find)
        router.register(f"{name}.update", service.update)
        router.register(f"{name}.delete", service.delete)
    router.register("race_result.podium", race_results.get_podium)
    router.register("race_result.add_tyre_usage", race_results.add_tyre_usage)
    router.register("race_result.list_tyre_usages", race_results.list_tyre_usages)
    return router
