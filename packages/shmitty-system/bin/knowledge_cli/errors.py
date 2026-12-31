from shmitty_core.errors import ShmittyError


class KnowledgeError(ShmittyError):
    """A user-facing knowledge-tree or command error."""


class OperationalError(KnowledgeError):
    """A dependency, runtime, or environment failure preventing completion.

    Operational failures keep the documented ``KnowledgeError`` base so
    existing command and transport boundaries retain their handling, while
    callers that distinguish outcomes can propagate them instead of
    reporting an invalid subject.
    """
