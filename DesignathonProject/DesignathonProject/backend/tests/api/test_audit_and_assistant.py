"""The audit trail and the assistant take the person from the session, never from the request."""


def test_audit_entries_cannot_be_written_in_someone_elses_name(client, officer):
    response = client.post("/api/audit", headers=officer, json={
        "actor": "Admin User", "action": "Updated system settings", "target": "System settings",
    })
    assert response.status_code == 201
    assert response.json()["actor"] == "Ananya Rao"


def test_audit_input_is_length_limited(client, officer):
    response = client.post("/api/audit", headers=officer, json={"action": "x" * 500, "target": "t"})
    assert response.status_code == 422


def test_assistant_records_the_signed_in_asker(client, app, officer):
    response = client.post("/api/assistant/ask", headers=officer, json={"question": "Can I share my password?", "asked_by": "Spoofed"})
    assert response.status_code == 200
    assert app.state.assistant_service.asked[-1] == ("Can I share my password?", "Ananya Rao")


def test_assistant_is_rate_limited_per_person(client, officer):
    codes = [client.post("/api/assistant/ask", headers=officer, json={"question": "hi"}).status_code for _ in range(3)]
    assert codes == [200, 200, 429]


def test_assistant_question_length_is_limited(client, officer):
    assert client.post("/api/assistant/ask", headers=officer, json={"question": "x" * 2001}).status_code == 422
    assert client.post("/api/assistant/ask", headers=officer, json={"question": ""}).status_code == 422
