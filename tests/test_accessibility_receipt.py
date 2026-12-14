"""Synthetic record tests. These are not product or assistive-technology observations."""
from __future__ import annotations

import contextlib
import copy
import hashlib
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "check_accessibility_receipt", ROOT / "scripts/check_accessibility_receipt.py"
)
assert SPEC and SPEC.loader
checker = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(checker)
CONTRACT = checker.read_json(ROOT / "contracts/accessibility-v1.json")
EXAMPLE = ROOT / "fixtures/accessibility/receipt.example.json"
SYNTHETIC_DIGEST = hashlib.sha256(b"synthetic validator evidence only").hexdigest()


def record(kind: str = "web") -> dict:
    """Build plausible field shapes solely to exercise the record validator."""
    result = copy.deepcopy(checker.read_json(EXAMPLE))
    result["record_type"] = "observation"
    result["subject"].update(kind=kind, source_sha="a" * 40, version="fixture-version")
    result["observed"].update(
        target="local", source_sha="a" * 40, version="fixture-version",
        artifact_sha256=SYNTHETIC_DIGEST, url="http://127.0.0.1:4173/",
        at="2026-12-14T12:00:00+02:00",
    )
    result["environment"].update(
        os="macOS", os_version="synthetic fixture", browser="Safari",
        browser_version="synthetic fixture", locale="en",
        screen_reader="VoiceOver", screen_reader_version="synthetic fixture",
        terminal="synthetic fixture",
    )
    result["checks"] = []
    for rule in CONTRACT["checks"]:
        applies = kind in rule["kinds"]
        item = {
            "id": rule["id"],
            "result": "pass" if applies else "not_applicable",
            "method": rule["methods"][kind][0] if applies else "none",
            "reason": "Synthetic validator data; no product test was performed." if applies else "Outside this record's kind.",
            "evidence": [{"reference": "synthetic-notes.txt", "sha256": SYNTHETIC_DIGEST}] if applies else [],
        }
        if rule["id"] == "browser_zoom" and applies:
            item["measurements"] = {"zoom_percent": 200}
        if rule["id"] == "reflow" and applies:
            item["measurements"] = {"viewport_width_css_px": 320}
        result["checks"].append(item)
    return result


def case(receipt: dict, check_id: str) -> dict:
    return next(item for item in receipt["checks"] if item["id"] == check_id)


