from __future__ import annotations

import json
from math import pi

import cadquery as cq
import httpx
import pytest
from fastapi.testclient import TestClient

import app.main as main
from app.geometry.engine import GeometryEngine
from app.schemas import ModelDocument
from app.services.settings import DOUBAO_BASE_URL, DOUBAO_MODEL, RuntimeLLMSettings
from app.services.state import ModelStateStore


A = "生成一个直径80毫米、高30毫米的圆柱体。"
B = "在刚才的圆柱体中心开一个直径20毫米的贯穿孔。"
C = "将这个圆柱体的高度改为50毫米。"
CYLINDER = {"id": "original_cylinder", "type": "cylinder", "parameters": {"radius": 40, "height": 30}, "inputs": []}
HOLE = {"id": "center_hole", "type": "hole", "parameters": {"diameter": 20, "through": True}, "inputs": [CYLINDER["id"]]}
ADD_HOLE = {"action": "add_operation", "operation": HOLE, "outputs": [HOLE["id"]]}


@pytest.fixture
def mock_chat(monkeypatch, tmp_path):
    monkeypatch.setattr(main, "store", ModelStateStore(tmp_path / "project.json", ModelDocument()))
    monkeypatch.setenv("LLM_MODE", "auto")
    monkeypatch.setenv("LLM_MAX_RETRIES", "2")
    monkeypatch.setattr("app.llm.client.resolve_runtime_settings", lambda: RuntimeLLMSettings(
        "fixture-only", DOUBAO_BASE_URL, DOUBAO_MODEL, "mock",
    ))
    calls = []
    replies = iter(())

    def fake_post(url, **kwargs):
        payload = kwargs["json"]
        calls.append(payload)
        assert url == f"{DOUBAO_BASE_URL}/chat/completions"
        assert payload["model"] == DOUBAO_MODEL
        reply = next(replies)
        if isinstance(reply, httpx.Response):
            return reply
        content = reply if isinstance(reply, str) else json.dumps(reply)
        return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})

    monkeypatch.setattr(httpx, "post", fake_post)

    def run(*responses):
        nonlocal replies
        replies = iter(responses)
        return TestClient(main.app), calls

    return run


def assert_through_hole(data, height):
    assert data["valid"] and data["bounds"]["z"] == pytest.approx(height)
    assert data["volume"] == pytest.approx(pi * (40**2 - 10**2) * height)
    shape = GeometryEngine().build(ModelDocument.model_validate(data["model"]))
    assert shape.isValid() and len(shape.Solids()) == 1
    for z in (-height / 2 + 0.1, 0, height / 2 - 0.1):
        assert not shape.isInside(cq.Vector(0, 0, z))
        assert shape.isInside(cq.Vector(20, 0, z))


def test_mock_multiturn_repair_keeps_real_geometry_and_history(mock_chat):
    missing_operation = {"action": "add_operation", "operations": [HOLE]}
    wrong_id = {"action": "update_parameters", "updates": [{"operation_id": "cylinder1", "parameter": "height", "value": 50}]}
    correct_id = {"action": "update_parameters", "updates": [{"operation_id": CYLINDER["id"], "parameter": "height", "value": 50}]}
    client, calls = mock_chat(
        {"action": "replace_model", "model": {"operations": [CYLINDER], "outputs": [CYLINDER["id"]]}},
        missing_operation, ADD_HOLE, wrong_id, correct_id,
    )
    assert client.get("/api/model/current").json()["model"]["operations"] == []

    a = client.post("/api/chat", json={"message": A})
    assert a.status_code == 200
    assert a.json()["llm_request"]["source"] == "mock"
    assert a.json()["llm_request"]["upstream_request_id"] is None
    assert a.json()["volume"] == pytest.approx(pi * 40**2 * 30)
    b = client.post("/api/chat", json={"message": B})
    assert b.status_code == 200
    assert_through_hole(b.json(), 30)
    c = client.post("/api/chat", json={"message": C})
    assert c.status_code == 200
    assert_through_hole(c.json(), 50)
    assert c.json()["model"]["operations"][1] == HOLE

    a_context, b_context, _, c_context, _ = [json.loads(call["messages"][1]["content"]) for call in calls]
    assert a_context["current_model"]["operations"] == []
    assert b_context["current_model"]["operations"] == [CYLINDER]
    assert c_context["current_model"]["operations"] == [CYLINDER, HOLE]
    assert c_context["current_model"]["outputs"] == [HOLE["id"]]
    assert [turn["content"] for turn in c_context["conversation"] if turn["role"] == "user"] == [A, B]
    assert "operation" in calls[2]["messages"][-1]["content"]
    assert "cylinder1" in calls[4]["messages"][-1]["content"]
    assert all(call["response_format"]["type"] == "json_schema" for call in calls)
    assert len(main.store.history) == 4
    assert_through_hole(client.post("/api/model/undo").json(), 30)
    assert_through_hole(client.post("/api/model/redo").json(), 50)


@pytest.mark.parametrize("bad_plan,detail", [
    ("not-json", "合法 JSON"),
    ({"action": "add_operation"}, "operation"),
    ({"action": "update_parameters", "updates": [{}]}, "operation_id"),
    ({"action": "add_operation", "operation": {**HOLE, "inputs": ["missing"]}, "outputs": [HOLE["id"]]}, "missing"),
    ({"action": "add_operation", "operation": {**HOLE, "type": "python"}, "outputs": [HOLE["id"]]}, "type"),
])
def test_bad_plan_is_bounded_and_does_not_commit(mock_chat, bad_plan, detail):
    client, calls = mock_chat(bad_plan, bad_plan, bad_plan)
    response = client.post("/api/chat", json={"message": B})
    assert response.status_code == 422
    assert detail in response.json()["detail"]
    assert len(calls) == 3
    assert main.store.current.operations == []
    assert main.store.conversation == []
    assert not main.store.state_path.exists()


def test_ark_schema_rejection_falls_back_with_local_validation(mock_chat):
    schema_error = httpx.Response(400, json={"error": {"param": "response_format"}})
    client, calls = mock_chat(schema_error, {"action": "add_operation"}, {"action": "clarify", "question": "需要哪个实体？"})
    response = client.post("/api/chat", json={"message": B})
    assert response.status_code == 409
    assert response.json()["detail"] == "需要哪个实体？"
    assert [call["response_format"]["type"] for call in calls] == ["json_schema", "json_object", "json_object"]
    assert main.store.current.operations == []


def test_geometrically_invalid_hole_does_not_commit(mock_chat):
    oversize_hole = {**HOLE, "parameters": {"diameter": 200, "through": True}}
    client, _ = mock_chat(
        {"action": "replace_model", "model": {"operations": [CYLINDER], "outputs": [CYLINDER["id"]]}},
        {**ADD_HOLE, "operation": oversize_hole},
    )
    a = client.post("/api/chat", json={"message": A})
    assert a.status_code == 200
    failed = client.post("/api/chat", json={"message": B})
    assert failed.status_code == 422
    assert "完全位于" in failed.json()["detail"]
    assert client.get("/api/model/current").json()["model"] == a.json()["model"]
    assert len(main.store.history) == 2
    assert [turn["content"] for turn in main.store.conversation if turn["role"] == "user"] == [A]
