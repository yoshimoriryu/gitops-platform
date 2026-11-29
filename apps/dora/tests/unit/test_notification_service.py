import json
from unittest.mock import AsyncMock, patch

import pytest

from app.services.notification import (
    send_approval_request,
    send_decision_notify,
    send_login_code,
)


@pytest.mark.asyncio
async def test_send_login_code_publishes_to_sqs():
    with patch("app.services.notification._publish", new_callable=AsyncMock) as mock_publish:
        await send_login_code("user@example.com", "User", "123456")

    mock_publish.assert_called_once()
    msg = mock_publish.call_args[0][0]
    assert msg["type"] == "login_code"
    assert msg["to"] == "user@example.com"
    assert msg["name"] == "User"
    assert msg["code"] == "123456"


@pytest.mark.asyncio
async def test_send_approval_request_publishes_to_sqs():
    with patch("app.services.notification._publish", new_callable=AsyncMock) as mock_publish:
        await send_approval_request(
            "approver@example.com", "PM Name", "My Project"
        )

    msg = mock_publish.call_args[0][0]
    assert msg["type"] == "approval_request"
    assert msg["to"] == "approver@example.com"
    assert msg["pm_name"] == "PM Name"
    assert msg["project_name"] == "My Project"
    # approval_token was dropped — the email is notification-only now.
    assert "approval_token" not in msg


@pytest.mark.asyncio
async def test_send_decision_notify_approved():
    with patch("app.services.notification._publish", new_callable=AsyncMock) as mock_publish:
        await send_decision_notify("pm@example.com", "Cool Project", "approved", None, 42)

    msg = mock_publish.call_args[0][0]
    assert msg["type"] == "approval_decision"
    assert msg["decision"] == "approved"
    assert msg["project_name"] == "Cool Project"
    assert msg["estimate_id"] == 42
    assert msg["comment"] == ""


@pytest.mark.asyncio
async def test_send_decision_notify_rejected_includes_comment():
    with patch("app.services.notification._publish", new_callable=AsyncMock) as mock_publish:
        await send_decision_notify("pm@example.com", "Project", "rejected", "Budget too high", 42)

    msg = mock_publish.call_args[0][0]
    assert msg["decision"] == "rejected"
    assert msg["comment"] == "Budget too high"


@pytest.mark.asyncio
async def test_publish_sends_json_body_to_sqs_client():
    """End-to-end-ish: verify _publish serializes and calls boto3 client."""
    fake_client = type("FakeSQS", (), {"send_message": lambda self, **kw: kw})()
    captured = {}

    def fake_send(**kwargs):
        captured.update(kwargs)
        return {}

    fake_client.send_message = fake_send

    with patch("app.services.notification._client", return_value=fake_client):
        await send_login_code("u@x.com", "U", "123456")

    assert "QueueUrl" in captured
    assert "MessageBody" in captured
    parsed = json.loads(captured["MessageBody"])
    assert parsed["type"] == "login_code"
    assert parsed["code"] == "123456"
