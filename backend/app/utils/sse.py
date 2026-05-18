"""
Simple in-process SSE broadcaster.

Works with gunicorn's threaded mode (--workers 1 --threads N).
Each authenticated client holds an open /api/wallet/events connection backed
by a Queue.  When the webhook commits a status change it calls publish() and
every connected tab for that user receives the event instantly.
"""

import queue
import threading

# user_id (str) → list of Queue objects (one per open SSE connection)
_subscriptions: dict[str, list[queue.Queue]] = {}
_lock = threading.Lock()


def subscribe(user_id: str) -> queue.Queue:
    q: queue.Queue = queue.Queue(maxsize=20)
    with _lock:
        _subscriptions.setdefault(user_id, []).append(q)
    return q


def unsubscribe(user_id: str, q: queue.Queue) -> None:
    with _lock:
        subs = _subscriptions.get(user_id, [])
        try:
            subs.remove(q)
        except ValueError:
            pass


def publish(user_id: str, payload: str) -> None:
    """Push *payload* to every open SSE connection for user_id."""
    with _lock:
        queues = list(_subscriptions.get(user_id, []))
    for q in queues:
        try:
            q.put_nowait(payload)
        except queue.Full:
            pass  # slow / stale client — skip
