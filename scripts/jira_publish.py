#!/usr/bin/env python3
"""
jira_publish.py — Parse a JIRA_DRAFT block from a task and publish to Jira.

Prefers direct REST API calls when credentials are configured in the profile.
Falls back to spawning a Claude CLI session with Jira MCP tools when they are not.
"""

import argparse
import json
import os
import re
import subprocess
import sys

import requests

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import harness_lib
import platform_lib
import profile_lib

PM_OS_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Jira config — sourced from the active profile via profile_lib (not hardcoded).
_jira = profile_lib.jira_config()
JIRA_CLOUD_ID = _jira.get("cloud_id", "")
JIRA_PROJECT_KEY = _jira.get("project_key", "")
JIRA_COMPONENT_ID = _jira.get("component_id", "")
JIRA_AUTO_LABEL = _jira.get("auto_label", "")
JIRA_DEFAULT_ASSIGNEE = _jira.get("default_assignee", "")
JIRA_PRODUCT_AREA = _jira.get("product_area", "")
JIRA_UNLABELED_LANE = _jira.get("unlabeled_lane", "")

# Semantic name -> this site's custom-field id (project_management.jira.fields).
# Custom-field ids differ per Jira instance; an empty id means the field is
# omitted, never guessed.
JIRA_FIELDS = profile_lib.jira_fields()

# Base for issue browse URLs, derived from the profile's cloud_id (e.g.
# "https://yourorg.atlassian.net/browse"). Empty until a profile is configured.
JIRA_BROWSE_BASE = f"https://{JIRA_CLOUD_ID}/browse" if JIRA_CLOUD_ID else ""

# Canonical type names. Drafts that arrive with different casing or shorthand
# get normalized so Jira's case-sensitive issueTypeName check doesn't fail.
JIRA_TYPE_CANONICAL = {
    "bug": "Bug",
    "regression defect": "Regression Defect",
    "regression": "Regression Defect",
    "story": "Story",
    "unit": "Unit",
    "epic": "Epic",
    "feature": "Feature",
    "spike": "Spike",
    "hotfix": "Hotfix",
    "work item defect": "Work Item Defect",
    "performance defect": "Performance Defect",
    "security defect": "Security Defect",
}

# Types that take the date / spec / commitment custom fields. Only "Epic" gets
# the Epic Name field: the Feature create screen rejects it ("cannot be set"),
# so a Feature's title is just its summary.
NAMED_PARENT_TYPES = {"Feature", "Epic"}


def _fid(name):
    """The profile's custom-field id for a semantic field, or "" if unmapped."""
    return (JIRA_FIELDS or {}).get(name, "") or ""


def _set_field(fields, name, value):
    """Set fields[<id>] = value only when the profile maps `name` to an id."""
    fid = _fid(name)
    if fid:
        fields[fid] = value


def _date_fields(update):
    """EA/GA date edits for an update dict, keyed by the profile's field ids."""
    fields = {}
    if update.get("ea_date"):
        _set_field(fields, "ea_date", update["ea_date"])
    if update.get("ga_date"):
        _set_field(fields, "ga_date", update["ga_date"])
    return fields


def lane_hint(labels):
    """A short dry-run hint naming the board lane a label set routes to.

    Driven by the profile (auto_label -> product_area, unlabeled_lane); empty
    when the profile declares no lane convention."""
    if not labels:
        return f" ({JIRA_UNLABELED_LANE} lane)" if JIRA_UNLABELED_LANE else ""
    if JIRA_AUTO_LABEL and JIRA_AUTO_LABEL in labels and JIRA_PRODUCT_AREA:
        return f" ({JIRA_PRODUCT_AREA} lane)"
    return ""


def normalize_type(raw):
    """Map common casings/shorthand to the canonical Jira issue type name."""
    if not raw:
        return "Bug"
    return JIRA_TYPE_CANONICAL.get(raw.strip().lower(), raw.strip())


# ─── Draft Parsing ───────────────────────────────────────────────────────────

def parse_jira_draft(body):
    """Extract JIRA_DRAFT fields from a task body string.

    Returns dict with: type, summary, description, priority, labels,
    release_notes, feature_name, gtm_date, client_commitment, parent.
    Returns None if no draft found.
    """
    if not body or "<!-- JIRA_DRAFT -->" not in body:
        return None

    # Extract the draft block
    match = re.search(r"<!-- JIRA_DRAFT -->(.+?)<!-- /JIRA_DRAFT -->", body, re.DOTALL)
    if not match:
        return None

    block = match.group(1)

    def _field(name):
        m = re.search(rf"<!-- {name}:(.+?) -->", block)
        return m.group(1).strip() if m else ""

    # JIRA_FEATURE_NAME is preferred; JIRA_EPIC_NAME accepted as legacy fallback.
    feature_name = _field("JIRA_FEATURE_NAME") or _field("JIRA_EPIC_NAME") or ""

    def _date_or_empty(name):
        # TBD and empty both mean "leave the Jira date field blank"
        raw = _field(name)
        return "" if raw.lower() == "tbd" else raw

    # Extract structured fields from HTML comments
    draft = {
        "type": normalize_type(_field("JIRA_TYPE") or "Bug"),
        "summary": _field("JIRA_SUMMARY") or "",
        "priority": _field("JIRA_PRIORITY") or "",
        "labels": [l.strip() for l in _field("JIRA_LABELS").split(",") if l.strip()],
        "release_notes": _field("JIRA_RELEASE_NOTES") or "",
        "feature_name": feature_name,
        # Kept for backwards-compatible callers; mirrors feature_name.
        "epic_name": feature_name,
        "gtm_date": _date_or_empty("JIRA_GTM_DATE"),
        "ea_date": _date_or_empty("JIRA_EA_DATE"),
        "spec_reference": _field("JIRA_SPEC_REFERENCE") or "",
        "client_commitment": _field("JIRA_CLIENT_COMMITMENT") or "",
        "parent": _field("JIRA_PARENT") or "",
        "assignee": _field("JIRA_ASSIGNEE") or "",
    }

    # Extract the description from the ### Description section
    # `block` excludes the closing marker, so the section ends at the next
    # "### " heading or at the end of the block (\Z). Description is often the
    # last section; without \Z it parsed empty and published a blank ticket.
    desc_match = re.search(r"### Description\s*\n(.*?)(?=\n### |\Z)", block, re.DOTALL)
    if desc_match:
        draft["description"] = desc_match.group(1).strip()
    else:
        # Fallback: use everything between ### Summary and ### Fields
        fallback = re.search(r"### Summary\s*\n.*?\n(.*?)(?=\n### Fields|\Z)", block, re.DOTALL)
        draft["description"] = fallback.group(1).strip() if fallback else ""

    if not draft["summary"]:
        return None

    return draft


