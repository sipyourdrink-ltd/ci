"""Guard against false completion claims; no external client is exercised."""

from __future__ import annotations

import copy
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "check_agent_plugin_receipt.py"
SPEC = importlib.util.spec_from_file_location("receipt_checker", SCRIPT)
assert SPEC is not None and SPEC.loader is not None
checker = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(checker)
FIXTURE = ROOT / "fixtures" / "agent-plugin-receipts" / "documented-only.json"


def example_claim() -> dict:
    """Fabricated, in-memory declaration for validator tests, never a receipt."""
    claim = json.loads(FIXTURE.read_text())
    claim.update(kind="actual_client", result="verified")
    claim["source"]["commit"] = "a" * 40
    claim["artifact"].update(version="1.2.3", sha256="b" * 64)
    claim["client"].update(version="2.3.4", entitlement="Existing test entitlement")
    claim["protocol"].update(
        era="modern", version="2026-07-28", server_version="3.4.5"
    )
    claim["observed_at"] = "2026-12-14T12:00:00+02:00"
    for name, check in claim["checks"].items():
        check.update(status="pass", evidence=f"https://example.invalid/{name}", reason=None)
    claim["review"].update(
        author="Example author", reviewer="Example reviewer", status="accepted",
        evidence="https://example.invalid/review",
    )
    return claim


