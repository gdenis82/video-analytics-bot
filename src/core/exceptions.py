"""Custom exceptions for the application."""


class BotError(Exception):
    """Base exception for bot errors."""

    def __init__(self, message: str, code: str = "UNKNOWN"):
        self.message = message
        self.code = code
        super().__init__(self.message)


class NLProcessingError(BotError):
    """Error during natural language processing."""

    def __init__(self, message: str, code: str = "NL_ERROR"):
        super().__init__(message, code)


class QueryValidationError(BotError):
    """Error during query validation or execution."""

    def __init__(self, message: str, code: str = "QUERY_ERROR"):
        super().__init__(message, code)


class DatabaseError(BotError):
    """Error during database operations."""

    def __init__(self, message: str, code: str = "DB_ERROR"):
        super().__init__(message, code)
