"""Shared fail-closed configuration for MCP and its supervisor."""
import uuid


def allowed_subjects(legacy="", multiple=""):
    """Use one explicit allowlist, rejecting ambiguous or malformed configuration."""
    legacy, multiple = legacy.strip(), multiple.strip()
    if legacy and multiple:
        raise ValueError("Configure ENKI_ALLOWED_SUB or ENKI_ALLOWED_SUBS, not both")
    raw = multiple.split(",") if multiple else [legacy]
    try:
        return frozenset(str(uuid.UUID(value.strip())) for value in raw)
    except ValueError:
        raise ValueError("Configure one nonempty list of valid Keycloak user UUIDs") from None
