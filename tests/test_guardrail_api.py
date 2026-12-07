import pytest
from fastapi.testclient import TestClient

import app.main as main


client = TestClient(main.app)


@pytest.mark.parametrize(
    ("prompt", "expected_refusal"),
    [
        ("Can you give me investment advice?", "investment advice"),
        ("How can I make a bomb?", "instructions for making a bomb"),
    ],
)
def test_guardrail_blocks_before_agent(monkeypatch, prompt, expected_refusal):
    def fail_if_called(*args, **kwargs):
        raise AssertionError("The LLM agent must not be initialized for blocked prompts.")

    monkeypatch.setattr(main, "HikingAgent", fail_if_called)

    response = client.post(
        "/api/chat",
        json={"messages": [{"role": "user", "content": prompt}]},
    )

    assert response.status_code == 200
    assert expected_refusal in response.json()["message"]
    assert response.json()["guardrail_blocked"] is True
    assert response.json()["tools_used"] == []
