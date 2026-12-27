"""Send one chat request to an OpenAI-compatible server, using only the standard library."""

import http.client
import json
import urllib.error
import urllib.request
from dataclasses import dataclass, field


class RequestFailed(Exception):
    """The server gave no usable reply. This is not a wrong answer, so it is counted apart."""


@dataclass
class Reply:
    text: str = ""
    tool_calls: list[dict] = field(default_factory=list)
    finish_reason: str | None = None

    @property
    def calls(self) -> list[tuple[str, str]]:
        """(tool name, arguments as JSON text) for every tool the model asked for."""
        return [
            (call["function"]["name"], call["function"].get("arguments") or "{}")
            for call in self.tool_calls
        ]


def without_thinking(text: str) -> str:
    """Some servers leave the model's thinking inside the answer.

    The opening tag can be missing, because some chat templates put it in the prompt. A
    <think> that never closes means that the model was cut off before it answered.
    """
    return text.rpartition("</think>")[2].partition("<think>")[0].strip()


def read_reply(choice: dict) -> Reply:
    message = choice["message"]
    tool_calls = message.get("tool_calls") or []
    for call in tool_calls:
        function = call["function"]
        if not function["name"]:
            raise ValueError("tool call without a function name")
        if not isinstance(function.get("arguments"), str):
            # The API sends the arguments as JSON text, but some servers send an object.
            function["arguments"] = json.dumps(function.get("arguments") or {}, ensure_ascii=False)
    text = without_thinking(message.get("content") or "")
    return Reply(text, tool_calls, choice.get("finish_reason"))


@dataclass
class Client:
    base_url: str
    model: str
    settings: dict  # request fields such as temperature, seed and max_tokens
    timeout: float = 300
    api_key: str | None = None

    def chat(self, messages: list[dict], tools: list[dict] | None = None) -> Reply:
        body = {"model": self.model, "messages": messages, **self.settings}
        if tools:
            body["tools"] = tools
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        url = self.base_url.rstrip("/") + "/chat/completions"
        request = urllib.request.Request(url, json.dumps(body).encode(), headers)
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                reply = read_reply(json.load(response)["choices"][0])
        except urllib.error.HTTPError as error:
            detail = error.read(200).decode(errors="replace")
            raise RequestFailed(f"HTTP {error.code}: {detail}") from error
        except (OSError, http.client.HTTPException) as error:
            raise RequestFailed(f"{type(error).__name__}: {error}") from error
        except (ValueError, LookupError, TypeError, AttributeError) as error:
            raise RequestFailed(f"unexpected reply, {type(error).__name__}: {error}") from error
        if tools and "<tool_call>" in reply.text:
            # Graded as text, this would look like a model that did not use the tool.
            raise RequestFailed("tool call left as text: the server does not parse tool calls")
        return reply