class ClaimBoundaryTests(unittest.TestCase):
    def test_documentation_is_valid_bookkeeping_but_never_complete(self):
        receipt = checker.read_receipt(FIXTURE)
        self.assertEqual(checker.validate(receipt), [])
        self.assertTrue(checker.validate(receipt, require_complete=True))

    def test_nonclient_evidence_cannot_claim_verified_even_without_cli_gate(self):
        for kind in ("documentation", "protocol_harness", "fixture"):
            with self.subTest(kind=kind):
                claim = example_claim()
                claim["kind"] = kind
                self.assertTrue(checker.validate(claim))

    def test_consistent_declaration_is_not_evidence_authentication(self):
        # All values are fabricated; a reviewer still has to verify their truth.
        self.assertEqual(checker.validate(example_claim(), require_complete=True), [])

    def test_unknown_required_coverage_cannot_be_a_complete_receipt(self):
        for name in checker.CHECKS:
            with self.subTest(check=name):
                claim = example_claim()
                claim["checks"][name].update(
                    status="unknown", evidence=None, reason="No observation"
                )
                self.assertTrue(checker.validate(claim))

    def test_unknown_metadata_does_not_become_verified_by_filling_in_a_word(self):
        for container, field in (
            ("artifact", "version"), ("client", "version"),
            ("client", "entitlement"), ("protocol", "server_version"),
        ):
            with self.subTest(field=f"{container}.{field}"):
                claim = example_claim()
                claim[container][field] = "unknown"
                self.assertTrue(checker.validate(claim))

    def test_complete_metadata_rejects_explicit_missing_labels_and_reasons(self):
        labels = (
            "not   tested", "unknown (device unavailable)", "not observed",
            "pending", "pending: operator receipt", "unavailable — device offline",
            "awaiting operator receipt", "missing (not recorded)", "not yet verified",
            "ＮＯＴ\u00a0\u2003ＴＥＳＴＥＤ", "ＵＮＫＮＯＷＮ (device unavailable)",
            "not\u200b observed", "not_tested", "n / a",
            "null", "TBD", "TODO: fill after trial", "?", "NA", "неизвестно", "не проверено",
        )
        for container, field in (
            ("artifact", "version"), ("client", "version"),
            ("client", "entitlement"), ("protocol", "server_version"),
        ):
            for label in labels:
                with self.subTest(field=f"{container}.{field}", label=label):
                    claim = example_claim()
                    claim[container][field] = label
                    self.assertIn(
                        f"complete gate requires known {container}.{field}",
                        checker.validate(claim, require_complete=True),
                    )

    def test_observed_versions_and_entitlement_survive_missing_label_detection(self):
        claim = example_claim()
        claim["artifact"]["version"] = "v2.0.0-rc.1"
        claim["client"]["version"] = "2026.12.14 (build 42)"
        claim["protocol"]["server_version"] = "4.0.4+build.5"
        claim["client"]["entitlement"] = "Existing Team subscription; operator access confirmed"
        claim["checks"]["recovery"]["evidence"] = "receipts/pending-response-recovery.json"
        claim["review"]["reviewer"] = "Nonebot"
        self.assertEqual(checker.validate(claim, require_complete=True), [])

    def test_honest_partial_unknown_metadata_remains_valid_bookkeeping(self):
        receipt = checker.read_receipt(FIXTURE)
        receipt["client"].update(
            version="unknown (device unavailable)", entitlement="pending: access review"
        )
        receipt["artifact"]["version"] = "not   tested"
        receipt["protocol"]["server_version"] = "not observed"
        self.assertEqual(checker.validate(receipt), [])
        self.assertTrue(checker.validate(receipt, require_complete=True))

    def test_operator_and_reviewer_references_cannot_be_pending_labels(self):
        labels = ("not   observed", "pending (operator receipt)", "ＵＮＫＮＯＷＮ")
        for label in labels:
            with self.subTest(operator_evidence=label):
                claim = example_claim()
                claim["checks"]["source_to_runtime"]["evidence"] = label
                self.assertIn(
                    "checks.source_to_runtime needs evidence for pass", checker.validate(claim)
                )
            for field in ("author", "reviewer", "evidence"):
                with self.subTest(review_field=field, label=label):
                    claim = example_claim()
                    claim["review"][field] = label
                    self.assertIn(
                        "accepted review needs author, reviewer and evidence", checker.validate(claim)
                    )

    def test_passed_check_requires_real_reference_not_placeholder(self):
        for evidence in (None, "", "unknown", "not tested"):
            with self.subTest(evidence=evidence):
                claim = example_claim()
                claim["checks"]["workflow"]["evidence"] = evidence
                self.assertTrue(checker.validate(claim))

    def test_self_review_is_rejected_ignoring_whitespace_and_case(self):
        claim = example_claim()
        claim["review"]["reviewer"] = "  EXAMPLE AUTHOR  "
        self.assertTrue(checker.validate(claim))

    def test_self_review_is_rejected_after_unicode_and_space_normalization(self):
        claim = example_claim()
        claim["review"]["reviewer"] = "ＥＸＡＭＰＬＥ\u00a0  ＡＵＴＨＯＲ\u200b"
        self.assertIn(
            "accepted review must be independent of the author", checker.validate(claim)
        )

    def test_review_still_needed_when_every_check_claims_pass(self):
        claim = example_claim()
        claim["review"]["status"] = "unknown"
        self.assertTrue(checker.validate(claim))

    def test_local_install_cannot_be_claimed_as_cloud_trial(self):
        claim = example_claim()
        claim["client"]["runtime"] = "local"
        self.assertTrue(checker.validate(claim))

    def test_direct_mcp_configuration_does_not_prove_plugin_installation(self):
        for surface, artifact_format in (
            ("hosted_plugin", "mcp_configuration"),
            ("local_plugin", "mcp_configuration"),
            ("hosted_mcp", "agent_plugins_1.0.0"),
            ("local_mcp", "client_specific"),
        ):
            with self.subTest(surface=surface, artifact_format=artifact_format):
                claim = example_claim()
                claim["surface"] = surface
                claim["client"]["runtime"] = surface.split("_")[0]
                claim["artifact"]["format"] = artifact_format
                self.assertTrue(checker.validate(claim))
        claim = example_claim()
        claim["surface"] = "local_mcp"
        claim["client"]["runtime"] = "local"
        claim["artifact"]["format"] = "mcp_configuration"
        claim["protocol"]["transport"] = "stdio"
        self.assertEqual(checker.validate(claim, require_complete=True), [])

    def test_source_and_artifact_identity_must_be_full_digests(self):
        for container, field, value in (
            ("source", "commit", "abc1234"),
            ("artifact", "sha256", "latest"),
            ("artifact", "sha256", None),
        ):
            with self.subTest(field=field, value=value):
                claim = example_claim()
                claim[container][field] = value
                self.assertTrue(checker.validate(claim))

    def test_legacy_and_modern_protocols_are_not_interchangeable(self):
        claim = example_claim()
        claim["protocol"].update(era="legacy", version="2025-11-25")
        self.assertEqual(checker.validate(claim), [])
        claim["protocol"]["era"] = "modern"
        self.assertTrue(checker.validate(claim))
        claim["protocol"].update(era="legacy", version="2026-07-28")
        self.assertTrue(checker.validate(claim))

    def test_ambiguous_observation_time_and_noncalendar_revision_are_rejected(self):
        claim = example_claim()
        claim["observed_at"] = "2026-12-14T12:00:00"
        self.assertTrue(checker.validate(claim))
        claim = example_claim()
        claim["protocol"]["version"] = "2026-02-30"
        self.assertTrue(checker.validate(claim))

    def test_nonapplicability_requires_a_stated_reason(self):
        receipt = checker.read_receipt(FIXTURE)
        receipt["result"] = "not_applicable"
        self.assertTrue(checker.validate(receipt))
        receipt["checks"]["discovery"].update(
            status="not_applicable", reason="This package only contains skills"
        )
        self.assertEqual(checker.validate(receipt), [])
        self.assertTrue(checker.validate(receipt, require_complete=True))

    def test_misspelled_or_missing_checks_cannot_silently_disappear(self):
        claim = example_claim()
        claim["checks"]["worklfow"] = claim["checks"].pop("workflow")
        self.assertTrue(checker.validate(claim))


