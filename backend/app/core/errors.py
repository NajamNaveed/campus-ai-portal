"""Domain errors raised by the service layer. main.py maps them to HTTP responses;
the AI agent will map them to safe tool errors."""


class AccessDenied(Exception):
    """Caller is logged in but not allowed to do this."""


class NotFound(Exception):
    pass


class BadRequest(Exception):
    """Invalid input that passed schema validation but breaks a business rule."""


class Conflict(Exception):
    pass
