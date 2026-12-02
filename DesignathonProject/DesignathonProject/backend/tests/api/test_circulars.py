"""Regulation upload validation, source viewing, audit attribution and deletion rights."""

from conftest import PASSWORD, PDF_BYTES, wait_until


def upload(client, headers, data=PDF_BYTES, name="SEBI circular.pdf", **params):
    return client.post("/api/circulars", headers=headers, params=params, files={"file": (name, data, "application/pdf")})


def test_non_pdf_is_refused(client, officer):
    assert upload(client, officer, data=b"MZ\x90\x00 executable", name="evil.pdf").status_code == 415


def test_empty_file_is_refused(client, officer):
    assert upload(client, officer, data=b"").status_code == 400


def test_oversized_file_is_refused(client, officer):
    assert upload(client, officer, data=PDF_BYTES + b"0" * (1024 * 1024 + 10)).status_code == 413


def test_upload_is_attributed_to_the_signed_in_person_and_name_is_sanitised(client, app, officer):
    response = client.post(
        "/api/circulars", headers=officer, data={"actor": "Someone Else"},
        files={"file": ("../../secret/../SEBI-2026.pdf", PDF_BYTES + b"unique-1", "application/pdf")},
    )
    assert response.status_code == 202, response.text
    circular = response.json()["circular"]
    assert circular["file_name"] == "SEBI-2026.pdf"

    audit = client.get("/api/audit", headers=officer, params={"circular_id": circular["id"]}).json()
    assert audit[0]["actor"] == "Ananya Rao"
    assert wait_until(lambda: circular["id"] in app.state.pipeline.runs)


def test_identical_upload_is_reported_as_duplicate(client, officer):
    first = upload(client, officer, data=PDF_BYTES + b"unique-2")
    second = upload(client, officer, data=PDF_BYTES + b"unique-2")
    assert first.status_code == 202 and second.status_code == 200
    assert second.json()["duplicate"] is True


def test_source_pdf_is_served_inline(client, officer):
    circular = upload(client, officer, data=PDF_BYTES + b"unique-3").json()["circular"]
    response = client.get(f"/api/circulars/{circular['id']}/source", headers=officer)
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.headers["content-disposition"].startswith("inline")
    assert response.content.startswith(b"%PDF-")


def test_only_administrators_delete_and_the_audit_names_them(client, app, officer, admin):
    circular = upload(client, officer, data=PDF_BYTES + b"unique-4").json()["circular"]
    assert wait_until(lambda: not app.state.circular_service.is_processing(circular["id"]))
    assert client.delete(f"/api/circulars/{circular['id']}", headers=officer).status_code == 403
    assert client.delete(f"/api/circulars/{circular['id']}", headers=admin, params={"actor": "Spoofed"}).status_code == 204
    assert client.get(f"/api/circulars/{circular['id']}", headers=admin).status_code == 404

    removal = [event for event in client.get("/api/audit", headers=admin).json() if event["action"] == "Removed circular"]
    assert removal[0]["actor"] == "Admin User"


