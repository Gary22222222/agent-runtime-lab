"""Bounded OpenAI-compatible chat adapter for synthetic evaluations."""

from __future__ import annotations

from dataclasses import dataclass
import json
from typing import Any
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


class OutputTruncated(RuntimeError):
    def __init__(self, text: str) -> None:
        self.text = text
        super().__init__("The provider reached its output limit.")


class BudgetExceeded(RuntimeError):
    pass


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


@dataclass
class CallBudget:
    limit: int
    calls: int = 0

    def take(self) -> None:
        if self.calls >= self.limit:
            raise BudgetExceeded("The evaluation request cap was reached.")
        self.calls += 1


class ChatModel:
    def __init__(self, endpoint: str, key: str, model: str, budget: CallBudget) -> None:
        parsed = urlsplit(endpoint)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise ValueError("The live endpoint must use HTTPS.")
        self.endpoint = endpoint.rstrip("/")
        self.key = key
        self.model = model
        self.budget = budget
        self.provider_tokens: dict[str, int] = {}
        self._opener = build_opener(_NoRedirect())

    def __call__(self, messages: list[dict]) -> str:
        self.budget.take()
        self.provider_tokens = {}
        payload = {"model": self.model, "messages": messages, "max_tokens": 1500}
        request = Request(
            self.endpoint + "/chat/completions",
            data=json.dumps(payload).encode(),
            headers={"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"},
        )
        with self._opener.open(request, timeout=45) as response:
            data: dict[str, Any] = json.load(response)
        usage = data.get("usage") or {}
        self.provider_tokens = {
            field: usage[field] for field in ("prompt_tokens", "completion_tokens")
            if isinstance(usage.get(field), int)
        }
        choice = data["choices"][0]
        reply = choice["message"].get("content") or ""
        if choice.get("finish_reason") == "length":
            raise OutputTruncated(reply)
        return str(reply)
