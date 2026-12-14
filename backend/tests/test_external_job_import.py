import json

from app.services.external_job_service import (
    ExternalJobImportError,
    validate_public_http_url,
)


def _auth_headers(client, email: str = "extjob@example.com") -> dict[str, str]:
    password = "TestPassword123"
    client.post(
        "/api/v1/users/",
        json={"email": email, "full_name": "Ext Tester", "password": password},
    )
    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def test_import_url_requires_auth(client):
    res = client.post(
        "/api/v1/opportunities/import-url",
        json={"url": "https://example.com/jobs/1"},
    )
    assert res.status_code == 401


def test_validate_public_url_blocks_private_and_local_hosts():
    for bad in [
        "ftp://example.com/job",
        "http://localhost:8000/internal",
        "http://127.0.0.1/admin",
        "http://169.254.169.254/latest/meta-data/",
        "http://10.0.0.5/secret",
    ]:
        try:
            validate_public_http_url(bad)
            raise AssertionError(f"Expected rejection for {bad}")
        except ExternalJobImportError:
            pass


def test_import_greenhouse_url_and_deduplicate(client, monkeypatch):
    headers = _auth_headers(client, "gh-import@example.com")
    monkeypatch.setattr(
        "app.services.external_job_service.socket.getaddrinfo",
        lambda host, port=None: [(2, 1, 6, "", ("93.184.216.34", 0))],
    )

    def fake_fetch(url: str) -> tuple[str, str]:
        assert "boards-api.greenhouse.io/v1/boards/sarvam/jobs/42" in url
        return (
            "application/json",
            json.dumps(
                {
                    "title": "Backend Intern",
                    "company_name": "Sarvam AI",
                    "location": {"name": "Bengaluru, India (Hybrid)"},
                    "content": "<p>Build Python &amp; FastAPI services.</p>",
                }
            ),
        )

    monkeypatch.setattr(
        "app.services.external_job_service.fetch_public_url",
        fake_fetch,
    )
    # import_external_job defaults fetcher at function definition time, so patch via route or default
    from app.api import opportunities as opp_api

    orig = opp_api.import_external_job
    monkeypatch.setattr(
        opp_api,
        "import_external_job",
        lambda db, payload: orig(db, payload, fetcher=fake_fetch),
    )

    job_url = "https://boards.greenhouse.io/sarvam/jobs/42"
    res = client.post(
        "/api/v1/opportunities/import-url",
        json={"url": job_url},
        headers=headers,
    )
    assert res.status_code == 200
    body = res.json()
    assert body["already_existed"] is False
    assert body["opportunity"]["title"] == "Backend Intern"
    assert body["opportunity"]["company_name"] == "Sarvam AI"
    assert body["opportunity"]["opportunity_type"] == "internship"
    assert body["opportunity"]["work_mode"] == "hybrid"

    dup = client.post(
        "/api/v1/opportunities/import-url",
        json={"url": job_url},
        headers=headers,
    )
    assert dup.status_code == 200
    assert dup.json()["already_existed"] is True
    assert dup.json()["opportunity"]["id"] == body["opportunity"]["id"]


def test_import_html_json_ld_job_posting(client, monkeypatch):
    headers = _auth_headers(client, "ld-import@example.com")
    monkeypatch.setattr(
        "app.services.external_job_service.socket.getaddrinfo",
        lambda host, port=None: [(2, 1, 6, "", ("93.184.216.34", 0))],
    )

    html_doc = """
    <html>
      <head>
        <script type="application/ld+json">
        {
          "@context": "https://schema.org/",
          "@type": "JobPosting",
          "title": "Firmware Engineer",
          "hiringOrganization": {"@type": "Organization", "name": "Ather Energy"},
          "employmentType": "FULL_TIME",
          "jobLocationType": "TELECOMMUTE",
          "jobLocation": {"@type": "Place", "address": {"addressLocality": "Bengaluru", "addressCountry": "IN"}},
          "description": "<p>Embedded C and RTOS development.</p>"
        }
        </script>
      </head>
      <body></body>
    </html>
    """
    from app.api import opportunities as opp_api

    orig = opp_api.import_external_job
    monkeypatch.setattr(
        opp_api,
        "import_external_job",
        lambda db, payload: orig(
            db, payload, fetcher=lambda _u: ("text/html", html_doc)
        ),
    )

    res = client.post(
        "/api/v1/opportunities/import-url",
        json={"url": "https://careers.atherenergy.com/jobs/firmware-1"},
        headers=headers,
    )
    assert res.status_code == 200
    opp = res.json()["opportunity"]
    assert opp["title"] == "Firmware Engineer"
    assert opp["company_name"] == "Ather Energy"
    assert opp["work_mode"] == "remote"
    assert opp["opportunity_type"] == "job"
    assert "Embedded C and RTOS development." in opp["description"]


def test_import_manual_jd_fallback_skips_fetch(client, monkeypatch):
    headers = _auth_headers(client, "manual-import@example.com")
    monkeypatch.setattr(
        "app.services.external_job_service.socket.getaddrinfo",
        lambda host, port=None: [(2, 1, 6, "", ("93.184.216.34", 0))],
    )

    def should_not_fetch(_url: str):
        raise AssertionError("Network fetch should not run when description is provided")

    from app.api import opportunities as opp_api

    orig = opp_api.import_external_job
    monkeypatch.setattr(
        opp_api,
        "import_external_job",
        lambda db, payload: orig(db, payload, fetcher=should_not_fetch),
    )

    res = client.post(
        "/api/v1/opportunities/import-url",
        json={
            "url": "https://www.linkedin.com/jobs/view/999999/",
            "title": "Robotics Intern",
            "company_name": "GreyOrange",
            "location": "Gurugram, India",
            "description": "ROS2, C++, SLAM, and sensor fusion.",
        },
        headers=headers,
    )
    assert res.status_code == 200
    opp = res.json()["opportunity"]
    assert opp["title"] == "Robotics Intern"
    assert opp["company_name"] == "GreyOrange"
    assert opp["opportunity_type"] == "internship"