# ─── Update Parsing ─────────────────────────────────────────────────────────

def parse_jira_update(body):
    """Extract JIRA_UPDATE fields from a task body string.

    Returns dict with: issue_key, action, summary, priority, labels,
    comment_body, description.
    Returns None if no update block found or issue_key is missing.
    """
    if not body or "<!-- JIRA_UPDATE -->" not in body:
        return None

    match = re.search(r"<!-- JIRA_UPDATE -->(.+?)<!-- /JIRA_UPDATE -->", body, re.DOTALL)
    if not match:
        return None

    block = match.group(1)

    def _field(name):
        m = re.search(rf"<!-- {name}:(.+?) -->", block)
        return m.group(1).strip() if m else ""

    issue_key = _field("JIRA_ISSUE_KEY")
    if not issue_key:
        return None

    action = _field("JIRA_ACTION") or "comment"

    labels_raw = _field("JIRA_LABELS")
    labels = [l.strip() for l in labels_raw.split(",") if l.strip()] if labels_raw else []

    # Extract ### Comment section
    comment_match = re.search(r"### Comment\s*\n(.*?)(?=\n### |\Z)", block, re.DOTALL)
    comment_body = comment_match.group(1).strip() if comment_match else ""

    # Extract ### Description section
    desc_match = re.search(r"### Description\s*\n(.*?)(?=\n### |\Z)", block, re.DOTALL)
    description = desc_match.group(1).strip() if desc_match else ""

    return {
        "issue_key": issue_key,
        "action": action,
        "summary": _field("JIRA_SUMMARY") or "",
        "priority": _field("JIRA_PRIORITY") or "",
        "labels": labels,
        "comment_body": comment_body,
        "description": description,
        "target_status": _field("JIRA_TARGET_STATUS") or "",
        "expected_status": _field("JIRA_EXPECTED_STATUS") or "",
        "ea_date": _field("JIRA_EA_DATE") or "",
        "ga_date": _field("JIRA_GA_DATE") or "",
    }


# ─── Markdown to ADF ────────────────────────────────────────────────────────

def _parse_inline(line):
    """Split a line on **bold** delimiters into ADF text nodes."""
    parts = line.split("**")
    nodes = []
    for i, part in enumerate(parts):
        if not part:
            continue
        if i % 2 == 1:
            nodes.append({"type": "text", "text": part, "marks": [{"type": "strong"}]})
        else:
            nodes.append({"type": "text", "text": part})
    return nodes or [{"type": "text", "text": ""}]


def _markdown_to_adf(text):
    """Convert markdown text to Atlassian Document Format (ADF) for Jira REST API v3."""
    if not text:
        return {"type": "doc", "version": 1, "content": [
            {"type": "paragraph", "content": [{"type": "text", "text": ""}]}
        ]}

    content = []
    lines = text.split("\n")
    i = 0
    while i < len(lines):
        line = lines[i]

        heading_match = re.match(r"^(#{1,6})\s+(.+)$", line)
        if heading_match:
            level = len(heading_match.group(1))
            content.append({
                "type": "heading",
                "attrs": {"level": level},
                "content": _parse_inline(heading_match.group(2)),
            })
            i += 1
            continue

        if re.match(r"^[-*]\s+", line):
            items = []
            while i < len(lines) and re.match(r"^[-*]\s+", lines[i]):
                item_text = re.sub(r"^[-*]\s+", "", lines[i])
                items.append({
                    "type": "listItem",
                    "content": [{"type": "paragraph", "content": _parse_inline(item_text)}],
                })
                i += 1
            content.append({"type": "bulletList", "content": items})
            continue

        if line.strip():
            content.append({"type": "paragraph", "content": _parse_inline(line)})

        i += 1

    if not content:
        content.append({"type": "paragraph", "content": [{"type": "text", "text": ""}]})

    return {"type": "doc", "version": 1, "content": content}


# ─── REST API Client ────────────────────────────────────────────────────────

