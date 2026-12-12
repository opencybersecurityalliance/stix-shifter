from datetime import datetime, timezone
import json

import pytest

from stix_shifter_utils.modules.base.stix_translation.base_query_translator import BaseQueryTranslator
from stix_shifter_utils.stix_translation.src.patterns.parser import generate_query


@pytest.fixture
def translator(tmp_path):
    mapping_dir = tmp_path / "json"
    mapping_dir.mkdir()
    for filename in ("from_stix_map.json", "operators.json"):
        (mapping_dir / filename).write_text(json.dumps({}), encoding="utf-8")
    return BaseQueryTranslator(
        {"time_range": 5, "validate_pattern": True}, "default", str(tmp_path)
    )


@pytest.mark.parametrize("literal, expected", [("true", True), ("false", False)])
@pytest.mark.parametrize("operator", ["=", "!=", "NOT ="])
def test_boolean_comparison(translator, literal, expected, operator):
    parsed = translator.parse_query(
        f"[email-message:is_multipart {operator} {literal}]"
    )["parsed_stix"]

    assert parsed == [{
        "attribute": "email-message:is_multipart",
        "comparison_operator": operator,
        "value": expected,
    }]
    assert parsed[0]["value"] is expected


@pytest.mark.parametrize(
    "literals, expected", [("true, false", [True, False]), ("false, true", [False, True])]
)
def test_boolean_set(translator, literals, expected):
    pattern = f"[email-message:is_multipart IN ({literals})]"
    values = generate_query(pattern).expression.comparison_expression.value.values
    assert values == expected
    assert all(type(value) is bool for value in values)

    parsed = translator.parse_query(pattern)["parsed_stix"]

    assert parsed == [{
        "attribute": "email-message:is_multipart",
        "comparison_operator": "IN",
        "value": [str(value) for value in expected],
    }]


def test_boolean_and_string_comparisons(translator):
    parsed = translator.parse_query(
        "[email-message:is_multipart = true AND email-message:subject = 'Status']"
    )["parsed_stix"]

    values = {item["attribute"]: item["value"] for item in parsed}
    assert len(parsed) == 2
    assert values["email-message:is_multipart"] is True
    assert values["email-message:subject"] == "Status"


@pytest.mark.parametrize(
    "attribute, literal, expected",
    [
        ("file:size", "42", 42),
        ("x-example:ratio", "1.5", 1.5),
        ("email-message:subject", "'true'", "true"),
        ("email-message:subject", "'false'", "false"),
        ("file:created", "t'2026-01-01T00:00:00Z'", datetime(2026, 1, 1, tzinfo=timezone.utc)),
    ],
)
def test_other_literals_keep_their_types(translator, attribute, literal, expected):
    parsed = translator.parse_query(f"[{attribute} = {literal}]")["parsed_stix"]

    assert parsed == [{
        "attribute": attribute,
        "comparison_operator": "=",
        "value": expected,
    }]
    assert type(parsed[0]["value"]) is type(expected)
