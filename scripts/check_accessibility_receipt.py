#!/usr/bin/env python3
"""Validate a scoped accessibility record, not the accessibility of a product.

No browser, network, application code or external evidence is executed here.
Use --require-complete only as one evidence gate, alongside independent review.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
import unicodedata
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit

CONTRACT = Path(__file__).resolve().parents[1] / "contracts/accessibility-v1.json"
RESULTS = ("pass", "fail", "unknown", "blocked", "not_applicable")
SHA = re.compile(r"^[0-9a-f]{40}$")
DIGEST = re.compile(r"^[0-9a-f]{64}$")
REPO = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
TARGETS = ("source_only", "local", "preview", "production", "unknown")
MAX_JSON_BYTES = 1024 * 1024
UNKNOWN_METADATA = (
    "unknown", "unverified", "not tested", "not observed", "unavailable",
    "not available", "not known", "pending", "tbd", "todo", "n/a", "na",
    "none", "null", "?", "неизвестно", "не проверено", "нет данных",
)


def reject_constant(_value: str) -> None:
    raise ValueError("non-finite JSON number")


def unique_object(pairs: list[tuple[str, object]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON object key")
        result[key] = value
    return result


def read_json(path: Path) -> object:
    with path.open("rb") as stream:
        content = stream.read(MAX_JSON_BYTES + 1)
    if len(content) > MAX_JSON_BYTES:
        raise ValueError("JSON exceeds size limit")
    return json.loads(
        content.decode("utf-8"),
        object_pairs_hook=unique_object,
        parse_constant=reject_constant,
    )


def nonempty(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def known(value: object) -> bool:
    """Reject explicit missing-data labels; this does not verify authenticity."""
    if not nonempty(value):
        return False
    normalized = " ".join(unicodedata.normalize("NFKC", value).casefold().replace("_", " ").split())
    return not any(
        normalized == label or (
            normalized.startswith(label) and not normalized[len(label)].isalnum()
        )
        for label in UNKNOWN_METADATA
    )


def exact_hash(value: object, pattern: re.Pattern) -> bool:
    return isinstance(value, str) and pattern.fullmatch(value) is not None


def number(value: object) -> bool:
    # JSON integers are finite without conversion to a machine float. The
    # measurement's range check below rejects large values without overflow.
    return type(value) is int or (isinstance(value, float) and math.isfinite(value))


def timestamp(value: object) -> bool:
    if not isinstance(value, str):
        return False
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return parsed.tzinfo is not None and parsed.utcoffset() is not None
    except ValueError:
        return False


def validate(receipt: object) -> tuple[list[str], dict]:
    contract = read_json(CONTRACT)
    rules = {item["id"]: item for item in contract["checks"]}
    errors: list[str] = []
    counts = dict.fromkeys(RESULTS, 0)
    summary = {
        "status": "INVALID",
        "counts": counts,
        "revision_match": "unknown",
        "full_wcag_coverage": "unknown",
        "evidence_verified": False,
        "scope": "declared check records only",
    }
    if not isinstance(receipt, dict):
        return ["receipt must be a JSON object"], summary

    def require(condition: bool, message: str) -> None:
        if not condition:
            errors.append(message)

    require(type(receipt.get("schema_version")) is int and receipt["schema_version"] == 1, "schema_version must be 1")
    require(receipt.get("contract_version") == contract["contract_version"], "contract_version does not match")
    require(receipt.get("record_type") in ("observation", "fixture"), "record_type must be observation or fixture")
    for key in ("subject", "observed", "environment"):
        require(isinstance(receipt.get(key), dict), key + " must be an object")
    if errors:
        return errors, summary
    subject, observed, environment = (receipt[key] for key in ("subject", "observed", "environment"))
    kind = subject.get("kind")
    require(kind in ("web", "cli"), "subject.kind must be web or cli")
    if kind not in ("web", "cli"):
        return errors, summary
    require(isinstance(subject.get("repository"), str) and REPO.fullmatch(subject["repository"]) is not None, "subject.repository must be owner/name")
    require(nonempty(subject.get("surface")), "subject.surface is required")
    require(nonempty(subject.get("journey")), "subject.journey is required")
    for prefix, obj in (("subject", subject), ("observed", observed)):
        require(obj.get("source_sha") is None or exact_hash(obj["source_sha"], SHA), prefix + ".source_sha must be null or a full lowercase commit SHA")
        require(obj.get("version") is None or nonempty(obj["version"]), prefix + ".version must be null or nonempty")
    require(observed.get("target") in TARGETS, "observed.target is invalid")
    require(observed.get("artifact_sha256") is None or exact_hash(observed["artifact_sha256"], DIGEST), "observed.artifact_sha256 must be null or a SHA-256 digest")
    require(observed.get("at") is None or timestamp(observed["at"]), "observed.at must be null or a timezone-qualified timestamp")
    if observed.get("url") is not None:
        try:
            if not isinstance(observed["url"], str):
                raise TypeError("URL must be a string")
            url = urlsplit(observed["url"])
            valid_url = url.scheme in ("http", "https") and bool(url.hostname) and url.username is None and url.password is None
        except (TypeError, ValueError):
            valid_url = False
        require(valid_url, "observed.url must be an HTTP(S) URL without credentials")
    if exact_hash(subject.get("source_sha"), SHA) and exact_hash(observed.get("source_sha"), SHA):
        summary["revision_match"] = "match" if subject["source_sha"] == observed["source_sha"] else "mismatch"

    checks = receipt.get("checks")
    if not isinstance(checks, list):
        return errors + ["checks must be an array"], summary
    seen: set[str] = set()
    exercised = False
    for index, check in enumerate(checks):
        prefix = "checks[" + str(index) + "]"
        if not isinstance(check, dict):
            errors.append(prefix + " must be an object")
            continue
        check_id = check.get("id")
        if not isinstance(check_id, str) or check_id not in rules:
            errors.append(prefix + ".id is not in the contract")
            continue
        if check_id in seen:
            errors.append(prefix + ".id is duplicated")
            continue
        seen.add(check_id)
        rule = rules[check_id]
        result = check.get("result")
        if result not in RESULTS:
            errors.append(prefix + ".result is invalid")
            continue
        counts[result] += 1
        applies = kind in rule["kinds"]
        require(applies or result == "not_applicable", prefix + " is outside this kind and must be not_applicable")
        evidence = check.get("evidence")
        require(isinstance(evidence, list), prefix + ".evidence must be an array")
        if isinstance(evidence, list):
            for item in evidence:
                require(isinstance(item, dict) and nonempty(item.get("reference")) and exact_hash(item.get("sha256"), DIGEST), prefix + ".evidence needs a reference and SHA-256")
        if result in ("pass", "fail"):
            exercised = True
            require(check.get("method") in rule["methods"].get(kind, []), prefix + ".method cannot establish this check")
            require(isinstance(evidence, list) and bool(evidence), prefix + " requires observation evidence")
            require(nonempty(check.get("reason")), prefix + ".reason must state the observed result")
        elif result == "not_applicable":
            require(not applies or rule["allow_na"], prefix + " cannot be marked not_applicable for this kind")
            require(nonempty(check.get("reason")), prefix + ".reason must explain non-applicability")
            require(check.get("method") == "none", prefix + ".method must be none for not_applicable")
            if applies:
                require(isinstance(evidence, list) and bool(evidence), prefix + " needs evidence for the applicability decision")
        else:
            require(check.get("method") == "none", prefix + ".method must be none for unknown/blocked")
            require(nonempty(check.get("reason")), prefix + ".reason must identify the missing observation or blocker")

        if result in ("pass", "fail"):
            method = check.get("method")
            if method in ("browser", "browser-keyboard", "viewport-emulation", "browser-menu"):
                require(known(environment.get("browser")) and known(environment.get("browser_version")), prefix + " requires the actual browser and version")
            if method == "terminal":
                require(known(environment.get("terminal")), prefix + " requires the actual terminal/runtime")
            if method == "screen-reader":
                require(environment.get("screen_reader") == "VoiceOver", prefix + " requires actual VoiceOver")
                require(known(environment.get("screen_reader_version")), prefix + " requires the VoiceOver/OS-bundled version")
                require(environment.get("os") in ("macOS", "iOS", "iPadOS"), prefix + " requires the actual Apple OS")
                if kind == "web":
                    require(known(environment.get("browser")) and known(environment.get("browser_version")), prefix + " requires the actual browser and version")
                else:
                    require(known(environment.get("terminal")), prefix + " requires the actual terminal/runtime")
        if result == "pass":
            measurements = check.get("measurements", {})
            if not isinstance(measurements, dict):
                errors.append(prefix + ".measurements must be an object")
                measurements = {}
            if check_id == "browser_zoom":
                require(measurements.get("zoom_percent") == 200, prefix + " requires observed browser-menu 200%")
            if check_id == "reflow":
                width = measurements.get("viewport_width_css_px")
                require(number(width) and 0 < width <= 320, prefix + " requires a measured viewport of at most 320 CSS pixels")

    missing = sorted(set(rules) - seen)
    require(not missing, "missing check IDs: " + ", ".join(missing))
    if exercised:
        require(exact_hash(observed.get("source_sha"), SHA), "observed.source_sha is required for executed checks")
        require(exact_hash(observed.get("artifact_sha256"), DIGEST), "observed.artifact_sha256 is required for executed checks")
        require(timestamp(observed.get("at")), "observed.at is required for executed checks")
        require(observed.get("target") in ("local", "preview", "production"), "executed checks need a consumer target, not source_only")
        require(known(environment.get("os")) and known(environment.get("os_version")), "actual OS and version are required for executed checks")
        require(known(environment.get("locale")), "actual locale is required for executed checks")
        if kind == "web":
            require(nonempty(observed.get("url")), "web observations require the tested URL")
    if not errors:
        complete = counts["fail"] == 0 and counts["unknown"] == 0 and counts["blocked"] == 0
        matched = summary["revision_match"] == "match"
        summary["status"] = "READY_FOR_REVIEW" if complete and matched and receipt["record_type"] == "observation" else "INCOMPLETE"
    return errors, summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("receipt", type=Path)
    parser.add_argument("--require-complete", action="store_true", help="fail unless all applicable records pass and the observed revision matches")
    args = parser.parse_args(argv)
    try:
        receipt = read_json(args.receipt)
        errors, summary = validate(receipt)
    except (OSError, UnicodeError, ValueError, KeyError, TypeError, RecursionError) as exc:
        print(json.dumps({"status": "INVALID", "error": type(exc).__name__ + ": invalid or unreadable receipt/contract"}))
        return 2
    print(json.dumps({**summary, "errors": errors}, sort_keys=True))
    if errors:
        return 2
    return 1 if args.require_complete and summary["status"] != "READY_FOR_REVIEW" else 0


if __name__ == "__main__":
    raise SystemExit(main())
