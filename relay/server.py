#!/usr/bin/env python3
"""RemoteForge relay server.

The relay pairs one host and one viewer through a temporary six-digit code.
It never grants control until the host explicitly authorizes the viewer.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import mimetypes
import re
import time
from dataclasses import dataclass
from http import HTTPStatus
from pathlib import Path
from typing import Any

from websockets.asyncio.server import ServerConnection, serve
from websockets.datastructures import Headers
from websockets.exceptions import ConnectionClosed
from websockets.http11 import Request, Response

LOGGER = logging.getLogger("remoteforge.relay")
STATIC_DIR = Path(__file__).resolve().parent / "static"
SESSION_CODE_RE = re.compile(r"^[0-9]{6}$")
WS_PATH_RE = re.compile(r"^/ws/(host|viewer)/([0-9]{6})$")


@dataclass
class Session:
    code: str
    host: ServerConnection | None = None
    viewer: ServerConnection | None = None
    authorized: bool = False
    created_at: float = 0.0


SESSIONS: dict[str, Session] = {}
SESSIONS_LOCK = asyncio.Lock()


def valid_session_code(value: str) -> bool:
    return bool(SESSION_CODE_RE.fullmatch(value))


def parse_json(message: str) -> dict[str, Any] | None:
    try:
        payload = json.loads(message)
    except (json.JSONDecodeError, TypeError):
        return None
    return payload if isinstance(payload, dict) else None


def validate_control_message(payload: dict[str, Any]) -> dict[str, Any] | None:
    """Return a sanitized control event or None.

    Only a small, documented set of input events is forwarded. This prevents
    arbitrary messages or commands from reaching the host agent.
    """
    event_type = payload.get("type")

    if event_type == "mouse_move":
        try:
            x = float(payload["x"])
            y = float(payload["y"])
        except (KeyError, TypeError, ValueError):
            return None
        if not (0.0 <= x <= 1.0 and 0.0 <= y <= 1.0):
            return None
        return {"type": event_type, "x": round(x, 6), "y": round(y, 6)}

    if event_type == "mouse_button":
        button = payload.get("button")
        action = payload.get("action")
        if button not in {"left", "right", "middle"}:
            return None
        if action not in {"down", "up"}:
            return None
        return {"type": event_type, "button": button, "action": action}

    if event_type == "wheel":
        try:
            delta = int(payload["delta"])
        except (KeyError, TypeError, ValueError):
            return None
        delta = max(-10, min(10, delta))
        return {"type": event_type, "delta": delta}

    if event_type in {"key_down", "key_up"}:
        code = payload.get("code")
        if not isinstance(code, str) or not (1 <= len(code) <= 24):
            return None
        if not re.fullmatch(r"[A-Za-z0-9]+", code):
            return None
        return {"type": event_type, "code": code}

    return None


async def send_json(connection: ServerConnection | None, payload: dict[str, Any]) -> None:
    if connection is None:
        return
    try:
        await connection.send(json.dumps(payload, ensure_ascii=False))
    except ConnectionClosed:
        return


async def process_request(connection: ServerConnection, request: Request) -> Response | None:
    path = request.path.split("?", 1)[0]
    if path.startswith("/ws/"):
        return None

    if path == "/health":
        body = json.dumps({"status": "ok", "service": "RemoteForge Relay"}).encode("utf-8")
        return Response(
            HTTPStatus.OK,
            "OK",
            Headers({"Content-Type": "application/json; charset=utf-8", "Content-Length": str(len(body))}),
            body,
        )

    static_map = {
        "/": STATIC_DIR / "index.html",
        "/index.html": STATIC_DIR / "index.html",
        "/style.css": STATIC_DIR / "style.css",
        "/app.js": STATIC_DIR / "app.js",
    }
    file_path = static_map.get(path)
    if file_path is None or not file_path.is_file():
        body = b"Not found"
        return Response(
            HTTPStatus.NOT_FOUND,
            "Not Found",
            Headers({"Content-Type": "text/plain; charset=utf-8", "Content-Length": str(len(body))}),
            body,
        )

    body = file_path.read_bytes()
    content_type = mimetypes.guess_type(file_path.name)[0] or "application/octet-stream"
    return Response(
        HTTPStatus.OK,
        "OK",
        Headers({"Content-Type": f"{content_type}; charset=utf-8", "Content-Length": str(len(body)), "Cache-Control": "no-store"}),
        body,
    )


async def host_handler(connection: ServerConnection, code: str) -> None:
    async with SESSIONS_LOCK:
        session = SESSIONS.get(code)
        if session and session.host is not None:
            await send_json(connection, {"type": "error", "message": "Ce code est déjà utilisé."})
            await connection.close(code=4001, reason="Code already used")
            return
        if session is None:
            session = Session(code=code, created_at=time.time())
            SESSIONS[code] = session
        session.host = connection
        session.authorized = False

    LOGGER.info("Host connected for session %s", code)
    await send_json(connection, {"type": "host_ready", "code": code})

    try:
        async for message in connection:
            async with SESSIONS_LOCK:
                current = SESSIONS.get(code)
            if current is None:
                break

            if isinstance(message, bytes):
                if current.authorized and current.viewer is not None:
                    try:
                        await current.viewer.send(message)
                    except ConnectionClosed:
                        pass
                continue

            payload = parse_json(message)
            if not payload:
                continue

            message_type = payload.get("type")
            if message_type == "authorize" and current.viewer is not None:
                current.authorized = True
                await send_json(current.viewer, {"type": "authorized"})
                await send_json(connection, {"type": "authorization_confirmed"})
            elif message_type == "reject" and current.viewer is not None:
                current.authorized = False
                await send_json(current.viewer, {"type": "rejected", "message": "La personne distante a refusé la connexion."})
                await current.viewer.close(code=4003, reason="Rejected by host")
            elif message_type == "stop":
                current.authorized = False
                await send_json(current.viewer, {"type": "stopped", "message": "La session a été arrêtée par l'hôte."})
                if current.viewer is not None:
                    await current.viewer.close(code=4004, reason="Stopped by host")
    finally:
        async with SESSIONS_LOCK:
            current = SESSIONS.get(code)
            if current and current.host is connection:
                if current.viewer is not None:
                    await send_json(current.viewer, {"type": "host_disconnected"})
                    await current.viewer.close(code=4005, reason="Host disconnected")
                SESSIONS.pop(code, None)
        LOGGER.info("Host disconnected for session %s", code)


async def viewer_handler(connection: ServerConnection, code: str) -> None:
    async with SESSIONS_LOCK:
        session = SESSIONS.get(code)
        if session is None or session.host is None:
            await send_json(connection, {"type": "error", "message": "Aucun hôte n'attend avec ce code."})
            await connection.close(code=4002, reason="Host not found")
            return
        if session.viewer is not None:
            await send_json(connection, {"type": "error", "message": "Une console est déjà connectée à cette session."})
            await connection.close(code=4006, reason="Viewer already connected")
            return
        session.viewer = connection
        session.authorized = False
        host = session.host

    LOGGER.info("Viewer requested session %s", code)
    await send_json(connection, {"type": "waiting_for_consent"})
    await send_json(host, {"type": "viewer_request"})

    try:
        async for message in connection:
            if not isinstance(message, str):
                continue
            payload = parse_json(message)
            if not payload:
                continue

            async with SESSIONS_LOCK:
                current = SESSIONS.get(code)
            if current is None or not current.authorized or current.host is None:
                continue

            sanitized = validate_control_message(payload)
            if sanitized is not None:
                await send_json(current.host, sanitized)
    finally:
        async with SESSIONS_LOCK:
            current = SESSIONS.get(code)
            if current and current.viewer is connection:
                current.viewer = None
                current.authorized = False
                await send_json(current.host, {"type": "viewer_disconnected"})
        LOGGER.info("Viewer disconnected from session %s", code)


async def websocket_handler(connection: ServerConnection) -> None:
    path = connection.request.path.split("?", 1)[0]
    match = WS_PATH_RE.fullmatch(path)
    if not match:
        await connection.close(code=4000, reason="Invalid endpoint")
        return

    role, code = match.groups()
    if role == "host":
        await host_handler(connection, code)
    else:
        await viewer_handler(connection, code)


async def run_server(host: str, port: int) -> None:
    LOGGER.info("RemoteForge Relay available at http://%s:%s", host, port)
    async with serve(
        websocket_handler,
        host,
        port,
        process_request=process_request,
        max_size=8 * 1024 * 1024,
        ping_interval=20,
        ping_timeout=20,
    ):
        await asyncio.Future()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="RemoteForge LAN relay and viewer console")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8765)
    return parser


def main() -> int:
    args = build_parser().parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
    try:
        asyncio.run(run_server(args.host, args.port))
    except KeyboardInterrupt:
        LOGGER.info("Server stopped")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
