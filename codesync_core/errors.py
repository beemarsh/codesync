"""Shared error type for codesync."""


class CodesyncError(Exception):
    """A user-facing error. `code` is the process exit status to use."""

    def __init__(self, message, code=2):
        super().__init__(message)
        self.code = code