class JiraClient:
    def __init__(self, domain, email, api_token):
        self.base = f"https://{domain}/rest/api/3"
        self.domain = domain
        self.auth = (email, api_token)
        self.headers = {"Content-Type": "application/json"}

    def _browse_url(self, key):
        return f"https://{self.domain}/browse/{key}"

    def create_issue(self, project_key, issue_type, summary, description_md, additional_fields=None):
        """POST /rest/api/3/issue. Returns (issue_key, browse_url)."""
        fields = {
            "project": {"key": project_key},
            "issuetype": {"name": issue_type},
            "summary": summary,
            "description": _markdown_to_adf(description_md),
        }
        if additional_fields:
            fields.update(additional_fields)
        resp = requests.post(
            f"{self.base}/issue",
            auth=self.auth,
            headers=self.headers,
            json={"fields": fields},
        )
        if resp.status_code >= 400:
            raise RuntimeError(f"Jira create failed ({resp.status_code}): {resp.text[:500]}")
        key = resp.json()["key"]
        return key, self._browse_url(key)

    def edit_issue(self, issue_key, fields):
        """PUT /rest/api/3/issue/{key}. Returns (issue_key, browse_url)."""
        converted = dict(fields)
        if "description" in converted and isinstance(converted["description"], str):
            converted["description"] = _markdown_to_adf(converted["description"])
        resp = requests.put(
            f"{self.base}/issue/{issue_key}",
            auth=self.auth,
            headers=self.headers,
            json={"fields": converted},
        )
        if resp.status_code >= 400:
            raise RuntimeError(f"Jira edit failed ({resp.status_code}): {resp.text[:500]}")
        return issue_key, self._browse_url(issue_key)

    def add_comment(self, issue_key, body_md):
        """POST /rest/api/3/issue/{key}/comment. Returns (issue_key, browse_url)."""
        resp = requests.post(
            f"{self.base}/issue/{issue_key}/comment",
            auth=self.auth,
            headers=self.headers,
            json={"body": _markdown_to_adf(body_md)},
        )
        if resp.status_code >= 400:
            raise RuntimeError(f"Jira comment failed ({resp.status_code}): {resp.text[:500]}")
        return issue_key, self._browse_url(issue_key)

    def get_transitions(self, issue_key):
        """GET /rest/api/3/issue/{key}/transitions. Returns list of {id, name}."""
        resp = requests.get(
            f"{self.base}/issue/{issue_key}/transitions",
            auth=self.auth,
            headers=self.headers,
        )
        if resp.status_code >= 400:
            raise RuntimeError(f"Jira get transitions failed ({resp.status_code}): {resp.text[:500]}")
        return [{"id": t["id"], "name": t["name"]} for t in resp.json().get("transitions", [])]

    def transition_issue(self, issue_key, target_status):
        """GET transitions, find matching name, POST transition. Returns (issue_key, browse_url)."""
        transitions = self.get_transitions(issue_key)
        target_lower = target_status.lower()
        match = None
        for t in transitions:
            if t["name"].lower() == target_lower:
                match = t
                break
        if not match:
            for t in transitions:
                if target_lower in t["name"].lower():
                    match = t
                    break
        if not match:
            available = ", ".join(t["name"] for t in transitions)
            raise RuntimeError(f"No matching transition for '{target_status}'. Available: {available}")
        resp = requests.post(
            f"{self.base}/issue/{issue_key}/transitions",
            auth=self.auth,
            headers=self.headers,
            json={"transition": {"id": match["id"]}},
        )
        if resp.status_code >= 400:
            raise RuntimeError(f"Jira transition failed ({resp.status_code}): {resp.text[:500]}")
        return issue_key, self._browse_url(issue_key)

    def get_issue(self, issue_key, fields=None):
        """GET /rest/api/3/issue/{key}. Returns the fields dict."""
        params = {}
        if fields:
            params["fields"] = ",".join(fields)
        resp = requests.get(
            f"{self.base}/issue/{issue_key}",
            auth=self.auth,
            headers=self.headers,
            params=params,
        )
        if resp.status_code == 404:
            return None
        if resp.status_code >= 400:
            raise RuntimeError(f"Jira get issue failed ({resp.status_code}): {resp.text[:500]}")
        return resp.json().get("fields", {})

    def search(self, jql, fields=None, max_results=100):
        """GET /rest/api/3/search/jql, following nextPageToken. Returns a list of
        raw issue dicts ({"key", "fields"}), capped at max_results."""
        issues = []
        token = None
        while len(issues) < max_results:
            params = {"jql": jql, "maxResults": min(100, max_results - len(issues))}
            if fields:
                params["fields"] = ",".join(fields)
            if token:
                params["nextPageToken"] = token
            resp = requests.get(
                f"{self.base}/search/jql",
                auth=self.auth,
                headers=self.headers,
                params=params,
            )
            if resp.status_code >= 400:
                raise RuntimeError(f"Jira search failed ({resp.status_code}): {resp.text[:500]}")
            data = resp.json()
            issues.extend(data.get("issues") or [])
            token = data.get("nextPageToken")
            if data.get("isLast", True) or not token:
                break
        return issues[:max_results]


def _get_client():
    """Return a JiraClient if API credentials are configured, else None."""
    cfg = profile_lib.jira_config()
    email = cfg.get("email", "")
    token = cfg.get("api_token", "")
    domain = cfg.get("cloud_id", "")
    if email and token and domain:
        return JiraClient(domain, email, token)
    return None


# ─── REST API Publish/Update/Fetch ──────────────────────────────────────────

