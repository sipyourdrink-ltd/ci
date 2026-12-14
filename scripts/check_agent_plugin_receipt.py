#!/usr/bin/env python3
"""Validate a consumer receipt's claims; never run a client or fetch evidence."""

from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from datetime import datetime
from pathlib import Path

MAX_BYTES = 1_000_000
CHECKS = (
    "package",
    "access",
    "install",
    "discovery",
    "workflow",
    "recovery",
    "uninstall",
    "source_to_runtime",
)
STATUSES = {"pass", "fail", "blocked", "unknown", "not_applicable"}
KINDS = {"actual_client", "protocol_harness", "documentation", "fixture"}
RESULTS = {"verified", "partial", "blocked", "not_applicable"}
SURFACES = {"local_plugin", "hosted_plugin", "local_mcp", "hosted_mcp"}
FORMATS = {"agent_plugins_1.0.0", "client_specific", "mcp_configuration"}
TRANSPORTS = {"stdio", "streamable-http", "sse"}
MISSING_LABEL = re.compile(
    r"(?:unknown|unverified|unavailable|missing|pending|awaiting|none|null|tbd|todo|na|\?|n\s*/\s*a"
    r"|неизвестно|не проверено|нет данных"
    r"|not[ _-]+(?:yet[ _-]+)?(?:tested|observed|verified|available|recorded|known|applicable))"
    r"(?=$|[\W_])"
)
FIELDS = {
    "receipt_version", "product", "surface", "kind", "result", "source",
    "artifact", "client", "protocol", "observed_at", "checks", "review",
}


