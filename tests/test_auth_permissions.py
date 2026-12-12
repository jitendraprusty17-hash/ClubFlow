from tests.conftest import login_as, logout


def test_root_renders_clubflow_landing_without_ravia(client):
    resp = client.get("/", follow_redirects=True)
    assert resp.status_code == 200
    assert b"ClubFlow" in resp.data
    assert b"Maximize your efficiency with ClubFlow" in resp.data
    assert b"/login" in resp.data
    assert b"Ravia" not in resp.data


def test_login_by_email_and_username(client):
    resp = login_as(client, "tech.coordinator@clubflow.demo", "TechCoord@123")
    assert resp.status_code == 200
    assert b"Budget Requests, Clearly Managed" in resp.data
    logout(client)

    resp = login_as(client, "tech_subcoordinator", "TechSub@123")
    assert resp.status_code == 200
    assert b"Verification Queue" in resp.data
    logout(client)

    resp = login_as(client, "tech_faculty", "TechFaculty@123")
    assert resp.status_code == 200
    assert b"Faculty Approval Center" in resp.data


def test_invalid_login_rejected(client):
    resp = client.post(
        "/login",
        data={"identifier": "tech.coordinator@clubflow.demo", "password": "wrong"},
        follow_redirects=True,
    )
    assert resp.status_code == 401
    assert b"Invalid credentials" in resp.data


def test_demo_login_works(client):
    resp = client.post(
        "/demo-login",
        data={"email": "arts.faculty@clubflow.demo"},
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert b"Cultural Arts Club" in resp.data


def test_club_isolation_between_tech_and_arts(client, app):
    # Tech Coordinator creates a request
    login_as(client, "tech.coordinator@clubflow.demo", "TechCoord@123")
    resp = client.post(
        "/budgets/create",
        data={
            "event_name": "Tech Hackathon 2026",
            "description": "Private tech club event",
            "item_name[]": ["Venue"],
            "item_amount[]": ["5000"],
        },
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert b"Tech Hackathon 2026" in resp.data
    logout(client)

    # Arts Coordinator cannot view Tech's request
    login_as(client, "arts.coordinator@clubflow.demo", "ArtsCoord@123")
    assert client.get("/budgets/1").status_code == 403
    logout(client)

    # Arts Sub-Coordinator cannot view Tech's request
    login_as(client, "arts.subcoordinator@clubflow.demo", "ArtsSub@123")
    assert client.get("/budgets/1").status_code == 403
    logout(client)

    # Tech Sub-Coordinator verifies and forwards
    login_as(client, "tech.subcoordinator@clubflow.demo", "TechSub@123")
    resp = client.post("/budgets/1/verify", data={"remarks": "Looks complete"}, follow_redirects=True)
    assert resp.status_code == 200
    logout(client)

    # Arts Faculty still cannot view Tech's request
    login_as(client, "arts.faculty@clubflow.demo", "ArtsFaculty@123")
    assert client.get("/budgets/1").status_code == 403


def test_forgot_and_reset_password_flow(client):
    resp = client.post(
        "/forgot-password",
        data={"email": "tech.coordinator@clubflow.demo"},
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert b"/reset-password/" in resp.data
    html = resp.data.decode("utf-8")
    start = html.index("/reset-password/")
    end = html.index('"', start)
    reset_url = html[start:end]

    resp = client.post(
        reset_url,
        data={"password": "NewPassword@2026", "confirm_password": "NewPassword@2026"},
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert b"Your password has been updated" in resp.data

    resp = login_as(client, "tech.coordinator@clubflow.demo", "NewPassword@2026")
    assert b"Budget Requests, Clearly Managed" in resp.data