def test_action_owner_submits_work_for_compliance_and_policy_update(client, officer, admin, monkeypatch):
    sign_in = client.post(
        "/api/auth/login",
        json={"email": "priya.nair@arthveda.in", "password": PASSWORD},
    )
    assert sign_in.status_code == 200
    action_owner = {"Authorization": f"Bearer {sign_in.json()['token']}"}

    assigned = upload(client, officer, data=PDF_BYTES + b"priya-action-regulation")
    other = upload(client, officer, data=PDF_BYTES + b"other-action-regulation")
    assigned_id = assigned.json()["circular"]["id"]
    other_id = other.json()["circular"]["id"]
    owned_code = "PRIYA-ACTION-1"
    other_code = "OTHER-ACTION-1"
    section_id = f"TEST-POLICY-{assigned_id}"
    initial_policy = "Existing approved policy wording."
    first_proposal = "The owner's first proposed revision."
    final_proposal = "The owner's revised policy wording."
    policy_update = {
        "section_id": section_id,
        "title": "Customer due diligence",
        "current_text": initial_policy,
        "proposed_text": "Draft wording from the action plan.",
        "change_note": "Clarify the review evidence to retain.",
    }

    async def add_actions():
        from datetime import date, datetime, timezone

        from database.models import (
            ActionItem,
            ActionPlan,
            ActionStatus,
            Circular,
            GraphNode,
            Obligation,
            ResponsibleOwner,
            ReviewStatus,
        )
        from repositories.owner_repository import owner_snapshot

        priya = await ResponsibleOwner.get(email__iexact="priya.nair@arthveda.in")
        another_owner = await ResponsibleOwner.filter(is_active=True).exclude(id=priya.id).first()
        assert another_owner is not None
        await GraphNode.create(
            id=section_id,
            label="PolicySection",
            properties={"title": "Customer due diligence", "breadcrumb": "Policy / CDD", "text": initial_policy},
            embedding=[0.1, 0.2, 0.3],
        )
        for circular_id, code, owner in (
            (assigned_id, owned_code, priya),
            (other_id, other_code, another_owner),
        ):
            circular = await Circular.get(id=circular_id)
            obligation_code = f"OBL-{circular_id}"
            await Obligation.create(
                circular=circular,
                code=obligation_code,
                clause_ref="2.2",
                position=1,
                citation="A verified source clause.",
                text="Collect and verify the required client information.",
                obligated_entity="Arthveda Securities",
                obligation_type="process",
                topic="Client information",
                confidence="high",
                quote_verified=True,
                applicable=True,
            )
            plan = await ActionPlan.create(
                circular=circular,
                summary="Test remediation plan",
                model="test",
                review_status=ReviewStatus.APPROVED,
                generated_at=datetime.now(timezone.utc),
            )
            await ActionItem.create(
                plan=plan,
                code=code,
                position=1,
                title="Complete assigned remediation",
                description="Document the remediation work",
                action_type="policy_update",
                priority="medium",
                owner_id=owner.id,
                owner=owner_snapshot(owner),
                obligation_codes=[obligation_code],
                due_date=date.today(),
                due_date_basis="Test",
                source="llm",
                status=ActionStatus.OPEN,
                review_status=ReviewStatus.APPROVED,
                policy_updates=[policy_update] if code == owned_code else [],
            )

    client.portal.call(add_actions)
    assert client.get("/api/circulars", headers=action_owner).status_code == 403
    assert client.get("/api/findings", headers=action_owner).status_code == 403
    listed = client.get("/api/actions", headers=action_owner)
    assert listed.status_code == 200
    assert [action["code"] for action in listed.json()] == [owned_code]
    assigned_owner_id = listed.json()[0]["owner_id"]
    assert assigned_owner_id
    assert client.get(f"/api/actions/{other_code}", headers=action_owner).status_code == 404
    own_obligations = client.get(f"/api/actions/{owned_code}/obligations", headers=action_owner)
    assert own_obligations.status_code == 200, own_obligations.text
    assert [obligation["code"] for obligation in own_obligations.json()] == [f"OBL-{assigned_id}"]
    assert client.get(f"/api/actions/{other_code}/obligations", headers=action_owner).status_code == 404
    source_pdf = client.get(f"/api/actions/{owned_code}/regulation-source/document", headers=action_owner)
    assert source_pdf.status_code == 200
    assert source_pdf.headers["content-type"] == "application/pdf"
    assert client.patch(
        f"/api/actions/{other_code}", headers=action_owner, json={"status": "in_progress"}
    ).status_code == 404
    assert client.patch(
        f"/api/actions/{owned_code}", headers=action_owner, json={"owner_id": "OWN-AS10427"}
    ).status_code == 422
    assert client.patch(
        f"/api/actions/{owned_code}", headers=admin, json={"owner_id": "OWN-AS10233"}
    ).status_code == 422
    started = client.patch(
        f"/api/actions/{owned_code}", headers=action_owner, json={"status": "in_progress"}
    )
    assert started.status_code == 200, started.text
    assert started.json()["status"] == "in_progress"
    assert client.patch(
        f"/api/actions/{owned_code}", headers=action_owner, json={"status": "submitted"}
    ).status_code == 422
    assert client.post(
        f"/api/actions/{owned_code}/verification",
        headers=action_owner,
        json={"decision": "approved"},
    ).status_code == 403
    submitted = client.post(
        f"/api/actions/{owned_code}/submission",
        headers=action_owner,
        json={
            "completion_notes": "Updated the CDD procedure and attached the review evidence.",
            "policy_updates": [{"section_id": section_id, "proposed_text": first_proposal}],
        },
    )
    assert submitted.status_code == 200, submitted.text
    assert submitted.json()["status"] == "submitted"
    assert submitted.json()["completion_notes"] == "Updated the CDD procedure and attached the review evidence."
    officer_actions = client.get("/api/actions", headers=officer).json()
    assert next(action for action in officer_actions if action["code"] == owned_code)["status"] == "submitted"

    requested = client.post(
        f"/api/actions/{owned_code}/verification",
        headers=officer,
        json={"decision": "changes_requested", "comment": "Include the retention period in the procedure."},
    )
    assert requested.status_code == 200, requested.text
    assert requested.json()["status"] == "in_progress"
    assert requested.json()["owner_id"] == assigned_owner_id
    assert requested.json()["verification_comment"] == "Include the retention period in the procedure."
    owner_actions = client.get("/api/actions", headers=action_owner).json()
    returned_action = next(action for action in owner_actions if action["code"] == owned_code)
    assert returned_action["status"] == "in_progress"
    assert returned_action["owner_id"] == assigned_owner_id
    assert returned_action["verification_comment"] == "Include the retention period in the procedure."

    resubmitted = client.post(
        f"/api/actions/{owned_code}/submission",
        headers=action_owner,
        json={
            "completion_notes": "Added the retention period and verified the procedure.",
            "policy_updates": [{"section_id": section_id, "proposed_text": first_proposal}],
        },
    )
    assert resubmitted.status_code == 200, resubmitted.text
    assert resubmitted.json()["status"] == "submitted"
    returned_without_comment = client.post(
        f"/api/actions/{owned_code}/verification",
        headers=officer,
        json={"decision": "changes_requested"},
    )
    assert returned_without_comment.status_code == 200, returned_without_comment.text
    assert returned_without_comment.json()["status"] == "in_progress"
    assert returned_without_comment.json()["owner_id"] == assigned_owner_id
    assert returned_without_comment.json()["verification_comment"] is None

    final_resubmission = client.post(
        f"/api/actions/{owned_code}/submission",
        headers=action_owner,
        json={
            "completion_notes": "Added the retention period, clarified the process, and verified the procedure.",
            "policy_updates": [{"section_id": section_id, "proposed_text": final_proposal}],
        },
    )
    assert final_resubmission.status_code == 200, final_resubmission.text
    assert final_resubmission.json()["status"] == "submitted"

    class FakeEmbeddingModel:
        async def aembed(self, texts):
            assert len(texts) == 1
            return [[0.9, 0.8, 0.7]]

    monkeypatch.setattr(
        "services.company_graph.policy_updates.get_embedding_model",
        lambda: FakeEmbeddingModel(),
    )
    approved = client.post(
        f"/api/actions/{owned_code}/verification",
        headers=officer,
        json={"decision": "approved"},
    )
    assert approved.status_code == 200, approved.text
    assert approved.json()["status"] == "done"
    assert approved.json()["policy_updates"][0]["proposed_text"] == final_proposal

    async def read_updated_policy():
        from database.models import GraphNode

        return await GraphNode.get(id=section_id)

    updated_section = client.portal.call(read_updated_policy)
    assert updated_section.properties["text"] == final_proposal
    assert updated_section.embedding == [0.9, 0.8, 0.7]
    owner_actions = client.get("/api/actions", headers=action_owner).json()
    assert next(action for action in owner_actions if action["code"] == owned_code)["status"] == "done"
    assert client.patch(
        f"/api/actions/{owned_code}", headers=action_owner, json={"status": "done"}
    ).status_code == 422