def _nonempty(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _text_key(value: str) -> str:
    text = unicodedata.normalize("NFKC", value).casefold()
    text = "".join(char for char in text if unicodedata.category(char) != "Cf")
    return " ".join(text.split())


def _known(value: object) -> bool:
    if not isinstance(value, str):
        return False
    normalized = _text_key(value)
    return bool(normalized) and MISSING_LABEL.match(normalized) is None


def _member(value: object, choices: set[str]) -> bool:
    return isinstance(value, str) and value in choices


def validate(document: object, *, require_complete: bool = False) -> list[str]:
    """Return structural/consistency errors. Evidence authenticity needs review."""
    errors: list[str] = []
    if not isinstance(document, dict):
        return ["receipt must be a JSON object"]

    def obj(value: object, path: str, fields: set[str]) -> dict:
        if not isinstance(value, dict):
            errors.append(f"{path} must be an object")
            return {}
        missing = fields - value.keys()
        extra = value.keys() - fields
        if missing:
            errors.append(f"{path} missing fields: {', '.join(sorted(missing))}")
        if extra:
            errors.append(f"{path} contains unknown fields")
        return value

    root = obj(document, "receipt", FIELDS)
    if type(root.get("receipt_version")) is not int or root["receipt_version"] != 1:
        errors.append("receipt_version must be integer 1")
    for field in ("product",):
        if not _nonempty(root.get(field)):
            errors.append(f"{field} must be a non-empty string")
    for field, allowed in (
        ("surface", SURFACES), ("kind", KINDS), ("result", RESULTS)
    ):
        value = root.get(field)
        if not isinstance(value, str) or value not in allowed:
            errors.append(f"{field} has an unsupported value")

    source = obj(root.get("source"), "source", {"repository", "commit"})
    artifact = obj(root.get("artifact"), "artifact", {"format", "version", "sha256"})
    client = obj(
        root.get("client"), "client",
        {"name", "version", "runtime", "entitlement"},
    )
    protocol = obj(
        root.get("protocol"), "protocol",
        {"transport", "era", "version", "server_version"},
    )
    review = obj(
        root.get("review"), "review",
        {"author", "reviewer", "status", "evidence"},
    )
    checks = obj(root.get("checks"), "checks", set(CHECKS))

    for container, field, size, label in (
        (source, "commit", 40, "source.commit"),
        (artifact, "sha256", 64, "artifact.sha256"),
    ):
        value = container.get(field)
        if value is not None and (
            not isinstance(value, str)
            or re.fullmatch(rf"[0-9a-f]{{{size}}}", value) is None
        ):
            errors.append(f"{label} must be a full lowercase digest or null")
    for value, label in (
        (source.get("repository"), "source.repository"),
        (artifact.get("version"), "artifact.version"),
        (client.get("name"), "client.name"),
        (client.get("version"), "client.version"),
        (client.get("entitlement"), "client.entitlement"),
        (protocol.get("server_version"), "protocol.server_version"),
    ):
        if value is not None and not _nonempty(value):
            errors.append(f"{label} must be a non-empty string or null")
    if not _member(artifact.get("format"), FORMATS):
        errors.append("artifact.format is unsupported")
    surface = root.get("surface")
    artifact_format = artifact.get("format")
    if _member(surface, SURFACES) and _member(artifact_format, FORMATS):
        if surface.endswith("_plugin") and artifact_format == "mcp_configuration":
            errors.append("plugin surfaces require a portable or client-specific package")
        elif surface.endswith("_mcp") and artifact_format != "mcp_configuration":
            errors.append("direct MCP surfaces require mcp_configuration")
    if client.get("runtime") is not None and not _member(
        client.get("runtime"), {"local", "hosted"}
    ):
        errors.append("client.runtime is unsupported")
    if protocol.get("transport") is not None and not _member(
        protocol.get("transport"), TRANSPORTS
    ):
        errors.append("protocol.transport is unsupported")
    if protocol.get("era") is not None and not _member(
        protocol.get("era"), {"modern", "legacy"}
    ):
        errors.append("protocol.era must be modern, legacy or null")

    version = protocol.get("version")
    if version is not None:
        try:
            if not isinstance(version, str) or len(version) != 10:
                raise ValueError
            parsed = datetime.strptime(version, "%Y-%m-%d").date()
            if parsed.isoformat() != version:
                raise ValueError
            era = protocol.get("era")
            if era == "modern" and version < "2026-07-28":
                errors.append("modern protocol requires revision 2026-07-28 or later")
            if era == "legacy" and version > "2025-11-25":
                errors.append("legacy protocol requires revision 2025-11-25 or earlier")
        except ValueError:
            errors.append("protocol.version must be a calendar date or null")
    if (version is None) != (protocol.get("era") is None):
        errors.append("protocol.version and protocol.era must be known together")

    observed = root.get("observed_at")
    if observed is not None:
        try:
            if not isinstance(observed, str):
                raise ValueError
            parsed_time = datetime.fromisoformat(observed.replace("Z", "+00:00"))
            if parsed_time.tzinfo is None or parsed_time.utcoffset() is None:
                raise ValueError
        except ValueError:
            errors.append("observed_at must include an explicit timezone or be null")

    for name in CHECKS:
        check = obj(
            checks.get(name), f"checks.{name}", {"status", "evidence", "reason"}
        )
        status = check.get("status")
        if not isinstance(status, str) or status not in STATUSES:
            errors.append(f"checks.{name}.status is unsupported")
        evidence = check.get("evidence")
        if evidence is not None and not _nonempty(evidence):
            errors.append(f"checks.{name}.evidence must be a reference or null")
        reason = check.get("reason")
        if reason is not None and not _nonempty(reason):
            errors.append(f"checks.{name}.reason must be text or null")
        if _member(status, {"pass", "fail"}) and not _known(evidence):
            errors.append(f"checks.{name} needs evidence for {status}")
        if _member(status, {"blocked", "unknown", "not_applicable"}) and not _nonempty(reason):
            errors.append(f"checks.{name} needs a reason for {status}")

    if not _member(review.get("status"), {"accepted", "changes_requested", "unknown"}):
        errors.append("review.status is unsupported")
    for name in ("author", "reviewer", "evidence"):
        value = review.get(name)
        if value is not None and not _nonempty(value):
            errors.append(f"review.{name} must be text or null")
    if review.get("status") == "accepted":
        if not all(_known(review.get(k)) for k in ("author", "reviewer", "evidence")):
            errors.append("accepted review needs author, reviewer and evidence")
        elif _text_key(review["author"]) == _text_key(review["reviewer"]):
            errors.append("accepted review must be independent of the author")

    complete = require_complete or root.get("result") == "verified"
    if complete:
        if root.get("result") != "verified":
            errors.append("complete gate requires result=verified")
        if root.get("kind") != "actual_client":
            errors.append("complete gate requires actual_client evidence")
        if any(
            not isinstance(checks.get(name), dict)
            or checks[name].get("status") != "pass"
            for name in CHECKS
        ):
            errors.append("complete gate requires every check to pass")
        for value, label in (
            (source.get("repository"), "source.repository"),
            (source.get("commit"), "source.commit"),
            (artifact.get("version"), "artifact.version"),
            (artifact.get("sha256"), "artifact.sha256"),
            (client.get("name"), "client.name"),
            (client.get("version"), "client.version"),
            (client.get("runtime"), "client.runtime"),
            (client.get("entitlement"), "client.entitlement"),
            (protocol.get("transport"), "protocol.transport"),
            (protocol.get("era"), "protocol.era"),
            (protocol.get("version"), "protocol.version"),
            (protocol.get("server_version"), "protocol.server_version"),
            (observed, "observed_at"),
        ):
            if not _known(value):
                errors.append(f"complete gate requires known {label}")
        runtime = client.get("runtime")
        if isinstance(surface, str) and _member(runtime, {"local", "hosted"}):
            if not surface.startswith(runtime + "_"):
                errors.append("surface and client runtime disagree")
        if review.get("status") != "accepted":
            errors.append("complete gate requires an independent accepted review")
    if root.get("result") == "not_applicable" and not any(
        isinstance(checks.get(name), dict)
        and checks[name].get("status") == "not_applicable"
        for name in CHECKS
    ):
        errors.append("not_applicable result needs a justified not_applicable check")
    return errors


def _pairs(pairs: list[tuple[str, object]]) -> dict:
    output = {}
    for key, value in pairs:
        if key in output:
            raise ValueError("duplicate JSON object key")
        output[key] = value
    return output


def _constant(_: str) -> None:
    raise ValueError("non-finite JSON number")


def read_receipt(path: Path) -> object:
    with path.open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("receipt exceeds byte limit")
    return json.loads(raw, object_pairs_hook=_pairs, parse_constant=_constant)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("receipt", type=Path)
    parser.add_argument(
        "--require-complete", action="store_true",
        help="require reviewed actual-client evidence for every acceptance check",
    )
    args = parser.parse_args(argv)
    try:
        errors = validate(read_receipt(args.receipt), require_complete=args.require_complete)
    except (OSError, UnicodeError, ValueError, RecursionError) as exc:
        print(f"Invalid receipt: {type(exc).__name__}", file=sys.stderr)
        return 2
    if errors:
        for error in errors:
            print(error, file=sys.stderr)
        return 1
    print("Receipt structure and claim consistency valid; evidence not authenticated.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
