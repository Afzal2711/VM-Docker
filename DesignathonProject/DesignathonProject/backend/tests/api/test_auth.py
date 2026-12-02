"""Sign-in, brute-force protection and session handling."""

from conftest import OFFICER_EMAIL, PASSWORD


def login(client, email=OFFICER_EMAIL, password=PASSWORD, ip=None):
    return client.post("/api/auth/login", json={"email": email, "password": password})


def test_valid_credentials_return_a_token_and_the_user(client):
    response = login(client)
    assert response.status_code == 200
    body = response.json()
    assert body["token"] and body["user"]["email"] == OFFICER_EMAIL
    assert "password_hash" not in body["user"]


def test_seeded_priya_account_signs_in_as_action_owner(client):
    response = login(client, email="priya.nair@arthveda.in")
    assert response.status_code == 200
    assert response.json()["user"]["name"] == "Priya Nair"
    assert response.json()["user"]["role"] == "Action Owner"


def test_all_responsible_owners_can_sign_in_with_the_shared_seed_password(client):
    emails = (
        "vikram.sethi@arthveda.in",
        "rahul.mehta@arthveda.in",
        "suresh.iyer@arthveda.in",
        "meera.kulkarni@arthveda.in",
        "arjun.desai@arthveda.in",
    )
    for email in emails:
        response = login(client, email=email)
        assert response.status_code == 200, email
        assert response.json()["user"]["role"] == "Action Owner"


def test_email_is_case_insensitive(client):
    assert login(client, email=OFFICER_EMAIL.upper()).status_code == 200


def test_wrong_password_and_unknown_email_give_the_same_answer(client):
    wrong_password = login(client, password="nope")
    unknown_email = login(client, email="nobody@arthveda.in")
    assert wrong_password.status_code == unknown_email.status_code == 401
    assert wrong_password.json() == unknown_email.json()


def test_repeated_failures_lock_the_account_for_that_client(client):
    for _ in range(3):
        assert login(client, password="wrong").status_code == 401
    locked = login(client)
    assert locked.status_code == 429
    assert int(locked.headers["retry-after"]) > 0


def test_success_clears_earlier_failures(client):
    for _ in range(2):
        login(client, password="wrong")
    assert login(client).status_code == 200
    for _ in range(2):
        assert login(client, password="wrong").status_code == 401


def test_overlong_credentials_are_rejected_by_validation(client):
    response = client.post("/api/auth/login", json={"email": "a@b.co", "password": "x" * 1000})
    assert response.status_code == 422


def test_me_returns_the_signed_in_person(client, officer):
    assert client.get("/api/auth/me", headers=officer).json()["email"] == OFFICER_EMAIL


def test_suspended_accounts_lose_access_immediately(client, admin):
    invited = client.post("/api/users", headers=admin, json={"email": "temp.user@arthveda.in", "role": "Compliance Officer"})
    assert invited.status_code == 201
    token = login(client, email="temp.user@arthveda.in").json()["token"]
    session = {"Authorization": f"Bearer {token}"}
    assert client.get("/api/auth/me", headers=session).status_code == 200

    client.patch(f"/api/users/{invited.json()['id']}", headers=admin, json={"is_active": False})
    assert client.get("/api/auth/me", headers=session).status_code == 401
    assert login(client, email="temp.user@arthveda.in").status_code == 401


def test_admin_cannot_demote_or_suspend_themselves(client, admin):
    me = client.get("/api/auth/me", headers=admin).json()
    response = client.patch(f"/api/users/{me['id']}", headers=admin, json={"is_active": False})
    assert response.status_code == 422


def test_invite_rejects_invalid_email_and_unknown_role(client, admin):
    assert client.post("/api/users", headers=admin, json={"email": "not-an-email", "role": "Administrator"}).status_code == 422
    assert client.post("/api/users", headers=admin, json={"email": "x@y.co", "role": "Auditor"}).status_code == 422


def test_admin_cannot_invite_action_owner_without_a_responsible_owner(client, admin):
    response = client.post(
        "/api/users",
        headers=admin,
        json={"email": "unassigned.person@arthveda.in", "role": "Action Owner"},
    )
    assert response.status_code == 422
