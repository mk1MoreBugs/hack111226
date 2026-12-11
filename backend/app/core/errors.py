class DomainError(Exception):
    """Base error for domain rules. Converted to `{detail, code}` at the HTTP boundary."""

    code: str = "domain_error"
    status: int = 400

    def __init__(self, detail: str, code: str | None = None) -> None:
        super().__init__(detail)
        self.detail = detail
        if code is not None:
            self.code = code


class NotFoundError(DomainError):
    code = "not_found"
    status = 404


class ConflictError(DomainError):
    code = "conflict"
    status = 409


class ValidationError(DomainError):
    code = "validation_error"
    status = 400


class PermissionDeniedError(DomainError):
    code = "permission_denied"
    status = 403
