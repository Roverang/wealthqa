class DomainError(Exception):
    status_code = 422

    def __init__(self, code: str, message: str, status_code: int | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        if status_code:
            self.status_code = status_code


class NotFound(DomainError):
    status_code = 404

    def __init__(self, what: str):
        super().__init__("NOT_FOUND", f"{what} not found")


class Conflict(DomainError):
    status_code = 409
