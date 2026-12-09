"""The ### Description section parses whether or not another ### section follows it.

Regression: the draft block is captured without its closing marker, so a
description that was the last section parsed empty and a title-only ticket
was published.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import jira_publish  # noqa: E402
import shipper  # noqa: E402

HEAD = (
    "<!-- JIRA_DRAFT -->\n"
    "<!-- JIRA_TYPE:Feature -->\n"
    "<!-- JIRA_SUMMARY:Make save visible -->\n"
    "<!-- JIRA_FEATURE_NAME: -->\n\n"
    "### Summary\nMake save visible\n\n"
)


def test_description_as_last_section_parses():
    body = HEAD + (
        "### Description\nOutcome paragraph.\n\n"
        "#### Why it matters\n- one\n- two\n"
        "<!-- /JIRA_DRAFT -->"
    )
    desc = jira_publish.parse_jira_draft(body)["description"]
    assert desc.startswith("Outcome paragraph.")
    assert "#### Why it matters" in desc and desc.endswith("- two")


def test_description_stops_at_fields_section():
    body = HEAD + (
        "### Description\nOutcome.\n\n#### Detail\nMore.\n\n"
        "### Fields\n- Type: Feature\n<!-- /JIRA_DRAFT -->"
    )
    desc = jira_publish.parse_jira_draft(body)["description"]
    assert desc == "Outcome.\n\n#### Detail\nMore."


def test_publish_refuses_empty_description():
    draft = {"summary": "x", "type": "Feature", "description": ""}
    status, payload = shipper._attempt_publish("TASK-NONEXISTENT-0", draft)
    assert status == "error" and payload[0] == 400
