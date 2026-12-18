class PayLinkError(Exception):
    """Base application error suitable for conversion into an API response."""


class NotFoundError(PayLinkError):
    pass


class ValidationError(PayLinkError):
    pass


class ConflictError(PayLinkError):
    pass


class InsufficientFundsError(PayLinkError):
    pass


class InvalidTransitionError(PayLinkError):
    pass
