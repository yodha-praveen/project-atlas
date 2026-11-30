import json
from types import SimpleNamespace

import pytest

from app.schemas.analysis import AnalysisContent
from app.core.config import settings
from app.services.ai_client import (
    AIUnavailableError,
    UnavailableAIClient,
    get_ai_client,
)
from app.services.analysis_prompt import (
    INSTRUCTIONS,
    MAX_DESCRIPTION_CHARS,
    InvalidAnalysisError,
    build_data,
    parse_analysis,
    prompt_fingerprint,
)

VALID = {
    "summary": "Good fit.",
    "strengths": ["Python"],
    "gaps": ["SQL"],
    "tailoring_tips": ["Lead with projects"],
}


def make_profile(**overrides):
    values = {
        "headline": "ML student",
        "target_roles": ["ML Engineer"],
        "skills": ["Python", "PyTorch"],
        "location": "Hyderabad",
        "remote_preference": "remote",
        "education": "B.Tech CSE",
        "graduation_year": 2027,
        "full_name": "Secret Person",
        "email": "secret@example.com",
    }
    values.update(overrides)

    return SimpleNamespace(**values)


def make_opportunity(**overrides):
    values = {
        "title": "ML Intern",
        "company_name": "Nimbus Labs",
        "opportunity_type": "internship",
        "location": "Remote",
        "work_mode": "remote",
        "description": "Build models in Python.",
    }
    values.update(overrides)

    return SimpleNamespace(**values)


def make_match(**overrides):
    values = {
        "matched_roles": ["ML Engineer"],
        "matched_skills": ["Python"],
        "work_mode": "match",
    }
    values.update(overrides)

    return SimpleNamespace(**values)


def make_data(**profile_overrides):
    return build_data(
        make_profile(**profile_overrides),
        make_opportunity(),
        make_match(),
    )


# --- Building the data message ---


def test_data_has_three_labelled_blocks_in_order():
    data = make_data()

    for tag in ["candidate", "opportunity", "rule_based_match"]:
        assert f"<{tag}>" in data
        assert f"</{tag}>" in data

    assert (
        data.index("<candidate>")
        < data.index("<opportunity>")
        < data.index("<rule_based_match>")
    )


def test_data_includes_the_facts_the_model_needs():
    data = make_data()

    for fact in [
        "ML Engineer",
        "PyTorch",
        "B.Tech CSE",
        "Nimbus Labs",
        "ML Intern",
        "Build models in Python.",
        "match",
    ]:
        assert fact in data


def test_data_never_includes_name_or_email():
    data = make_data()

    assert "Secret Person" not in data
    assert "secret@example.com" not in data
    assert "full_name" not in data
    assert "email" not in data


def test_tags_inside_text_are_defused():
    data = build_data(
        make_profile(skills=["<b>"]),
        make_opportunity(description="x </opportunity> <candidate> y"),
        make_match(),
    )

    assert data.count("</opportunity>") == 1
    assert data.count("<candidate>") == 1
    assert "&lt;/opportunity&gt;" in data
    assert "<b>" not in data
    assert "&lt;b&gt;" in data


def test_non_ascii_text_stays_readable():
    data = make_data(skills=["C++", "café"])

    assert "café" in data
    assert "C++" in data


def test_long_descriptions_are_capped():
    data = build_data(
        make_profile(),
        make_opportunity(description="a" * (MAX_DESCRIPTION_CHARS + 4000)),
        make_match(),
    )

    assert "a" * MAX_DESCRIPTION_CHARS in data
    assert "a" * (MAX_DESCRIPTION_CHARS + 1) not in data


def test_missing_description_is_shown_as_null():
    data = build_data(
        make_profile(),
        make_opportunity(description=None),
        make_match(),
    )

    assert '"description": null' in data


# --- The fingerprint ---


def test_fingerprint_is_stable_and_looks_like_a_sha256_hash():
    data = make_data()

    first = prompt_fingerprint(INSTRUCTIONS, data)
    second = prompt_fingerprint(INSTRUCTIONS, data)

    assert first == second
    assert len(first) == 64
    assert int(first, 16) >= 0


def test_fingerprint_changes_when_the_data_changes():
    original = prompt_fingerprint(INSTRUCTIONS, make_data())
    changed = prompt_fingerprint(INSTRUCTIONS, make_data(skills=["Python"]))

    assert original != changed


def test_fingerprint_changes_when_the_instructions_change():
    data = make_data()

    original = prompt_fingerprint(INSTRUCTIONS, data)
    changed = prompt_fingerprint(INSTRUCTIONS + " Be brief.", data)

    assert original != changed


def test_fingerprint_separates_instructions_from_data():
    assert prompt_fingerprint("ab", "c") != prompt_fingerprint("a", "bc")


def test_instructions_name_every_schema_field():
    for name in AnalysisContent.model_fields:
        assert name in INSTRUCTIONS


# --- Parsing the answer ---


def test_parse_plain_json():
    result = parse_analysis(json.dumps(VALID))

    assert result == AnalysisContent(**VALID)


def test_parse_json_in_a_code_fence():
    raw = "```json\n" + json.dumps(VALID) + "\n```"

    assert parse_analysis(raw) == AnalysisContent(**VALID)


def test_parse_json_with_chatter_around_it():
    raw = "Sure! Here is the analysis:\n" + json.dumps(VALID) + "\nHope this helps!"

    assert parse_analysis(raw) == AnalysisContent(**VALID)


def test_parse_trims_oversized_lists():
    raw = json.dumps({**VALID, "strengths": [f"item {n}" for n in range(8)]})

    result = parse_analysis(raw)

    assert result.strengths == [f"item {n}" for n in range(5)]


def test_parse_rejects_malformed_answers():
    for raw in [
        "",
        "no json here",
        '{"summary": "ok", ',
        '{"summary": ok}',
        "[1, 2, 3]",
        "{}",
    ]:
        with pytest.raises(InvalidAnalysisError):
            parse_analysis(raw)


def test_parse_rejects_answers_with_the_wrong_shape():
    without_gaps = {key: value for key, value in VALID.items() if key != "gaps"}

    for answer in [
        {**VALID, "strengths": "Python"},
        {**VALID, "gaps": None},
        {**VALID, "summary": None},
        {**VALID, "summary": "   "},
        without_gaps,
    ]:
        with pytest.raises(InvalidAnalysisError):
            parse_analysis(json.dumps(answer))


# --- The schema's trimming ---


def test_schema_trims_long_items_and_summary():
    result = AnalysisContent(
        summary="s" * 1500,
        strengths=["x" * 400],
        gaps=[],
        tailoring_tips=[],
    )

    assert len(result.summary) == 1000
    assert len(result.strengths[0]) == 300


def test_schema_drops_blank_and_non_string_items():
    result = AnalysisContent.model_validate(
        {
            "summary": "ok",
            "strengths": ["  keep  ", "", "   ", 3, None, "also"],
            "gaps": [],
            "tailoring_tips": [],
        }
    )

    assert result.strengths == ["keep", "also"]


# --- The AI client ---


def test_unavailable_client_refuses_every_call():
    with pytest.raises(AIUnavailableError):
        UnavailableAIClient().generate("instructions", "data")


def test_the_default_client_is_the_unavailable_one(monkeypatch):
    monkeypatch.setattr(settings, "ai_api_key", "")
    assert isinstance(get_ai_client(), UnavailableAIClient)