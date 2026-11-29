import asyncio
import json
import logging

import boto3

from app.config import settings
from app.observability import sqs_trace_attributes

logger = logging.getLogger("app.notification")

_sqs_client = None


def _client():
    global _sqs_client
    if _sqs_client is None:
        _sqs_client = boto3.client(
            "sqs",
            region_name=settings.AWS_REGION,
            endpoint_url=settings.SQS_ENDPOINT_URL or None,
        )
    return _sqs_client


async def _publish(message: dict) -> None:
    body = json.dumps(message)
    # Carry the current trace into SQS so boots' consumer span joins it.
    # Recipient/code are PII: only the type is logged.
    kwargs = {"QueueUrl": settings.SQS_QUEUE_URL, "MessageBody": body}
    if attrs := sqs_trace_attributes():
        kwargs["MessageAttributes"] = attrs
    await asyncio.to_thread(_client().send_message, **kwargs)
    logger.info("notification published", extra={"notification_type": message.get("type")})


async def send_login_code(to_email: str, name: str, code: str) -> None:
    await _publish({
        "type": "login_code",
        "to": to_email,
        "name": name,
        "code": code,
    })


async def send_approval_request(
    approver_email: str,
    pm_name: str,
    project_name: str,
) -> None:
    await _publish({
        "type": "approval_request",
        "to": approver_email,
        "pm_name": pm_name,
        "project_name": project_name,
        "maps_url": settings.MAPS_URL,
    })


async def send_decision_notify(
    pm_email: str,
    project_name: str,
    decision: str,
    comment: str | None,
    estimate_id: int,
) -> None:
    await _publish({
        "type": "approval_decision",
        "to": pm_email,
        "project_name": project_name,
        "decision": decision,
        "comment": comment or "",
        "estimate_id": estimate_id,
        "maps_url": settings.MAPS_URL,
    })