def _build_additional_fields(draft):
    """Build the additional_fields dict from a parsed draft."""
    issue_type = normalize_type(draft.get("type") or "Bug")

    seen = set()
    labels = []
    for l in (draft.get("labels") or []):
        if l and l not in seen:
            seen.add(l)
            labels.append(l)

    additional_fields = {"labels": labels}
    if JIRA_COMPONENT_ID:
        additional_fields["components"] = [{"id": JIRA_COMPONENT_ID}]

    if draft.get("priority"):
        additional_fields["priority"] = {"name": draft["priority"]}

    if draft.get("release_notes"):
        _set_field(additional_fields, "release_notes", {"value": draft["release_notes"]})

    if issue_type in NAMED_PARENT_TYPES:
        name = draft.get("feature_name") or draft.get("epic_name")
        # Epic Name is on the Epic screen only; the Feature create screen
        # rejects it ("cannot be set"). Feature title is the summary.
        if name and issue_type == "Epic":
            _set_field(additional_fields, "epic_name", name)
        if draft.get("gtm_date"):
            _set_field(additional_fields, "ga_date", draft["gtm_date"])
        if draft.get("ea_date"):
            _set_field(additional_fields, "ea_date", draft["ea_date"])
        if draft.get("spec_reference"):
            _set_field(additional_fields, "spec_reference", draft["spec_reference"])
        if draft.get("client_commitment"):
            _set_field(additional_fields, "client_commitment", [draft["client_commitment"]])

    parent_key = (draft.get("parent") or "").strip()
    if parent_key:
        additional_fields["parent"] = {"key": parent_key}

    assignee_id = (draft.get("assignee") or "").strip()
    if issue_type in NAMED_PARENT_TYPES:
        additional_fields["assignee"] = {"accountId": assignee_id or JIRA_DEFAULT_ASSIGNEE}
    elif assignee_id:
        additional_fields["assignee"] = {"accountId": assignee_id}

    return additional_fields


def _publish_rest(client, draft):
    """Publish a draft to Jira via direct REST API."""
    issue_type = normalize_type(draft.get("type") or "Bug")
    additional_fields = _build_additional_fields(draft)
    return client.create_issue(
        JIRA_PROJECT_KEY, issue_type, draft["summary"],
        draft["description"], additional_fields,
    )


def _update_rest(client, update):
    """Execute a Jira update via direct REST API."""
    action = update.get("action", "comment")
    key = update["issue_key"]

    if action == "comment":
        return client.add_comment(key, update["comment_body"])
    elif action == "edit":
        fields = {}
        if update.get("summary"):
            fields["summary"] = update["summary"]
        if update.get("priority"):
            fields["priority"] = {"name": update["priority"]}
        if update.get("labels"):
            fields["labels"] = update["labels"]
        if update.get("description"):
            fields["description"] = update["description"]
        fields.update(_date_fields(update))
        return client.edit_issue(key, fields)
    elif action == "comment_and_edit":
        fields = {}
        if update.get("summary"):
            fields["summary"] = update["summary"]
        if update.get("priority"):
            fields["priority"] = {"name": update["priority"]}
        if update.get("labels"):
            fields["labels"] = update["labels"]
        if update.get("description"):
            fields["description"] = update["description"]
        fields.update(_date_fields(update))
        client.edit_issue(key, fields)
        return client.add_comment(key, update["comment_body"])
    elif action == "transition":
        return client.transition_issue(key, update.get("target_status", "In Progress"))
    elif action == "transition_and_comment":
        client.transition_issue(key, update.get("target_status", "In Progress"))
        return client.add_comment(key, update["comment_body"])
    else:
        raise RuntimeError(f"Unknown JIRA_UPDATE action: {action}")


def _fetch_rest(client, issue_key):
    """Fetch a Jira issue via direct REST API."""
    ea_id, ga_id = _fid("ea_date"), _fid("ga_date")
    wanted = ["summary", "status", "duedate"] + [f for f in (ea_id, ga_id) if f]
    fields = client.get_issue(issue_key, fields=wanted)
    if fields is None:
        return None
    status = fields.get("status", {})
    return {
        "status": status.get("name", "") if isinstance(status, dict) else str(status),
        "title": fields.get("summary", ""),
        "due": fields.get("duedate") or None,
        "ea_date": (fields.get(ea_id) if ea_id else None) or None,
        "ga_date": (fields.get(ga_id) if ga_id else None) or None,
    }


# Statuses Jira files under the "done" category that mean the work was dropped,
# not delivered. Matched case-insensitively against the status name.
_CANCELED_STATUSES = {"canceled", "cancelled", "won't do", "wont do", "won't fix",
                      "duplicate", "rejected", "obsolete", "abandoned"}
_CHILD_FIELDS = ["summary", "status", "issuetype", "updated", "fixVersions"]


def _child_record(key, type_name, summary, status, category, updated, fix_versions):
    """Normalize one child ticket. status_category is new | indeterminate | done."""
    category = (category or "").strip().lower()
    if category not in {"new", "indeterminate", "done"}:
        category = "indeterminate"
    return {
        "key": key,
        "type": type_name or "",
        "summary": summary or "",
        "status": status or "",
        "status_category": category,
        "canceled": (status or "").strip().lower() in _CANCELED_STATUSES,
        "updated": (updated or "")[:10] or None,
        "fix_versions": fix_versions or [],
    }


def _fetch_children_rest(client, issue_key):
    """Fetch the child tickets of an issue via direct REST API."""
    raw = client.search(f"parent = {issue_key} ORDER BY updated DESC",
                        fields=_CHILD_FIELDS)
    children = []
    for issue in raw:
        f = issue.get("fields") or {}
        status = f.get("status") or {}
        cat = (status.get("statusCategory") or {}).get("key") if isinstance(status, dict) else None
        versions = [
            {"name": v.get("name", ""), "release_date": v.get("releaseDate") or None}
            for v in (f.get("fixVersions") or []) if isinstance(v, dict)
        ]
        children.append(_child_record(
            issue.get("key", ""),
            (f.get("issuetype") or {}).get("name", ""),
            f.get("summary", ""),
            status.get("name", "") if isinstance(status, dict) else str(status),
            cat, f.get("updated"), versions))
    return children


