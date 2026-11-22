class DomainError(Exception):
    def __init__(self, status: int, code: str, message: str, details=None):
        self.status = status
        self.code = code
        self.message = message
        self.details = details or {}
        super().__init__(message)


def conflict(code: str, message: str) -> None:
    raise DomainError(409, code, message)
