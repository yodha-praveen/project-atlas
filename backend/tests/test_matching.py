from types import SimpleNamespace

from app.services.matching_service import score_opportunity


def make_profile(target_roles=None, skills=None, remote_preference="remote"):
    return SimpleNamespace(
        target_roles=target_roles or [],
        skills=skills or [],
        remote_preference=remote_preference,
    )


def make_opportunity(
    title="Software Engineer",
    description=None,
    work_mode="onsite",
):
    return SimpleNamespace(
        title=title,
        description=description,
        work_mode=work_mode,
    )


def test_role_matches_when_all_its_words_are_in_the_title():
    result = score_opportunity(
        make_profile(target_roles=["ML Engineer"]),
        make_opportunity(title="Junior ML Engineer"),
    )

    assert result.matched_roles == ["ML Engineer"]
    assert result.score == 40


def test_role_needs_every_word_to_match():
    result = score_opportunity(
        make_profile(target_roles=["ML Engineer"]),
        make_opportunity(title="ML Researcher"),
    )

    assert result.matched_roles == []
    assert result.score == 0


def test_role_word_order_does_not_matter():
    result = score_opportunity(
        make_profile(target_roles=["Engineer ML"]),
        make_opportunity(title="Junior ML Engineer"),
    )

    assert result.matched_roles == ["Engineer ML"]


def test_role_is_only_checked_against_the_title():
    result = score_opportunity(
        make_profile(target_roles=["Data Scientist"]),
        make_opportunity(
            title="Analyst",
            description="You will work with a Data Scientist.",
        ),
    )

    assert result.matched_roles == []
    assert result.score == 0


def test_matching_ignores_case():
    result = score_opportunity(
        make_profile(skills=["python"]),
        make_opportunity(description="PYTHON required"),
    )

    assert result.matched_skills == ["python"]
    assert result.score == 8


def test_skill_must_be_a_whole_word():
    result = score_opportunity(
        make_profile(skills=["Java", "R"]),
        make_opportunity(
            title="JavaScript Developer",
            description="Research and React experience",
        ),
    )

    assert result.matched_skills == []
    assert result.score == 0


def test_skills_with_symbols_are_matched():
    result = score_opportunity(
        make_profile(skills=["C++", "C#"]),
        make_opportunity(description="Experience with C++ and C#"),
    )

    assert result.matched_skills == ["C++", "C#"]
    assert result.score == 16


def test_skills_are_checked_in_title_and_description():
    result = score_opportunity(
        make_profile(skills=["Python", "SQL"]),
        make_opportunity(
            title="Python Developer",
            description="Strong SQL knowledge",
        ),
    )

    assert result.matched_skills == ["Python", "SQL"]
    assert result.score == 16


def test_skill_points_are_capped():
    skills = ["Python", "PyTorch", "SQL", "Docker", "Git", "Linux"]

    result = score_opportunity(
        make_profile(skills=skills),
        make_opportunity(description="Python PyTorch SQL Docker Git Linux"),
    )

    assert len(result.matched_skills) == 6
    assert result.score == 40


def test_duplicate_skills_count_once():
    result = score_opportunity(
        make_profile(skills=["Python", "python", " Python "]),
        make_opportunity(description="Python"),
    )

    assert result.matched_skills == ["Python"]
    assert result.score == 8


def test_blank_entries_are_ignored():
    result = score_opportunity(
        make_profile(target_roles=["", " "], skills=["", "  "]),
        make_opportunity(description="Anything at all"),
    )

    assert result.matched_roles == []
    assert result.matched_skills == []
    assert result.score == 0
    assert result.is_relevant is False


def test_work_mode_match():
    result = score_opportunity(
        make_profile(remote_preference="remote"),
        make_opportunity(work_mode="remote"),
    )

    assert result.work_mode == "match"
    assert result.score == 20


def test_work_mode_mismatch():
    result = score_opportunity(
        make_profile(remote_preference="remote"),
        make_opportunity(work_mode="onsite"),
    )

    assert result.work_mode == "mismatch"
    assert result.score == 0


def test_work_mode_unknown_earns_partial_points():
    result = score_opportunity(
        make_profile(remote_preference="remote"),
        make_opportunity(work_mode=None),
    )

    assert result.work_mode == "unknown"
    assert result.score == 10


def test_no_preference_counts_as_a_full_match():
    for preference in [None, "any"]:
        result = score_opportunity(
            make_profile(remote_preference=preference),
            make_opportunity(work_mode="onsite"),
        )

        assert result.work_mode == "no_preference", preference
        assert result.score == 20, preference


def test_work_mode_alone_is_not_relevant():
    result = score_opportunity(
        make_profile(remote_preference="remote"),
        make_opportunity(work_mode="remote"),
    )

    assert result.score == 20
    assert result.is_relevant is False


def test_a_single_skill_match_is_relevant():
    result = score_opportunity(
        make_profile(skills=["Python"]),
        make_opportunity(description="Python"),
    )

    assert result.is_relevant is True


def test_perfect_score_is_100():
    result = score_opportunity(
        make_profile(
            target_roles=["ML Engineer"],
            skills=["Python", "PyTorch", "SQL", "Docker", "Git"],
            remote_preference="remote",
        ),
        make_opportunity(
            title="ML Engineer",
            description="Python PyTorch SQL Docker Git",
            work_mode="remote",
        ),
    )

    assert result.score == 100
    assert result.work_mode == "match"