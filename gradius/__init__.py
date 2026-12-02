"""gradius — Python-клиент для Gradius API v1 (https://docs.gradius.pro)."""

from ._base import DEFAULT_BASE_URL, NOT_GIVEN
from ._version import __version__
from .client import Gradius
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
    "BANNER",
    "DEFAULT_BASE_URL",
    "NATIVE_TEXT_AD",
    "NOT_GIVEN",
    "APIConnectionError",
    "APIStatusError",
    "APITimeoutError",
    # models
    "AdContext",
    "AdResponse",
    "AuthenticationError",
    "BadRequestError",
    "DialogueResponse",
    "Gradius",
    "GradiusConfigError",
    # errors
    "GradiusError",
    "InvalidResponseError",
    "NotFoundError",
    "PermissionDeniedError",
    "Placement",
    "PlacementContent",
    "Price",
    "RateLimitError",
    "ServerError",
    "UnprocessableEntityError",
    "__version__",
    # helpers
    "insert_native_ad",
    "sanitize_headers",
]
