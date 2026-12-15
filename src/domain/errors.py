"""Expected errors. The code of each one travels in the protocol."""


class BackOfficeError(Exception):
    """Base class of every error that can be shown to the user."""

    code = "INTERNAL_ERROR"


class BadRequestError(BackOfficeError):
    """The message does not follow the protocol."""

    code = "BAD_REQUEST"


class UnknownOperationError(BackOfficeError):
    code = "UNKNOWN_OPERATION"


class ValidationError(BackOfficeError):
    code = "VALIDATION_ERROR"


class NotFoundError(BackOfficeError):
    code = "NOT_FOUND"


class ConflictError(BackOfficeError):
    """The database rejected the change (duplicate or related rows)."""

    code = "CONFLICT"


class SecurityError(BackOfficeError):
    """Authentication failed or a message was altered."""

    code = "SECURITY_ERROR"
