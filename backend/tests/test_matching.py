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


def test_skill_only_match_without_role_is_not_relevant():
    result = score_opportunity(
        make_profile(skills=["Python"]),
        make_opportunity(description="Python"),
    )

    assert result.is_relevant is False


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


def test_role_matches_via_synonym_map():
    result = score_opportunity(
        make_profile(target_roles=["ML Engineer"]),
        make_opportunity(title="Machine Learning Engineer"),
    )

    assert result.matched_roles == ["ML Engineer"]
    assert result.score == 40

    reverse = score_opportunity(
        make_profile(target_roles=["Machine Learning Engineer"]),
        make_opportunity(title="ML Engineer"),
    )
    assert reverse.matched_roles == ["Machine Learning Engineer"]


def test_skill_matches_via_synonym_map():
    result = score_opportunity(
        make_profile(skills=["NLP", "Artificial Intelligence"]),
        make_opportunity(
            description="Work on Natural Language Processing and AI systems."
        ),
    )

    assert result.matched_skills == ["NLP", "Artificial Intelligence"]
    assert result.score == 16


def test_hybrid_gets_partial_credit_for_remote_or_onsite_preference():
    remote_pref = score_opportunity(
        make_profile(remote_preference="remote"),
        make_opportunity(work_mode="hybrid"),
    )
    hybrid_pref = score_opportunity(
        make_profile(remote_preference="hybrid"),
        make_opportunity(work_mode="onsite"),
    )

    assert remote_pref.work_mode == "partial"
    assert remote_pref.score == 10
    assert hybrid_pref.work_mode == "partial"
    assert hybrid_pref.score == 10


def test_location_match_adds_bonus_and_caps_at_100():
    profile = SimpleNamespace(
        target_roles=["ML Engineer"],
        skills=["Python", "PyTorch", "SQL", "Docker", "Git"],
        remote_preference="remote",
        location="Bengaluru",
    )
    opp = SimpleNamespace(
        title="ML Engineer",
        description="Python PyTorch SQL Docker Git",
        work_mode="remote",
        location="Bengaluru, India",
    )

    result = score_opportunity(profile, opp)
    assert result.location_match is True
    assert result.score == 100


def test_senior_title_applies_penalty_unless_targeted():
    junior_profile = make_profile(target_roles=["ML Engineer"])
    senior_opp = make_opportunity(title="Senior ML Engineer")

    penalized = score_opportunity(junior_profile, senior_opp)
    assert penalized.experience_mismatch is True
    assert penalized.score == 30

    senior_profile = make_profile(target_roles=["Senior ML Engineer"])
    not_penalized = score_opportunity(senior_profile, senior_opp)
    assert not_penalized.experience_mismatch is False
    assert not_penalized.score == 40


def test_all_engineering_stream_synonyms_match():
    swe = score_opportunity(
        make_profile(target_roles=["SWE"], skills=["CAD", "VLSI"]),
        make_opportunity(
            title="Software Engineer",
            description="Requires Computer Aided Design and Very Large Scale Integration.",
        ),
    )
    assert swe.matched_roles == ["SWE"]
    assert swe.matched_skills == ["CAD", "VLSI"]
    assert swe.score == 56


def test_sde_matches_software_engineer_and_developer_titles():
    profile = make_profile(target_roles=["SDE"])
    for title in (
        "Software Engineer",
        "Software Developer",
        "SWE Intern",
        "Software Development Engineer - 1",
    ):
        result = score_opportunity(profile, make_opportunity(title=title))
        assert result.matched_roles == ["SDE"], title
        assert result.is_relevant is True, title