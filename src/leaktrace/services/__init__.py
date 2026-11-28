"""Use-case layer (UC-01…UC-13). Streamlit pages call only these functions (architecture §6)."""

from .context import Context, build_context
from .permissions import Actor, PermissionDenied, ServiceError, TooManyAttempts

__all__ = ["Actor", "Context", "PermissionDenied", "ServiceError", "TooManyAttempts", "build_context"]
