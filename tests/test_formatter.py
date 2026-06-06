"""Tests for formatter module."""

from __future__ import annotations

from git_commit_ai.formatter import (
    CommitMessage,
    format_message,
    parse_message,
    validate,
)


class TestParseMessage:
    """Tests for parse_message."""

    def test_simple_feat(self) -> None:
        msg = parse_message("feat: add user login")
        assert msg is not None
        assert msg.type == "feat"
        assert msg.scope is None
        assert msg.breaking is False
        assert msg.description == "add user login"

    def test_scoped_with_breaking(self) -> None:
        msg = parse_message("feat(api)!: remove deprecated endpoint")
        assert msg is not None
        assert msg.type == "feat"
        assert msg.scope == "api"
        assert msg.breaking is True

    def test_with_body(self) -> None:
        raw = "fix: resolve null pointer\n\nDetailed explanation here."
        msg = parse_message(raw)
        assert msg is not None
        assert msg.body == "Detailed explanation here."

    def test_invalid_type_returns_none(self) -> None:
        assert parse_message("invalid: something") is None

    def test_missing_colon_returns_none(self) -> None:
        assert parse_message("feat add something") is None

    def test_empty_returns_none(self) -> None:
        assert parse_message("") is None
        assert parse_message("   ") is None


class TestValidate:
    """Tests for validate."""

    def test_valid_message_no_violations(self) -> None:
        msg = CommitMessage(
            type="feat",
            scope=None,
            breaking=False,
            description="add login",
            body=None,
        )
        assert validate(msg) == []

    def test_subject_too_long(self) -> None:
        msg = CommitMessage(
            type="feat",
            scope="authentication",
            breaking=False,
            description="x" * 80,
            body=None,
        )
        violations = validate(msg, max_len=72)
        assert any("too long" in v for v in violations)

    def test_period_at_end(self) -> None:
        msg = CommitMessage(
            type="fix",
            scope=None,
            breaking=False,
            description="resolve bug.",
            body=None,
        )
        violations = validate(msg)
        assert any("period" in v for v in violations)


class TestFormatMessage:
    """Tests for format_message."""

    def test_simple(self) -> None:
        msg = CommitMessage(
            type="chore",
            scope=None,
            breaking=False,
            description="update deps",
            body=None,
        )
        assert format_message(msg) == "chore: update deps"

    def test_scoped_breaking_with_body(self) -> None:
        msg = CommitMessage(
            type="feat",
            scope="api",
            breaking=True,
            description="change response format",
            body="BREAKING CHANGE: clients must migrate.",
        )
        result = format_message(msg)
        assert result.startswith("feat(api)!: change response format")
        assert "BREAKING CHANGE" in result
