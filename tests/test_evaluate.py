import json
import unittest

from src.evaluate import (
    evaluate_single_output,
    render_markdown_table,
    summarize_version,
)


class TestEvaluateLogJson(unittest.TestCase):
    def setUp(self) -> None:
        self.expected_normal = {
            "timestamp": "2026-10-14T08:12:45.321Z",
            "level": "ERROR",
            "service": "payment-service",
            "error_code": "ERR_GATEWAY_TIMEOUT",
            "retryable": True,
        }
        self.expected_edge = {
            "timestamp": None,
            "level": "UNKNOWN",
            "service": None,
            "error_code": None,
            "retryable": False,
        }

    def test_valid_exact_json_passes_all_checks(self) -> None:
        raw = json.dumps(self.expected_normal)
        res = evaluate_single_output(raw, self.expected_normal)
        self.assertTrue(res["json_parse_ok"])
        self.assertTrue(res["schema_valid"])
        self.assertTrue(res["exact_match"])
        self.assertEqual(res["matched_field_count"], 5)
        self.assertEqual(res["errors"], [])

    def test_markdown_fenced_json_fails_strict_json_loads(self) -> None:
        raw = f"```json\n{json.dumps(self.expected_normal)}\n```"
        res = evaluate_single_output(raw, self.expected_normal)
        self.assertFalse(res["json_parse_ok"])
        self.assertFalse(res["schema_valid"])
        self.assertFalse(res["exact_match"])
        self.assertEqual(res["matched_field_count"], 0)
        self.assertTrue(any("json.loads" in err for err in res["errors"]))

    def test_extra_or_missing_keys_fail_schema(self) -> None:
        bad = dict(self.expected_normal)
        bad["message"] = "extra field"
        res = evaluate_single_output(json.dumps(bad), self.expected_normal)
        self.assertTrue(res["json_parse_ok"])
        self.assertFalse(res["schema_valid"])
        self.assertFalse(res["exact_match"])

    def test_string_boolean_retryable_fails_schema_and_field_match(self) -> None:
        bad = dict(self.expected_normal)
        bad["retryable"] = "true"
        res = evaluate_single_output(json.dumps(bad), self.expected_normal)
        self.assertTrue(res["json_parse_ok"])
        self.assertFalse(res["schema_valid"])
        self.assertFalse(res["field_matches"]["retryable"])
        self.assertEqual(res["matched_field_count"], 4)

    def test_invalid_level_enum_fails_schema(self) -> None:
        bad = dict(self.expected_edge)
        bad["level"] = "CRITICAL"
        res = evaluate_single_output(json.dumps(bad), self.expected_edge)
        self.assertTrue(res["json_parse_ok"])
        self.assertFalse(res["schema_valid"])
        self.assertFalse(res["field_matches"]["level"])

    def test_edge_case_null_fields_pass_exact_match(self) -> None:
        raw = json.dumps(self.expected_edge)
        res = evaluate_single_output(raw, self.expected_edge)
        self.assertTrue(res["json_parse_ok"])
        self.assertTrue(res["schema_valid"])
        self.assertTrue(res["exact_match"])
        self.assertEqual(res["matched_field_count"], 5)

    def test_summarize_version_and_markdown_table(self) -> None:
        r1 = evaluate_single_output(json.dumps(self.expected_normal), self.expected_normal)
        r1["category"] = "normal"
        r2 = evaluate_single_output("not json", self.expected_edge)
        r2["category"] = "edge_case"

        summary = summarize_version("V1", [r1, r2])
        self.assertEqual(summary["total_samples"], 2)
        self.assertEqual(summary["json_parse_pass"], 1)
        self.assertEqual(summary["schema_valid_pass"], 1)
        self.assertEqual(summary["exact_match_pass"], 1)
        self.assertEqual(summary["total_fields_correct"], 5)
        self.assertEqual(summary["field_accuracy_rate"], 50.0)
        self.assertEqual(summary["edge_case_exact_pass"], 0)
        self.assertEqual(summary["edge_case_total"], 1)

        md = render_markdown_table([summary])
        self.assertIn("| V1 |", md)
        self.assertIn("1/2 (50.0%)", md)


if __name__ == "__main__":
    unittest.main()