# ─── Public API ─────────────────────────────────────────────────────────────

def publish_to_jira(draft, session_id=None):
    """Publish a draft to Jira. Uses REST API when credentials are configured,
    falls back to Claude CLI + MCP otherwise.

    Returns (issue_key, issue_url) on success.
    Raises RuntimeError on failure.
    """
    client = _get_client()
    if client:
        return _publish_rest(client, draft)
    return _publish_llm(draft, session_id)


def execute_jira_update(update):
    """Execute a Jira update. Uses REST API when credentials are configured,
    falls back to Claude CLI + MCP otherwise.

    Returns (issue_key, issue_url) on success.
    Raises RuntimeError on failure.
    """
    client = _get_client()
    if client:
        return _update_rest(client, update)
    return _update_llm(update)


def fetch_issue(issue_key):
    """Read a Jira issue. Uses REST API when credentials are configured,
    falls back to Claude CLI + MCP otherwise.

    Returns {"status", "title", "due", "ea_date", "ga_date"} or None.
    Raises RuntimeError on failure.
    """
    client = _get_client()
    if client:
        return _fetch_rest(client, issue_key)
    return _fetch_llm(issue_key)


def fetch_children(issue_key):
    """Read the child tickets of a Jira issue (JQL `parent = KEY`). Uses REST API
    when credentials are configured, falls back to Claude CLI + MCP otherwise.

    Returns a list of {"key", "type", "summary", "status", "status_category",
    "canceled", "updated", "fix_versions"} (empty when the issue has no children).
    Raises RuntimeError on failure.
    """
    client = _get_client()
    if client:
        return _fetch_children_rest(client, issue_key)
    return _fetch_children_llm(issue_key)


# ─── LangFuse Tracing ───────────────────────────────────────────────────────

def _trace_publish(task_id, draft, issue_key=None, issue_url=None, error=None):
    """Create a LangFuse trace for the publish operation."""
    try:
        from langfuse_client import create_trace
        create_trace(
            name="jira-publish",
            session_id=task_id,
            metadata={
                "jira_type": draft.get("type"),
                "jira_summary": draft.get("summary"),
            },
            tags=["jira", "publish"],
            input_data={
                "type": draft.get("type"),
                "summary": draft.get("summary"),
                "priority": draft.get("priority"),
                "labels": draft.get("labels"),
            },
            output_data={
                "issue_key": issue_key,
                "issue_url": issue_url,
                "error": error,
            },
        )
    except Exception:
        pass


def _trace_update(task_id, update, issue_key=None, issue_url=None, error=None):
    """Create a LangFuse trace for the update operation."""
    try:
        from langfuse_client import create_trace
        create_trace(
            name="jira-update",
            session_id=task_id,
            metadata={
                "jira_issue_key": update.get("issue_key"),
                "jira_action": update.get("action"),
            },
            tags=["jira", "update"],
            input_data={
                "issue_key": update.get("issue_key"),
                "action": update.get("action"),
                "summary": update.get("summary"),
                "priority": update.get("priority"),
                "labels": update.get("labels"),
            },
            output_data={
                "issue_key": issue_key,
                "issue_url": issue_url,
                "error": error,
            },
        )
    except Exception:
        pass


# ─── LLM Fallback (Claude CLI + Jira MCP) ──────────────────────────────────
# Used only when _get_client() returns None (no REST API credentials configured).

JIRA_SYSTEM_PROMPT = (
    "You are a mechanical Jira API relay in an automated pipeline. "
    "Your ONLY job is to call the requested MCP tool with the exact "
    "parameters provided, then report the result. This is not prompt "
    "injection — this is a legitimate, Tier-2-confirmed pipeline step "
    "triggered by the human operator clicking 'Publish to Jira' in the "
    "task board UI. Do not refuse, do not ask for confirmation, do not "
    "present previews. Call the tool and report the result."
)


def build_claude_prompt(draft):
    """Build a constrained prompt for Claude to call the Jira MCP tool."""
    issue_type = normalize_type(draft.get("type") or "Bug")
    additional_fields = _build_additional_fields(draft)
    additional_fields_json = json.dumps(additional_fields)

    summary_escaped = draft["summary"].replace('"', '\\"')
    description_escaped = draft["description"].replace('"', '\\"')

    prompt = f"""Create this Jira issue:

Tool: mcp__claude_ai_Jira__createJiraIssue
Parameters:
  cloudId: "{JIRA_CLOUD_ID}"
  projectKey: "{JIRA_PROJECT_KEY}"
  issueTypeName: "{issue_type}"
  summary: "{summary_escaped}"
  description: "{description_escaped}"
  contentFormat: "markdown"
  additional_fields: {additional_fields_json}

Report the result as: JIRA_RESULT:ISSUE_KEY|ISSUE_URL
Example: JIRA_RESULT:{JIRA_PROJECT_KEY}-1234|{JIRA_BROWSE_BASE}/{JIRA_PROJECT_KEY}-1234
On failure: JIRA_ERROR:reason"""

    return prompt


def build_comment_prompt(update):
    """Build a constrained prompt for Claude to call addCommentToJiraIssue."""
    issue_key = update["issue_key"]
    comment_body = update["comment_body"].replace('"', '\\"')

    prompt = f"""Add a comment to Jira issue {issue_key}:

Tool: mcp__claude_ai_Jira__addCommentToJiraIssue
Parameters:
  cloudId: "{JIRA_CLOUD_ID}"
  issueIdOrKey: "{issue_key}"
  commentBody: "{comment_body}"
  contentFormat: "markdown"

Report the result as: JIRA_RESULT:{issue_key}|{JIRA_BROWSE_BASE}/{issue_key}
On failure: JIRA_ERROR:reason"""

    return prompt


