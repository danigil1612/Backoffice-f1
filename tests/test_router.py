from unittest.mock import Mock

import pytest

from domain.entities import ENTITIES, Tyre
from domain.errors import NotFoundError
from protocol.messages import Request, decode_response
from server.router import Router, create_router


@pytest.fixture
def router():
    return Router()


def test_dispatch_calls_the_registered_handler(router):
    handler = Mock(return_value=Tyre(id=1, compound_name="Soft"))
    router.register("tyre.get", handler)
    response = router.dispatch(Request("tyre.get", {"id": 1}, 5))
    handler.assert_called_once_with({"id": 1})
    assert response.status == "ok"
    assert response.request_id == 5
    assert response.data == {"id": 1, "compound_name": "Soft", "description": None}


def test_unknown_operation(router):
    response = router.dispatch(Request("tyre.fly"))
    assert response.error["code"] == "UNKNOWN_OPERATION"


def test_expected_error(router):
    router.register("tyre.get", Mock(side_effect=NotFoundError("Nope")))
    response = router.dispatch(Request("tyre.get"))
    assert response.error == {"code": "NOT_FOUND", "message": "Nope"}


def test_unexpected_error_hides_the_details(router):
    router.register("tyre.get", Mock(side_effect=RuntimeError("secret")))
    response = router.dispatch(Request("tyre.get"))
    assert response.error["code"] == "INTERNAL_ERROR"
    assert "secret" not in response.error["message"]


def test_handle_line_with_invalid_json(router):
    response = decode_response(router.handle_line(b"nonsense\n"))
    assert response.error["code"] == "BAD_REQUEST"


@pytest.mark.parametrize("name", ENTITIES)
def test_every_entity_is_registered(unit_of_work_factory, name):
    router = create_router(unit_of_work_factory)
    assert router.dispatch(Request(f"{name}.list")).data == []
