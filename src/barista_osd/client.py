"""Small client for ERPNext's built-in API."""

import html
import json
import re
from urllib.parse import urlsplit

import httpx


class ERPNextError(Exception):
    """Message is shown to the user."""


class PermissionDenied(ERPNextError):
    pass


class Unanswered(ERPNextError):
    """The request may or may not have been carried out."""


def site_address(text: str) -> str:
    """The address as typed, tidied. This computer's own may leave out http://, as in localhost:8000."""
    text = text.strip().rstrip("/")
    if "://" not in text and re.match(r"(localhost|127(\.\d+){3}|\[::1\])(:\d+)?(/|$)", text, re.IGNORECASE):
        return "http://" + text
    return text


class ERPNextClient:
    def __init__(self, site_url: str, api_key: str, api_secret: str, transport=None):
        site_url = site_address(site_url)
        parts = urlsplit(site_url)
        if parts.scheme not in ("http", "https") or not parts.hostname:
            raise ERPNextError("Enter the full site address, such as https://shop.example.com.")
        if not api_key or not api_secret:
            raise ERPNextError("Enter the API key and secret.")
        self.site_url = site_url
        self._http = httpx.Client(
            timeout=httpx.Timeout(15, connect=5),
            headers={"Authorization": f"token {api_key}:{api_secret}", "Accept": "application/json"},
            transport=transport,
        )

    def close(self):
        self._http.close()

    def call(self, method: str, **params):
        params = {k: v if isinstance(v, str) else json.dumps(v) for k, v in params.items()}
        return self._request("GET", method, params=params).get("message")

    def post(self, method: str, **body):
        """Make a change. Raises Unanswered if ERPNext may have made it without telling us."""
        return self._request("POST", method, json=body).get("message")

    def _request(self, verb: str, method: str, **kwargs) -> dict:
        try:
            response = self._http.request(verb, f"{self.site_url}/api/method/{method}", **kwargs)
        except (httpx.ConnectError, httpx.ConnectTimeout) as e:
            raise ERPNextError(f"Can't reach {self.site_url}: {e}") from None
        except httpx.TimeoutException:
            raise Unanswered("ERPNext took too long to answer.") from None
        except httpx.HTTPError as e:
            raise Unanswered(f"The connection to {self.site_url} broke off: {e}") from None
        if response.status_code in (502, 503, 504):
            raise Unanswered(f"ERPNext didn't answer (error {response.status_code}).")
        if response.is_success:
            try:
                return response.json()
            except ValueError:
                raise Unanswered("That address answered, but not as an ERPNext site.") from None
        if response.is_redirect:
            raise ERPNextError(f"The site redirects to {response.headers.get('location')}. Use that address.")
        detail = _server_message(response)
        if response.status_code == 401:
            raise ERPNextError("ERPNext rejected the API key or secret.")
        if response.status_code == 403:
            raise PermissionDenied(detail or "This user doesn't have permission.")
        if response.status_code == 404:
            raise ERPNextError(detail or "Not found in ERPNext.")
        raise ERPNextError(detail or f"ERPNext returned error {response.status_code}.")


def _server_message(response: httpx.Response) -> str:
    try:
        body = response.json()
        messages = []
        for raw in json.loads(body.get("_server_messages") or "[]"):
            entry = json.loads(raw) if isinstance(raw, str) else raw
            messages.append(entry.get("message", "") if isinstance(entry, dict) else str(entry))
        text = " ".join(m for m in messages if m) or body.get("exception") or ""
    except (ValueError, AttributeError, TypeError):
        return ""
    return html.unescape(re.sub(r"<[^>]+>", " ", text)).strip()