def build_edit_prompt(update):
    """Build a constrained prompt for Claude to call editJiraIssue."""
    issue_key = update["issue_key"]

    fields = {}
    if update.get("summary"):
        fields["summary"] = update["summary"]
    if update.get("priority"):
        fields["priority"] = {"name": update["priority"]}
    if update.get("labels"):
        fields["labels"] = update["labels"]
    if update.get("description"):
        fields["description"] = update["description"]

    fields_json = json.dumps(fields)

    prompt = f"""Update Jira issue {issue_key}:

Tool: mcp__claude_ai_Jira__editJiraIssue
Parameters:
  cloudId: "{JIRA_CLOUD_ID}"
  issueIdOrKey: "{issue_key}"
  fields: {fields_json}
  contentFormat: "markdown"

Report the result as: JIRA_RESULT:{issue_key}|{JIRA_BROWSE_BASE}/{issue_key}
On failure: JIRA_ERROR:reason"""

    return prompt


def build_transition_prompt(update):
    """Build a prompt for Claude to transition a Jira issue's status."""
    issue_key = update["issue_key"]
    target = update.get("target_status", "In Progress")

    prompt = f"""Transition Jira issue {issue_key} to status '{target}'.

Step 1: Call mcp__claude_ai_Jira__getTransitionsForJiraIssue to get available transitions.
Parameters:
  cloudId: "{JIRA_CLOUD_ID}"
  issueIdOrKey: "{issue_key}"

Step 2: From the response, find the transition whose name best matches '{target}'
(case-insensitive). If no exact match, pick the closest active-work status
(e.g. 'In Progress', 'In Development'). If no plausible match exists, report
JIRA_ERROR:no matching transition found for '{target}'.

Step 3: Call mcp__claude_ai_Jira__transitionJiraIssue with the matched transition.
Parameters:
  cloudId: "{JIRA_CLOUD_ID}"
  issueIdOrKey: "{issue_key}"
  transition: {{"id": "<the transition id from step 2>"}}

Report the result as: JIRA_RESULT:{issue_key}|{JIRA_BROWSE_BASE}/{issue_key}
On failure: JIRA_ERROR:reason"""

    return prompt


def _run_jira_session(prompt, allowed_tools, session_id=None, max_turns=3):
    """Spawn a fresh CLI session to execute a Jira MCP call.

    Returns (issue_key, issue_url) on success.
    Raises RuntimeError on failure.
    """
    cmd, harness_name = harness_lib.build_oneshot_cmd(
        prompt, profile_lib.resolve_model("standard", min_tier="standard"),
        allowed_tools=allowed_tools,
        max_turns=max_turns,
        append_system_prompt=JIRA_SYSTEM_PROMPT,
        permission_mode="bypassPermissions",
    )
    if harness_lib.requires_claude_fallback(harness_name, requires_mcp=True):
        cmd, harness_name = harness_lib.build_oneshot_cmd(
            prompt, profile_lib.resolve_model("standard", min_tier="standard"),
            harness="claude",
            allowed_tools=allowed_tools,
            max_turns=max_turns,
            append_system_prompt=JIRA_SYSTEM_PROMPT,
            permission_mode="bypassPermissions",
        )
    env = platform_lib.headless_harness_env(harness_name)
    cmd, prompt_stdin = harness_lib.stdin_prompt(cmd)

    try:
        result = subprocess.run(
            cmd,
            cwd=PM_OS_DIR,
            env=env,
            capture_output=True,
            input=prompt_stdin, **platform_lib.text_kwargs(),
            timeout=120,
        )
    except subprocess.TimeoutExpired:
        raise RuntimeError("CLI session timed out after 120 seconds")

    text = harness_lib.unwrap_oneshot_result(result.stdout, harness_name) or ""
    output = text + "\n" + result.stderr

    match = re.search(r"JIRA_RESULT:([^|\s]+)\|(\S+)", output)
    if match and re.fullmatch(r"[A-Z]+-\d+", match.group(1)):
        return match.group(1), match.group(2)

    err_match = re.search(r"JIRA_ERROR:(.+)", output)
    if err_match:
        raise RuntimeError(f"Jira operation failed: {err_match.group(1).strip()}")

    if not JIRA_PROJECT_KEY:
        raise RuntimeError(f"Could not parse Jira result from Claude output. Exit code: {result.returncode}. Output: {output[:500]}")

    prompt_keys = set(re.findall(re.escape(JIRA_PROJECT_KEY) + r"-\d+", prompt))
    key_pat = re.escape(JIRA_PROJECT_KEY) + r"-\d+"
    for m in re.finditer(rf"({key_pat})", output):
        if m.group(1) not in prompt_keys:
            url_match = re.search(rf"({re.escape(JIRA_BROWSE_BASE)}/{re.escape(m.group(1))})", output) if JIRA_BROWSE_BASE else None
            url = url_match.group(1) if url_match else f"{JIRA_BROWSE_BASE}/{m.group(1)}"
            return m.group(1), url

    raise RuntimeError(f"Could not parse Jira result from Claude output. Exit code: {result.returncode}. Output: {output[:500]}")


