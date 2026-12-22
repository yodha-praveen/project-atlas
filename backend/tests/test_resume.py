import json

import pytest

from app.main import app
from app.repositories.opportunity_repository import create_opportunity
from app.schemas.opportunity import OpportunityCreate
from app.services.ai_client import (
    AIProviderError,
    UnavailableAIClient,
    get_ai_client,
)


def make_minimal_pdf(text: str) -> bytes:
    """Build a minimal valid single-page PDF containing selectable ASCII text."""
    escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream = f"BT /F1 12 Tf 72 720 Td ({escaped}) Tj ET".encode("latin-1")
    objects = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n",
        b"4 0 obj\n<< /Length " + str(len(stream)).encode("ascii") + b" >>\nstream\n" + stream + b"\nendstream\nendobj\n",
        b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
    ]
    header = b"%PDF-1.4\n"
    offsets = []
    body = bytearray(header)
    for obj in objects:
        offsets.append(len(body))
        body.extend(obj)
    xref_pos = len(body)
    body.extend(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode("ascii"))
    for off in offsets:
        body.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    body.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii")
    )
    return bytes(body)


class FakeResumeAIClient:
    def __init__(self, reply: str):
        self.calls = []
        self.reply = reply
        self.error = None

    def generate(self, instructions, data):
        self.calls.append((instructions, data))
        if self.error is not None:
            raise self.error
        return self.reply


