"""gradius — Python-клиент для Gradius API v1 (https://docs.gradius.pro)."""

from ._base import DEFAULT_BASE_URL, NOT_GIVEN
from ._version import __version__
from .client import AsyncGradius, Gradius
from .errors import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    AuthenticationError,
    BadRequestError,
    GradiusConfigError,
    GradiusError,
    InvalidResponseError,
    NotFoundError,
    PermissionDeniedError,
    RateLimitError,
    ServerError,
    UnprocessableEntityError,
)
from .helpers import insert_native_ad, sanitize_headers
from .models import (
    BANNER,
    NATIVE_TEXT_AD,
    AdContext,
    AdResponse,
    DialogueResponse,
    Placement,
    PlacementContent,
    Price,
)

__all__ = [
    "__version__",
    "DEFAULT_BASE_URL",
    "NOT_GIVEN",
    "Gradius",
    "AsyncGradius",
    # models
    "AdContext",
    "AdResponse",
    "DialogueResponse",
    "Placement",
    "PlacementContent",
    "Price",
    "NATIVE_TEXT_AD",
    "BANNER",
    # helpers
    "insert_native_ad",
    "sanitize_headers",
    # errors
    "GradiusError",
    "GradiusConfigError",
    "APIConnectionError",
    "APITimeoutError",
    "InvalidResponseError",
    "APIStatusError",
    "AuthenticationError",
    "BadRequestError",
    "PermissionDeniedError",
    "NotFoundError",
    "UnprocessableEntityError",
    "RateLimitError",
    "ServerError",
]