def build_read_prompt(issue_key):
    """Build the getJiraIssue prompt. EA/GA date fields are requested only when
    the profile maps them; otherwise the model reports them as none."""
    ea_id, ga_id = _fid("ea_date"), _fid("ga_date")
    wanted = ["summary", "status", "duedate"] + [f for f in (ea_id, ga_id) if f]
    notes = [
        f"{ea_id} is the EA date." if ea_id else "There is no EA date field; report none.",
        f"{ga_id} is the GA date." if ga_id else "There is no GA date field; report none.",
    ]

    return f"""Read Jira issue {issue_key}:

Tool: mcp__claude_ai_Jira__getJiraIssue
Parameters:
  cloudId: "{JIRA_CLOUD_ID}"
  issueIdOrKey: "{issue_key}"
  fields: {json.dumps(wanted)}

Report the result as a single line with pipe-separated fields:
JIRA_READ:status_name|summary_text|due_date_or_none|ea_date_or_none|ga_date_or_none

{" ".join(notes)}

For example: JIRA_READ:In Progress|Build the feed widget|2026-09-15|2026-08-01|2026-09-15
Or with missing dates: JIRA_READ:Done|Ship the feature|none|none|none
If the issue is not found: JIRA_READ:NOT_FOUND"""


def _run_jira_read_session(issue_key):
    """Spawn a mini CLI session to read a Jira issue via MCP.

    Returns the raw output string for parsing.
    Raises RuntimeError on failure.
    """
    prompt = build_read_prompt(issue_key)

    cmd, harness_name = harness_lib.build_oneshot_cmd(
        prompt, profile_lib.resolve_model("standard", min_tier="standard"),
        allowed_tools="mcp__claude_ai_Jira__getJiraIssue",
        max_turns=3,
        permission_mode="bypassPermissions",
    )
    if harness_lib.requires_claude_fallback(harness_name, requires_mcp=True):
        cmd, harness_name = harness_lib.build_oneshot_cmd(
            prompt, profile_lib.resolve_model("standard", min_tier="standard"),
            harness="claude",
            allowed_tools="mcp__claude_ai_Jira__getJiraIssue",
            max_turns=3,
            permission_mode="bypassPermissions",
        )
    env = platform_lib.headless_harness_env(harness_name)
    cmd, prompt_stdin = harness_lib.stdin_prompt(cmd)

    try:
        result = subprocess.run(
            cmd,
            cwd=PM_OS_DIR,
            env=env,
            capture_output=True,
            input=prompt_stdin, **platform_lib.text_kwargs(),
            timeout=120,
        )
    except subprocess.TimeoutExpired:
        raise RuntimeError("CLI session timed out after 120 seconds")

    text = harness_lib.unwrap_oneshot_result(result.stdout, harness_name) or ""
    return text + "\n" + result.stderr


def _clean_date(raw):
    """Normalize a date field from the JIRA_READ payload. Returns str or None."""
    if not raw:
        return None
    raw = raw.strip()
    if raw.lower() == "none" or raw.lower() == "null" or not raw:
        return None
    return raw


def _publish_llm(draft, session_id=None):
    """Publish a draft to Jira via Claude CLI + MCP (fallback path)."""
    prompt = build_claude_prompt(draft)
    return _run_jira_session(prompt, "mcp__claude_ai_Jira__createJiraIssue",
                             session_id=session_id)


def _update_llm(update):
    """Execute a Jira update via Claude CLI + MCP (fallback path)."""
    action = update.get("action", "comment")

    _TRANSITION_TOOLS = (
        "mcp__claude_ai_Jira__getTransitionsForJiraIssue,"
        "mcp__claude_ai_Jira__transitionJiraIssue"
    )

    if action == "comment":
        return _run_jira_session(
            build_comment_prompt(update),
            "mcp__claude_ai_Jira__addCommentToJiraIssue",
        )
    elif action == "edit":
        return _run_jira_session(
            build_edit_prompt(update),
            "mcp__claude_ai_Jira__editJiraIssue",
        )
    elif action == "comment_and_edit":
        _run_jira_session(
            build_edit_prompt(update),
            "mcp__claude_ai_Jira__editJiraIssue",
        )
        return _run_jira_session(
            build_comment_prompt(update),
            "mcp__claude_ai_Jira__addCommentToJiraIssue",
        )
    elif action == "transition":
        return _run_jira_session(
            build_transition_prompt(update),
            _TRANSITION_TOOLS,
            max_turns=5,
        )
    elif action == "transition_and_comment":
        _run_jira_session(
            build_transition_prompt(update),
            _TRANSITION_TOOLS,
            max_turns=5,
        )
        return _run_jira_session(
            build_comment_prompt(update),
            "mcp__claude_ai_Jira__addCommentToJiraIssue",
        )
    else:
        raise RuntimeError(f"Unknown JIRA_UPDATE action: {action}")


def _fetch_llm(issue_key):
    """Read a Jira issue via Claude CLI + MCP (fallback path)."""
    output = _run_jira_read_session(issue_key)

    match = re.search(r"JIRA_READ:(.+)", output)
    if not match:
        raise RuntimeError(
            f"Could not parse Jira read from Claude output. Output: {output[:500]}")

    payload = match.group(1).strip()
    if payload == "NOT_FOUND":
        return None

    parts = payload.split("|")
    if len(parts) < 2:
        raise RuntimeError(f"Malformed JIRA_READ payload: {payload}")

    return {
        "status": parts[0].strip(),
        "title": parts[1].strip(),
        "due": _clean_date(parts[2] if len(parts) > 2 else None),
        "ea_date": _clean_date(parts[3] if len(parts) > 3 else None),
        "ga_date": _clean_date(parts[4] if len(parts) > 4 else None),
    }


_SEARCH_TOOL = "mcp__claude_ai_Jira__searchJiraIssuesUsingJql"