class InputBoundaryTests(unittest.TestCase):
    def test_wrong_nested_json_types_are_validation_errors_not_exceptions(self):
        paths = (
            ("surface",), ("kind",), ("result",), ("source",),
            ("artifact", "format"), ("client", "runtime"),
            ("protocol", "transport"), ("protocol", "era"),
            ("protocol", "version"), ("review", "status"),
            ("checks", "workflow"), ("checks", "workflow", "status"),
        )
        for path in paths:
            for value in ([], {}, True, 7):
                with self.subTest(path=path, value=value):
                    claim = example_claim()
                    target = claim
                    for part in path[:-1]:
                        target = target[part]
                    target[path[-1]] = copy.deepcopy(value)
                    self.assertTrue(checker.validate(claim))

    def test_duplicate_fields_and_nonfinite_numbers_are_rejected_at_parse(self):
        for data in (
            b'{"kind":"fixture","kind":"actual_client"}',
            b'{"value":NaN}', b'{"value":Infinity}',
        ):
            with self.subTest(data=data), tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "receipt.json"
                path.write_bytes(data)
                with self.assertRaises(ValueError):
                    checker.read_receipt(path)

    def test_receipt_size_is_bounded(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "receipt.json"
            path.write_bytes(b" " * (checker.MAX_BYTES + 1))
            with self.assertRaises(ValueError):
                checker.read_receipt(path)

    def test_cli_distinguishes_bookkeeping_completion_and_unreadable_input(self):
        base = [sys.executable, str(SCRIPT), str(FIXTURE)]
        partial = subprocess.run(base, capture_output=True, text=True, check=False)
        self.assertEqual(partial.returncode, 0)
        self.assertIn("evidence not authenticated", partial.stdout)
        complete = subprocess.run(
            base + ["--require-complete"], capture_output=True, text=True, check=False
        )
        self.assertEqual(complete.returncode, 1)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "receipt.json"
            path.write_text('{"private payload deliberately omitted from errors":')
            invalid = subprocess.run(
                [sys.executable, str(SCRIPT), str(path)],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(invalid.returncode, 2)
            self.assertNotIn("private payload", invalid.stderr)


if __name__ == "__main__":
    unittest.main()