class AccessibilityReceiptTests(unittest.TestCase):
    def assert_invalid(self, receipt: object, phrase: str) -> None:
        errors, summary = checker.validate(receipt)
        self.assertTrue(errors)
        self.assertIn(phrase, "\n".join(errors))
        self.assertEqual(summary["status"], "INVALID")

    def cli(self, receipt: dict, *, require_complete: bool = False) -> tuple[int, dict]:
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "receipt.json"
            path.write_text(json.dumps(receipt), encoding="utf-8")
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                exit_code = checker.main([str(path), *(["--require-complete"] if require_complete else [])])
            return exit_code, json.loads(output.getvalue())

    def test_unknown_example_is_valid_but_not_complete(self):
        receipt = checker.read_json(EXAMPLE)
        errors, summary = checker.validate(receipt)
        self.assertEqual(errors, [])
        self.assertEqual(summary["status"], "INCOMPLETE")
        self.assertEqual(summary["counts"]["unknown"], 12)
        self.assertEqual(summary["counts"]["pass"], 0)
        self.assertEqual(summary["full_wcag_coverage"], "unknown")
        self.assertEqual(self.cli(receipt)[0], 0)
        self.assertEqual(self.cli(receipt, require_complete=True)[0], 1)

    def test_matching_complete_record_is_only_ready_for_independent_review(self):
        exit_code, summary = self.cli(record(), require_complete=True)
        self.assertEqual(exit_code, 0)
        self.assertEqual(summary["status"], "READY_FOR_REVIEW")
        self.assertFalse(summary["evidence_verified"])
        self.assertEqual(summary["full_wcag_coverage"], "unknown")
        self.assertEqual(summary["counts"]["pass"], 12)

    def test_fixture_can_never_satisfy_the_acceptance_gate(self):
        receipt = record()
        receipt["record_type"] = "fixture"
        exit_code, summary = self.cli(receipt, require_complete=True)
        self.assertEqual(exit_code, 1)
        self.assertEqual(summary["status"], "INCOMPLETE")

    def test_old_deployed_revision_remains_a_mismatch_despite_passing_rows(self):
        receipt = record()
        receipt["observed"]["source_sha"] = "b" * 40
        exit_code, summary = self.cli(receipt, require_complete=True)
        self.assertEqual(exit_code, 1)
        self.assertEqual(summary["revision_match"], "mismatch")
        self.assertEqual(summary["counts"]["pass"], 12)

    def test_missing_or_duplicate_cases_cannot_shrink_the_denominator(self):
        receipt = record()
        receipt["checks"].pop(0)
        self.assert_invalid(receipt, "missing check IDs: journey")
        receipt = record()
        receipt["checks"].append(copy.deepcopy(receipt["checks"][0]))
        self.assert_invalid(receipt, "duplicated")

    def test_required_native_checks_cannot_be_waived(self):
        for check_id in ("voiceover", "browser_zoom"):
            with self.subTest(check_id=check_id):
                receipt = record()
                case(receipt, check_id).update(result="not_applicable", method="none", reason="No device available")
                self.assert_invalid(receipt, "cannot be marked not_applicable")

    def test_applicability_exception_needs_both_reason_and_evidence(self):
        receipt = record()
        row = case(receipt, "error_recovery")
        row.update(result="not_applicable", method="none", reason="A scoped static document has no input or retrieval state.")
        self.assertEqual(checker.validate(receipt)[0], [])
        row["evidence"] = []
        self.assert_invalid(receipt, "applicability decision")
        row["reason"] = ""
        self.assert_invalid(receipt, "explain non-applicability")

    def test_no_observation_is_inferred_from_a_source_tree(self):
        receipt = record()
        receipt["observed"]["target"] = "source_only"
        self.assert_invalid(receipt, "consumer target")
        for field in ("source_sha", "artifact_sha256", "at"):
            with self.subTest(field=field):
                receipt = record()
                receipt["observed"][field] = None
                self.assert_invalid(receipt, "observed." + field + " is required")

    def test_success_requires_evidence_and_observed_result(self):
        receipt = record()
        case(receipt, "journey")["evidence"] = []
        self.assert_invalid(receipt, "requires observation evidence")
        receipt = record()
        case(receipt, "journey")["reason"] = ""
        self.assert_invalid(receipt, "state the observed result")

    def test_viewport_scaling_is_not_a_native_zoom_observation(self):
        receipt = record()
        case(receipt, "browser_zoom")["method"] = "viewport-emulation"
        self.assert_invalid(receipt, "method cannot establish")
        receipt = record()
        case(receipt, "browser_zoom")["measurements"] = {"deviceScaleFactor": 2}
        self.assert_invalid(receipt, "browser-menu 200%")

    def test_missing_evidence_labels_cannot_support_passed_native_checks(self):
        for reference in ("unknown", "not   tested", "unknown — unavailable", "not tested; no operator"):
            with self.subTest(reference=reference):
                receipt = record()
                case(receipt, "voiceover")["evidence"][0]["reference"] = reference
                exit_code, summary = self.cli(receipt, require_complete=True)
                self.assertEqual(exit_code, 2)
                self.assertEqual(summary["status"], "INVALID")
                self.assertIn("evidence needs a reference", " ".join(summary["errors"]))
        for reference in ("receipts/voiceover.txt", "https://example.org/receipts/voiceover.txt"):
            with self.subTest(reference=reference):
                receipt = record()
                case(receipt, "voiceover")["evidence"][0]["reference"] = reference
                self.assertEqual(self.cli(receipt, require_complete=True)[0], 0)

    def test_voiceover_requires_its_actual_method_and_environment(self):
        receipt = record()
        case(receipt, "voiceover")["method"] = "browser"
        self.assert_invalid(receipt, "method cannot establish")
        for field, value, expected in (
            ("screen_reader", "accessibility snapshot", "actual VoiceOver"),
            ("screen_reader_version", None, "VoiceOver/OS-bundled version"),
            ("os", "Linux", "actual Apple OS"),
        ):
            with self.subTest(field=field):
                receipt = record()
                receipt["environment"][field] = value
                self.assert_invalid(receipt, expected)

    def test_placeholder_web_environment_cannot_report_ready_for_review(self):
        for field in ("browser", "browser_version", "os_version", "locale"):
            for value in (
                "unknown", " UnVeRiFiEd ", "not   tested", "unknown (device unavailable)",
                "unknown — device unavailable", "not tested; device unavailable", "ｕｎｋｎｏｗｎ",
            ):
                with self.subTest(field=field, value=value):
                    receipt = record()
                    receipt["environment"][field] = value
                    exit_code, summary = self.cli(receipt, require_complete=True)
                    self.assertEqual(exit_code, 2)
                    self.assertEqual(summary["status"], "INVALID")

    def test_placeholder_voiceover_and_cli_environment_are_not_observations(self):
        for kind in ("web", "cli"):
            for field in ("screen_reader_version", *(('terminal',) if kind == "cli" else ())):
                for value in ("unknown", "unverified", "not tested", "N/A"):
                    with self.subTest(kind=kind, field=field, value=value):
                        receipt = record(kind)
                        receipt["environment"][field] = value
                        exit_code, summary = self.cli(receipt, require_complete=True)
                        self.assertEqual(exit_code, 2)
                        self.assertEqual(summary["status"], "INVALID")

    def test_failed_execution_still_requires_known_runtime_metadata(self):
        receipt = record("cli")
        for row in receipt["checks"]:
            if row["result"] == "pass":
                row["result"] = "fail"
        receipt["environment"]["terminal"] = "not tested"
        self.assert_invalid(receipt, "actual terminal/runtime")
        receipt = record()
        receipt["environment"]["os"] = "unknown"
        self.assert_invalid(receipt, "actual OS and version")

    def test_honest_unknown_metadata_remains_valid_when_checks_are_unexecuted(self):
        receipt = checker.read_json(EXAMPLE)
        receipt["environment"] = {field: "unknown" for field in receipt["environment"]}
        errors, summary = checker.validate(receipt)
        self.assertEqual(errors, [])
        self.assertEqual(summary["status"], "INCOMPLETE")
        self.assertEqual(self.cli(receipt, require_complete=True)[0], 1)

    def test_reflow_records_a_real_css_width(self):
        for width in (640, 0, True, None):
            with self.subTest(width=width):
                receipt = record()
                case(receipt, "reflow")["measurements"] = {"viewport_width_css_px": width}
                self.assert_invalid(receipt, "at most 320 CSS pixels")

    def test_cli_has_its_own_methods_and_no_fake_browser_coverage(self):
        receipt = record("cli")
        receipt["observed"]["url"] = None
        receipt["environment"]["browser"] = None
        receipt["environment"]["browser_version"] = None
        errors, summary = checker.validate(receipt)
        self.assertEqual(errors, [])
        self.assertEqual(summary["counts"]["pass"], 6)
        self.assertEqual(summary["counts"]["not_applicable"], 7)
        case(receipt, "plain_output")["method"] = "browser"
        self.assert_invalid(receipt, "method cannot establish")

    def test_large_json_integer_is_an_invalid_measurement_without_traceback(self):
        for width in (10 ** 400, -(10 ** 400)):
            with self.subTest(negative=width < 0):
                receipt = record()
                case(receipt, "reflow")["measurements"] = {"viewport_width_css_px": width}
                stderr = io.StringIO()
                with contextlib.redirect_stderr(stderr):
                    exit_code, summary = self.cli(receipt, require_complete=True)
                self.assertEqual(exit_code, 2)
                self.assertEqual(summary["status"], "INVALID")
                self.assertEqual(stderr.getvalue(), "")
                self.assertIn("at most 320 CSS pixels", " ".join(summary["errors"]))

    def test_fail_and_blocked_results_stay_open(self):
        for result in ("fail", "blocked"):
            with self.subTest(result=result):
                receipt = record()
                row = case(receipt, "journey")
                row["result"] = result
                if result == "blocked":
                    row.update(method="none", evidence=[], reason="Native operator unavailable")
                exit_code, summary = self.cli(receipt, require_complete=True)
                self.assertEqual(exit_code, 1)
                self.assertEqual(summary["counts"][result], 1)

    def test_timezone_and_hashes_are_required_not_short_labels(self):
        for field, value, phrase in (
            ("at", "2026-12-14T12:00:00", "timestamp"),
            ("source_sha", "abc123", "full lowercase commit SHA"),
            ("artifact_sha256", "sha256:abcd", "SHA-256 digest"),
        ):
            with self.subTest(field=field):
                receipt = record()
                receipt["observed"][field] = value
                self.assert_invalid(receipt, phrase)

    def test_invalid_url_types_and_credentials_are_rejected(self):
        for url in ([], "file:///tmp/fixture", "https://fixture:example@localhost/"):
            with self.subTest(url=url):
                receipt = record()
                receipt["observed"]["url"] = url
                self.assert_invalid(receipt, "HTTP(S) URL without credentials")

    def test_malformed_root_kind_and_boolean_version_do_not_pass(self):
        self.assert_invalid([], "JSON object")
        receipt = record()
        receipt["subject"]["kind"] = []
        self.assert_invalid(receipt, "must be web or cli")
        receipt = record()
        receipt["schema_version"] = True
        self.assert_invalid(receipt, "schema_version")

    def test_duplicate_keys_and_nonfinite_json_are_rejected_at_input(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "receipt.json"
            for content in ('{"checks": [], "checks": []}', '{"value": NaN}', '{"value": Infinity}'):
                with self.subTest(content=content):
                    path.write_text(content, encoding="utf-8")
                    with self.assertRaises(ValueError):
                        checker.read_json(path)

    def test_oversized_and_deep_json_return_sanitized_invalid_without_traceback(self):
        marker = "PRIVATE_INPUT_MUST_NOT_BE_ECHOED"
        contents = (
            json.dumps({"private": marker, "padding": "x" * checker.MAX_JSON_BYTES}),
            "[" * 2000 + json.dumps(marker) + "]" * 2000,
        )
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "receipt.json"
            for content in contents:
                with self.subTest(size=len(content)):
                    path.write_text(content, encoding="utf-8")
                    output, errors = io.StringIO(), io.StringIO()
                    with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
                        exit_code = checker.main([str(path), "--require-complete"])
                    self.assertEqual(exit_code, 2)
                    self.assertEqual(json.loads(output.getvalue())["status"], "INVALID")
                    self.assertNotIn(marker, output.getvalue())
                    self.assertEqual(errors.getvalue(), "")


if __name__ == "__main__":
    unittest.main()