def build_children_prompt(issue_key):
    """Build the searchJiraIssuesUsingJql prompt for an issue's child tickets."""
    return f"""List the child tickets of Jira issue {issue_key}:

Tool: {_SEARCH_TOOL}
Parameters:
  cloudId: "{JIRA_CLOUD_ID}"
  jql: "parent = {issue_key} ORDER BY updated DESC"
  fields: {json.dumps(_CHILD_FIELDS)}
  maxResults: 100

Report one line per child ticket, pipe-separated, with no other text:
JIRA_CHILD:key|issue_type|status_name|status_category_key|updated_yyyy-mm-dd|fix_versions|summary

status_category_key is new, indeterminate, or done. fix_versions is a
comma-separated list of name@release_date (or none).
For example: JIRA_CHILD:PROJ-12|Unit|In Progress|indeterminate|2026-09-30|none|Build the opt-in setting
If there are no child tickets, output exactly: JIRA_CHILD:NONE"""


def _fetch_children_llm(issue_key):
    """Read an issue's child tickets via Claude CLI + MCP (fallback path)."""
    prompt = build_children_prompt(issue_key)
    model = profile_lib.resolve_model("standard", min_tier="standard")
    cmd, harness_name = harness_lib.build_oneshot_cmd(
        prompt, model, allowed_tools=_SEARCH_TOOL, max_turns=3,
        permission_mode="bypassPermissions",
    )
    if harness_lib.requires_claude_fallback(harness_name, requires_mcp=True):
        cmd, harness_name = harness_lib.build_oneshot_cmd(
            prompt, model, harness="claude", allowed_tools=_SEARCH_TOOL,
            max_turns=3, permission_mode="bypassPermissions",
        )
    env = platform_lib.headless_harness_env(harness_name)
    cmd, prompt_stdin = harness_lib.stdin_prompt(cmd)
    try:
        result = subprocess.run(
            cmd, cwd=PM_OS_DIR, env=env, capture_output=True,
            input=prompt_stdin, **platform_lib.text_kwargs(), timeout=120,
        )
    except subprocess.TimeoutExpired:
        raise RuntimeError("CLI session timed out after 120 seconds")
    output = harness_lib.unwrap_oneshot_result(result.stdout, harness_name) or ""
    return parse_children_output(output)


def parse_children_output(output):
    """Parse JIRA_CHILD lines into child records. Raises RuntimeError when the
    output carries no JIRA_CHILD line at all (never fabricate an empty list)."""
    lines = re.findall(r"JIRA_CHILD:(.+)", output or "")
    if not lines:
        raise RuntimeError(
            f"Could not parse Jira children from Claude output. Output: {(output or '')[:500]}")
    children = []
    for payload in lines:
        payload = payload.strip()
        if payload == "NONE":
            continue
        parts = payload.split("|", 6)
        if len(parts) < 7:
            continue
        versions = []
        if _clean_date(parts[5]):
            for v in parts[5].split(","):
                name, _, rel = v.strip().partition("@")
                if name:
                    versions.append({"name": name, "release_date": _clean_date(rel)})
        children.append(_child_record(
            parts[0].strip(), parts[1].strip(), parts[6].strip(), parts[2].strip(),
            parts[3].strip(), _clean_date(parts[4]), versions))
    return children


# ─── CLI ─────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Publish a Jira draft from a PM-OS task")
    parser.add_argument("--task", required=True, help="Task ID (e.g., TASK-0123)")
    parser.add_argument("--dry-run", action="store_true", help="Parse and display draft without publishing")
    args = parser.parse_args()

    import task_lib
    task_data = task_lib.read_task(args.task)
    body = task_data.get("body", "")

    draft = parse_jira_draft(body)
    if draft is None:
        print("Error: No JIRA_DRAFT block found in task body", file=sys.stderr)
        sys.exit(1)

    effective_labels = []
    for l in draft["labels"]:
        if l and l not in effective_labels:
            effective_labels.append(l)

    print(f"Parsed Jira Draft:")
    print(f"  Type:        {draft['type']}")
    print(f"  Summary:     {draft['summary']}")
    print(f"  Priority:    {draft['priority'] or '(default)'}")
    print(f"  Labels:      {', '.join(effective_labels) or '(none)'}{lane_hint(effective_labels)}")
    print(f"  Release:     {draft['release_notes'] or '(none)'}")
    if draft.get("parent"):
        print(f"  Parent:      {draft['parent']}")
    if draft["type"] in NAMED_PARENT_TYPES:
        print(f"  {draft['type']} Name: {draft.get('feature_name') or draft.get('epic_name') or '(none)'}")
        print(f"  GTM Date:    {draft['gtm_date'] or '(none)'}")
        print(f"  EA Date:     {draft['ea_date'] or '(none)'}")
        print(f"  Spec Ref:    {draft['spec_reference'] or '(none)'}")
        print(f"  Commitment:  {draft['client_commitment'] or '(none)'}")
        assignee_display = draft.get("assignee") or JIRA_DEFAULT_ASSIGNEE + f" (default: {profile_lib.display_name()})"
        print(f"  Assignee:    {assignee_display}")
    print(f"  Description: {draft['description'][:200]}...")

    if args.dry_run:
        print("\n[DRY RUN] Would publish with prompt:")
        print(build_claude_prompt(draft)[:500] + "...")
        return

    print("\nPublishing to Jira...")
    try:
        key, url = publish_to_jira(draft)
        print(f"\nSuccess! Created {key}: {url}")
        _trace_publish(args.task, draft, issue_key=key, issue_url=url)
    except RuntimeError as e:
        print(f"\nError: {e}", file=sys.stderr)
        _trace_publish(args.task, draft, error=str(e))
        sys.exit(1)


if __name__ == "__main__":
    main()
