"""The calls to barista_app. The contract is in docs/api.md."""

from datetime import datetime

from .client import ERPNextClient, ERPNextError

API_VERSION = 1
METHODS = "barista_app.api.osd."


def _check_version(answer) -> dict:
    if not isinstance(answer, dict) or "api_version" not in answer:
        raise ERPNextError("barista_app gave an answer this display doesn't understand.")
    if answer["api_version"] != API_VERSION:
        raise ERPNextError("This display and barista_app don't match. Update both.")
    return answer


def list_profiles(client: ERPNextClient) -> list[str]:
    installed = client.call("frappe.utils.change_log.get_versions") or {}
    if "barista_app" not in installed:
        raise ERPNextError("Connected, but barista_app isn't installed on that site.")
    return [str(p) for p in _check_version(client.call(METHODS + "info")).get("pos_profiles") or []]


def get_orders(client: ERPNextClient, pos_profiles: list[str]) -> dict:
    """Preparing oldest first, serving latest first. `age` is in seconds, by the site's clock."""
    answer = _check_version(client.call(METHODS + "get_orders", pos_profiles=pos_profiles))
    try:
        now = datetime.fromisoformat(answer["now"])

        def read(rows):
            found = [
                {
                    "id": str(r["id"]), "number": str(r["number"]), "since": r["since"],
                    "age": (now - datetime.fromisoformat(r["since"])).total_seconds(),
                }
                for r in rows
            ]
            if any(not r["number"] for r in found):
                raise ValueError("an order has no number")
            return sorted(found, key=lambda r: (r["age"], r["number"]))

        return {"preparing": read(answer["preparing"])[::-1], "serving": read(answer["serving"])}
    except (KeyError, TypeError, ValueError, AttributeError) as e:
        raise ERPNextError(f"barista_app sent an order this display can't read ({type(e).__name__}: {e}).") from None