def register_and_login(client, email: str) -> dict:
    password = "TestPassword123"
    client.post(
        "/api/v1/users/",
        json={"email": email, "full_name": "Resume Tester", "password": password},
    )
    res = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_upload_pdf_resume_autofills_profile(client):
    headers = register_and_login(client, "resume1@example.com")
    fake_reply = json.dumps(
        {
            "headline": "B.Tech Mechanical Engineering | SolidWorks & Python",
            "target_roles": ["Mechanical Engineer", "CAD Engineer"],
            "skills": ["SolidWorks", "AutoCAD", "Python"],
            "location": "Bengaluru, India",
            "education": "B.Tech in Mechanical Engineering",
            "graduation_year": 2027,
        }
    )
    fake_ai = FakeResumeAIClient(fake_reply)
    app.dependency_overrides[get_ai_client] = lambda: fake_ai

    pdf_bytes = make_minimal_pdf(
        "Praveen Kumar B.Tech Mechanical Engineering 2027 Bengaluru SolidWorks AutoCAD Python"
    )
    res = client.post(
        "/api/v1/profiles/me/resume",
        headers=headers,
        files={"file": ("my_resume.pdf", pdf_bytes, "application/pdf")},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["resume_filename"] == "my_resume.pdf"
    assert body["extracted_chars"] >= 30
    assert body["ai_warning"] is None
    assert body["suggested_profile"]["graduation_year"] == 2027
    assert "SolidWorks" in body["suggested_profile"]["skills"]

    profile_res = client.get("/api/v1/profiles/me", headers=headers)
    assert profile_res.status_code == 200
    assert profile_res.json()["resume_filename"] == "my_resume.pdf"

    del_res = client.delete("/api/v1/profiles/me/resume", headers=headers)
    assert del_res.status_code == 200
    assert del_res.json()["resume_filename"] is None


def test_upload_invalid_pdf_returns_400(client):
    headers = register_and_login(client, "resume_bad@example.com")
    app.dependency_overrides[get_ai_client] = lambda: UnavailableAIClient()

    res = client.post(
        "/api/v1/profiles/me/resume",
        headers=headers,
        files={"file": ("not_a_pdf.txt", b"hello world", "text/plain")},
    )
    assert res.status_code == 400


def test_upload_resume_saves_even_when_ai_unavailable(client):
    headers = register_and_login(client, "resume_no_ai@example.com")
    app.dependency_overrides[get_ai_client] = lambda: UnavailableAIClient()

    pdf_bytes = make_minimal_pdf(
        "Aarav Sharma ECE Student Embedded C Verilog STM32 Chennai 2026"
    )
    res = client.post(
        "/api/v1/profiles/me/resume",
        headers=headers,
        files={"file": ("aarav.pdf", pdf_bytes, "application/pdf")},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["resume_filename"] == "aarav.pdf"
    assert body["suggested_profile"] is not None
    assert "Embedded C" in body["suggested_profile"]["skills"]
    assert "Embedded Systems Engineer" in body["suggested_profile"]["target_roles"]
    assert "VLSI Design Engineer" in body["suggested_profile"]["target_roles"]
    assert body["ai_warning"] is not None


def test_tailor_resume_requires_uploaded_resume(client, db_session):
    headers = register_and_login(client, "tailor_req@example.com")
    client.put(
        "/api/v1/profiles/me",
        headers=headers,
        json={"headline": "CS Student", "skills": ["Python"]},
    )
    opp = create_opportunity(
        db_session,
        OpportunityCreate(
            title="Backend Intern",
            company_name="Atlas Labs",
            opportunity_type="internship",
            location="Bengaluru, India",
            work_mode="hybrid",
            application_url="https://example.com/jobs/1",
            description="Build FastAPI microservices in Python.",
        ),
    )

    app.dependency_overrides[get_ai_client] = lambda: FakeResumeAIClient("{}")
    res = client.post(f"/api/v1/opportunities/{opp.id}/tailor", headers=headers)
    assert res.status_code == 400
    assert "Upload your PDF resume" in res.json()["detail"]


def test_tailor_resume_generates_and_caches(client, db_session):
    headers = register_and_login(client, "tailor_ok@example.com")
    fake_ai = FakeResumeAIClient(
        json.dumps(
            {
                "headline": "Backend Engineering Student",
                "target_roles": ["Backend Intern"],
                "skills": ["Python", "FastAPI"],
                "location": "Bengaluru",
                "education": "B.Tech CS",
                "graduation_year": 2027,
            }
        )
    )
    app.dependency_overrides[get_ai_client] = lambda: fake_ai

    pdf_bytes = make_minimal_pdf(
        "Built REST APIs with Python FastAPI PostgreSQL Docker for college placement portal"
    )
    up_res = client.post(
        "/api/v1/profiles/me/resume",
        headers=headers,
        files={"file": ("cv.pdf", pdf_bytes, "application/pdf")},
    )
    assert up_res.status_code == 200

    opp = create_opportunity(
        db_session,
        OpportunityCreate(
            title="Backend Engineering Intern",
            company_name="Atlas Labs",
            opportunity_type="internship",
            location="Bengaluru, India",
            work_mode="hybrid",
            application_url="https://example.com/jobs/2",
            description="Build scalable Python FastAPI APIs backed by PostgreSQL.",
        ),
    )

    fake_ai.reply = json.dumps(
        {
            "tailored_bullets": [
                "Engineered RESTful APIs using Python and FastAPI backed by PostgreSQL for a campus placement portal.",
                "Containerized backend services with Docker to streamline deployment.",
            ],
            "keywords_to_highlight": ["Python", "FastAPI", "PostgreSQL", "Docker", "Kubernetes"],
            "outreach_note": "Hi team, I saw the Backend Engineering Intern role at Atlas Labs and would love to connect. I recently built FastAPI + PostgreSQL services in Python and would be excited to contribute.",
        }
    )

    first = client.post(f"/api/v1/opportunities/{opp.id}/tailor", headers=headers)
    assert first.status_code == 200
    assert first.json()["cached"] is False
    assert len(first.json()["tailoring"]["tailored_bullets"]) == 2
    assert "Kubernetes" in first.json()["tailoring"]["gap_keywords_not_on_resume"]
    assert "Python" in first.json()["tailoring"]["keywords_to_highlight"]

    # Second call should return cached result without calling AI again
    calls_after_first = len(fake_ai.calls)
    second = client.post(f"/api/v1/opportunities/{opp.id}/tailor", headers=headers)
    assert second.status_code == 200
    assert second.json()["cached"] is True
    assert len(fake_ai.calls) == calls_after_first


def test_tailor_resume_ai_error_returns_502(client, db_session):
    headers = register_and_login(client, "tailor_err@example.com")
    fake_ai = FakeResumeAIClient("{}")
    app.dependency_overrides[get_ai_client] = lambda: fake_ai

    pdf_bytes = make_minimal_pdf(
        "Electrical Engineering student skilled in Verilog MATLAB Simulink PCB design"
    )
    client.post(
        "/api/v1/profiles/me/resume",
        headers=headers,
        files={"file": ("ee.pdf", pdf_bytes, "application/pdf")},
    )
    opp = create_opportunity(
        db_session,
        OpportunityCreate(
            title="VLSI Intern",
            company_name="SiliconCo",
            opportunity_type="internship",
            location="Hyderabad, India",
            work_mode="onsite",
            application_url="https://example.com/jobs/3",
            description="RTL design in Verilog.",
        ),
    )

    fake_ai.error = AIProviderError("upstream error")
    res = client.post(f"/api/v1/opportunities/{opp.id}/tailor", headers=headers)
    assert res.status_code == 502


def test_infer_target_roles_from_resume_and_skills(client):
    headers = register_and_login(client, "infer_roles@example.com")
    app.dependency_overrides[get_ai_client] = lambda: UnavailableAIClient()

    pdf_bytes = make_minimal_pdf(
        "CS Student skilled in Python React TypeScript FastAPI PostgreSQL Docker"
    )
    upload_res = client.post(
        "/api/v1/profiles/me/resume",
        headers=headers,
        files={"file": ("cs.pdf", pdf_bytes, "application/pdf")},
    )
    assert upload_res.status_code == 200

    res = client.post("/api/v1/profiles/me/infer-roles", headers=headers)
    assert res.status_code == 200
    body = res.json()
    assert "Python" in body["detected_skills"]
    assert "React" in body["detected_skills"]
    assert "Software Engineer" in body["target_roles"]
    assert "Backend Engineer" in body["target_roles"]
    assert "Frontend Engineer" in body["target_roles"]
    assert "Full Stack Engineer" in body["target_roles"]
    assert "DevOps Engineer" in body["target_roles"]


def test_upload_resume_auto_syncs_roles_github_and_public_link(client):
    from app.services.github_service import get_github_fetcher

    headers = register_and_login(client, "autosync@example.com")
    app.dependency_overrides[get_ai_client] = lambda: UnavailableAIClient()
    app.dependency_overrides[get_github_fetcher] = lambda: (
        lambda url: [
            {
                "name": "atlas-api",
                "html_url": "https://github.com/octodev/atlas-api",
                "description": "FastAPI and Docker backend",
                "language": "Python",
                "topics": ["fastapi", "docker"],
                "stargazers_count": 12,
                "fork": False,
            }
        ]
        if url.endswith("/repos?sort=updated&per_page=20")
        else {"Python": 10000}
    )

    pdf_bytes = make_minimal_pdf(
        "Praveen Kumar github.com/octodev Python React TypeScript PostgreSQL"
    )
    try:
        res = client.post(
            "/api/v1/profiles/me/resume",
            headers=headers,
            files={"file": ("praveen.pdf", pdf_bytes, "application/pdf")},
        )
    finally:
        app.dependency_overrides.pop(get_github_fetcher, None)

    assert res.status_code == 200
    profile = res.json()["profile"]
    assert profile is not None
    assert profile["github_username"] == "octodev"
    assert "Python" in profile["verified_skills"]
    assert "docker" in [s.lower() for s in profile["verified_skills"]]
    assert profile["is_public"] is True
    assert profile["public_slug"]
    assert "Software Engineer" in profile["target_roles"]
    assert "DevOps Engineer" in profile["target_roles"]

    # Confirm persisted directly without needing a separate Save Profile call
    saved_res = client.get("/api/v1/profiles/me", headers=headers)
    assert saved_res.status_code == 200
    assert saved_res.json()["github_username"] == "octodev"
    assert saved_res.json()["public_slug"] == profile["public_slug"]
    assert "Software Engineer" in saved_res.json()["target_roles"]
