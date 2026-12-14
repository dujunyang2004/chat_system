"""Thread-safe, in-process event broker for Server-Sent Events (SSE).

One process is enough for a course project.  Every browser tab keeps one SSE
request open; the request thread waits on a queue belonging to that tab.  HTTP
views push events into the queues, so the browser gets new messages, typing
indicators, room announcements and presence updates without polling.

For several worker processes, replace this module with Redis pub/sub (or
Django Channels).  The rest of the application only calls the functions below.
"""

from __future__ import annotations

import queue
import threading
import uuid
from dataclasses import dataclass
from typing import Any


@dataclass
class Subscriber:
    id: str
    user_id: int
    tab_id: str
    queue: "queue.Queue[dict[str, Any] | None]"


_lock = threading.RLock()
_subscribers: dict[int, dict[str, Subscriber]] = {}


def _online_ids_locked() -> list[int]:
    return sorted(user_id for user_id, subs in _subscribers.items() if subs)


def _put(subscriber: Subscriber, payload: dict[str, Any] | None) -> None:
    try:
        subscriber.queue.put_nowait(payload)
    except queue.Full:
        # The queue is intentionally unbounded. This is only a safety net.
        pass


def _broadcast_locked(
    payload: dict[str, Any],
    recipient_ids: list[int] | None = None,
    exclude_user_id: int | None = None,
) -> None:
    targets = (
        list(_subscribers.keys()) if recipient_ids is None else recipient_ids
    )
    for user_id in set(int(value) for value in targets):
        if exclude_user_id is not None and user_id == exclude_user_id:
            continue
        for subscriber in _subscribers.get(user_id, {}).values():
            _put(subscriber, payload)


def subscribe(user_id: int, tab_id: str = "") -> Subscriber:
    """Register one SSE connection and notify others if this user came online."""
    with _lock:
        was_online = bool(_subscribers.get(user_id))
        subscriber = Subscriber(
            id=uuid.uuid4().hex,
            user_id=user_id,
            tab_id=(tab_id or "")[:64],
            queue=queue.Queue(),
        )
        _subscribers.setdefault(user_id, {})[subscriber.id] = subscriber
        # A fresh tab may have missed earlier updates; send the full snapshot.
        _put(
            subscriber,
            {"type": "presence.snapshot", "online_ids": _online_ids_locked()},
        )
        if not was_online:
            _broadcast_locked(
                {
                    "type": "presence.update",
                    "user_id": user_id,
                    "online": True,
                }
            )
        return subscriber


def unsubscribe(user_id: int, subscriber_id: str) -> None:
    """Remove one SSE connection. Broadcast offline if it was the last one."""
    with _lock:
        user_subscribers = _subscribers.get(user_id)
        if not user_subscribers:
            return
        removed = user_subscribers.pop(subscriber_id, None)
        if removed is None:
            return
        if not user_subscribers:
            _subscribers.pop(user_id, None)
            _broadcast_locked(
                {
                    "type": "presence.update",
                    "user_id": user_id,
                    "online": False,
                }
            )


def leave_tab(user_id: int, tab_id: str) -> None:
    """Close all streams of a tab (used by the pagehide beacon)."""
    if not tab_id:
        return
    with _lock:
        user_subscribers = _subscribers.get(user_id)
        if not user_subscribers:
            return
        removed = [
            subscriber
            for subscriber in user_subscribers.values()
            if subscriber.tab_id == tab_id
        ]
        for subscriber in removed:
            user_subscribers.pop(subscriber.id, None)
            # Wake the streaming response so it can finish cleanly.
            _put(subscriber, None)
        if removed and not user_subscribers:
            _subscribers.pop(user_id, None)
            _broadcast_locked(
                {
                    "type": "presence.update",
                    "user_id": user_id,
                    "online": False,
                }
            )


def leave_user(user_id: int) -> None:
    """Mark all streams of a user as closed (used by logout)."""
    with _lock:
        user_subscribers = _subscribers.pop(user_id, {})
        if not user_subscribers:
            return
        for subscriber in user_subscribers.values():
            _put(subscriber, None)
        _broadcast_locked(
            {"type": "presence.update", "user_id": user_id, "online": False}
        )


def broadcast(
    recipient_ids: list[int] | tuple[int, ...] | set[int],
    payload: dict[str, Any],
) -> None:
    with _lock:
        _broadcast_locked(payload, recipient_ids=list(recipient_ids))


def broadcast_all(payload: dict[str, Any], exclude_user_id: int | None = None) -> None:
    with _lock:
        _broadcast_locked(payload, exclude_user_id=exclude_user_id)


def online_ids() -> list[int]:
    with _lock:
        return _online_ids_locked()


def is_online(user_id: int) -> bool:
    with _lock:
        return bool(_subscribers.get(user_id))


def subscriber_count(user_id: int | None = None) -> int:
    with _lock:
        if user_id is None:
            return sum(len(subs) for subs in _subscribers.values())
        return len(_subscribers.get(user_id, {}))


def reset() -> None:
    """Used by tests."""
    with _lock:
        for user_subscribers in _subscribers.values():
            for subscriber in user_subscribers.values():
                _put(subscriber, None)
        _subscribers.clear()
