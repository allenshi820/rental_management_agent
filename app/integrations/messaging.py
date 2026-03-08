from __future__ import annotations

import base64
import json
import os
import urllib.parse
import urllib.request
from dataclasses import dataclass

from app.models.schemas import OutboundMessage


@dataclass
class DeliveryResult:
    recipient_contact: str
    provider: str
    delivered: bool
    detail: str


class MessagingClient:
    def send(self, message: OutboundMessage) -> DeliveryResult:
        raise NotImplementedError


class ConsoleMessagingClient(MessagingClient):
    def send(self, message: OutboundMessage) -> DeliveryResult:
        print(
            f"[messaging:console] to={message.recipient_contact} "
            f"recipient_type={message.recipient_type} body={message.body}"
        )
        return DeliveryResult(
            recipient_contact=message.recipient_contact,
            provider="console",
            delivered=True,
            detail="printed_to_console",
        )


class TwilioSmsClient(MessagingClient):
    def __init__(self, account_sid: str, auth_token: str, from_number: str):
        self.account_sid = account_sid
        self.auth_token = auth_token
        self.from_number = from_number

    def send(self, message: OutboundMessage) -> DeliveryResult:
        if not _looks_like_phone_number(message.recipient_contact):
            return DeliveryResult(
                recipient_contact=message.recipient_contact,
                provider="twilio",
                delivered=False,
                detail="recipient_not_phone_number",
            )

        url = f"https://api.twilio.com/2010-04-01/Accounts/{self.account_sid}/Messages.json"
        payload = urllib.parse.urlencode(
            {
                "To": message.recipient_contact,
                "From": self.from_number,
                "Body": message.body,
            }
        ).encode("utf-8")

        auth = base64.b64encode(f"{self.account_sid}:{self.auth_token}".encode("utf-8")).decode("utf-8")
        request = urllib.request.Request(url, data=payload, method="POST")
        request.add_header("Authorization", f"Basic {auth}")
        request.add_header("Content-Type", "application/x-www-form-urlencoded")

        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                body = response.read().decode("utf-8")
                parsed = json.loads(body)
        except Exception as exc:  # pragma: no cover - network failures are env-dependent
            return DeliveryResult(
                recipient_contact=message.recipient_contact,
                provider="twilio",
                delivered=False,
                detail=f"send_failed:{exc}",
            )

        return DeliveryResult(
            recipient_contact=message.recipient_contact,
            provider="twilio",
            delivered=True,
            detail=f"message_sid:{parsed.get('sid', '')}",
        )


class MessagingService:
    def __init__(self, client: MessagingClient):
        self.client = client

    @classmethod
    def from_env(cls) -> "MessagingService":
        provider = os.getenv("MESSAGING_PROVIDER", "console").lower()
        if provider == "twilio":
            account_sid = os.getenv("TWILIO_ACCOUNT_SID", "")
            auth_token = os.getenv("TWILIO_AUTH_TOKEN", "")
            from_number = os.getenv("TWILIO_FROM_NUMBER", "")
            if not account_sid or not auth_token or not from_number:
                raise ValueError("Twilio provider selected but TWILIO_* environment variables are missing")
            return cls(TwilioSmsClient(account_sid=account_sid, auth_token=auth_token, from_number=from_number))
        return cls(ConsoleMessagingClient())

    def deliver(self, messages: list[OutboundMessage]) -> list[DeliveryResult]:
        return [self.client.send(message) for message in messages]


def _looks_like_phone_number(value: str) -> bool:
    if not value:
        return False
    if value.startswith("+") and value[1:].isdigit():
        return True
    return value.isdigit()
