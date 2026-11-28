"""Domain errors. Messages are plain language because pages show them directly."""


class LeakTraceError(Exception):
    """Base class for expected, user-facing failures."""

    code = "error"

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class InsufficientCapacity(LeakTraceError):
    code = "insufficient_capacity"

    def __init__(self, spaces: int, needed: int):
        super().__init__(
            f"This document is too short to fingerprint: it has {spaces} ordinary spaces and needs "
            f"at least {needed} (about 90 words)."
        )
        self.spaces = spaces
        self.needed = needed


class AlreadyFingerprinted(LeakTraceError):
    code = "already_fingerprinted"

    def __init__(self):
        super().__init__("This text already contains fingerprint characters, so it can't be marked again.")


class InvalidTag(LeakTraceError):
    code = "invalid_tag"

    def __init__(self):
        super().__init__("The embedded identifier failed its authentication check.")


class UnsupportedFile(LeakTraceError):
    code = "unsupported_file"


class ConfigError(LeakTraceError):
    code = "config"
