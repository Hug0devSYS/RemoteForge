from __future__ import annotations

import asyncio
import json
import queue
import secrets
import socket
import threading
from dataclasses import dataclass
from typing import Any

import mss
import mss.tools
from websockets.asyncio.client import ClientConnection, connect

from host.windows_input import apply_event
from relay.server import run_server


def generate_session_code() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def local_ipv4() -> str:
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("8.8.8.8", 80))
        return str(sock.getsockname()[0])
    except OSError:
        return "127.0.0.1"
    finally:
        sock.close()


@dataclass(slots=True)
class AppEvent:
    source: str
    kind: str
    data: Any = None


class EmbeddedRelay:
    """Runs the consent-based relay in a daemon thread for LAN demonstrations."""

    def __init__(self, events: queue.Queue[AppEvent]) -> None:
        self.events = events
        self.thread: threading.Thread | None = None
        self.host = "0.0.0.0"
        self.port = 8765

    def start(self, host: str = "0.0.0.0", port: int = 8765) -> None:
        if self.thread and self.thread.is_alive():
            return
        self.host = host
        self.port = port
        self.thread = threading.Thread(target=self._entrypoint, daemon=True, name="RemoteForgeRelay")
        self.thread.start()

    def _entrypoint(self) -> None:
        try:
            self.events.put(AppEvent("relay", "starting", {"host": self.host, "port": self.port}))
            asyncio.run(run_server(self.host, self.port))
        except OSError as exc:
            if getattr(exc, "errno", None) in {48, 98, 10048} or "address already in use" in str(exc).lower():
                self.events.put(AppEvent("relay", "already_running"))
            else:
                self.events.put(AppEvent("relay", "error", str(exc)))
        except Exception as exc:  # noqa: BLE001 - forwarded to the visible UI
            self.events.put(AppEvent("relay", "error", str(exc)))


class HostController:
    def __init__(self, events: queue.Queue[AppEvent]) -> None:
        self.events = events
        self.relay_url = "ws://127.0.0.1:8765"
        self.code = generate_session_code()
        self.thread: threading.Thread | None = None
        self.loop: asyncio.AbstractEventLoop | None = None
        self.websocket: ClientConnection | None = None
        self.stop_flag = threading.Event()
        self.authorized = threading.Event()
        self.viewer_waiting = False

    @property
    def running(self) -> bool:
        return bool(self.thread and self.thread.is_alive())

    def start(self, relay_url: str, code: str | None = None) -> None:
        if self.running:
            return
        self.relay_url = relay_url.strip().rstrip("/")
        self.code = code or generate_session_code()
        self.stop_flag.clear()
        self.authorized.clear()
        self.viewer_waiting = False
        self.thread = threading.Thread(target=self._entrypoint, daemon=True, name="RemoteForgeHost")
        self.thread.start()

    def restart_with_new_code(self, relay_url: str) -> str:
        self.stop()
        self.code = generate_session_code()

        def restart_when_ready() -> None:
            for _ in range(30):
                if not self.running:
                    self.start(relay_url, self.code)
                    return
                threading.Event().wait(0.1)
            self.events.put(AppEvent("host", "error", "Impossible de redémarrer la session."))

        threading.Thread(target=restart_when_ready, daemon=True).start()
        return self.code

    def _entrypoint(self) -> None:
        last_error: Exception | None = None
        try:
            for attempt in range(1, 9):
                if self.stop_flag.is_set():
                    return
                try:
                    asyncio.run(self._network_main())
                    return
                except OSError as exc:
                    last_error = exc
                    if attempt < 8:
                        threading.Event().wait(0.45)
                        continue
                    raise
        except Exception as exc:  # noqa: BLE001
            self.events.put(AppEvent("host", "error", str(exc or last_error)))
        finally:
            self.events.put(AppEvent("host", "stopped"))

    async def _network_main(self) -> None:
        self.loop = asyncio.get_running_loop()
        uri = f"{self.relay_url}/ws/host/{self.code}"
        async with connect(uri, max_size=8 * 1024 * 1024, ping_interval=20, ping_timeout=20) as websocket:
            self.websocket = websocket
            self.events.put(AppEvent("host", "connected", uri))
            capture_task = asyncio.create_task(self._capture_loop(websocket))
            try:
                async for message in websocket:
                    if not isinstance(message, str):
                        continue
                    try:
                        payload = json.loads(message)
                    except json.JSONDecodeError:
                        continue
                    self._handle_message(payload)
            finally:
                capture_task.cancel()
                await asyncio.gather(capture_task, return_exceptions=True)
                self.websocket = None
                self.loop = None

    def _handle_message(self, payload: dict[str, Any]) -> None:
        message_type = payload.get("type")
        if message_type == "viewer_request":
            self.viewer_waiting = True
            self.events.put(AppEvent("host", "viewer_request"))
        elif message_type == "authorization_confirmed":
            self.authorized.set()
            self.events.put(AppEvent("host", "authorized"))
        elif message_type == "viewer_disconnected":
            self.authorized.clear()
            self.viewer_waiting = False
            self.events.put(AppEvent("host", "viewer_disconnected"))
        elif message_type in {"mouse_move", "mouse_button", "wheel", "key_down", "key_up"}:
            if self.authorized.is_set():
                apply_event(payload)
        elif message_type == "error":
            self.events.put(AppEvent("host", "error", payload.get("message", "Erreur du relais")))

    async def _capture_loop(self, websocket: ClientConnection) -> None:
        with mss.mss() as capturer:
            monitor = capturer.monitors[1]
            while not self.stop_flag.is_set():
                if self.authorized.is_set():
                    frame = await asyncio.to_thread(self._capture_png, capturer, monitor)
                    await websocket.send(frame)
                await asyncio.sleep(0.18)

    @staticmethod
    def _capture_png(capturer: mss.mss, monitor: dict[str, int]) -> bytes:
        screenshot = capturer.grab(monitor)
        return mss.tools.to_png(screenshot.rgb, screenshot.size)

    def _send(self, payload: dict[str, Any]) -> None:
        if self.loop is None or self.websocket is None:
            return
        asyncio.run_coroutine_threadsafe(
            self.websocket.send(json.dumps(payload, ensure_ascii=False)),
            self.loop,
        )

    def authorize(self) -> None:
        if self.viewer_waiting:
            self._send({"type": "authorize"})

    def reject(self) -> None:
        if self.viewer_waiting:
            self._send({"type": "reject"})
            self.viewer_waiting = False

    def stop(self) -> None:
        self.stop_flag.set()
        self.authorized.clear()
        self._send({"type": "stop"})
        if self.loop is not None and self.websocket is not None:
            asyncio.run_coroutine_threadsafe(self.websocket.close(), self.loop)


class ViewerController:
    def __init__(self, events: queue.Queue[AppEvent]) -> None:
        self.events = events
        self.thread: threading.Thread | None = None
        self.loop: asyncio.AbstractEventLoop | None = None
        self.websocket: ClientConnection | None = None
        self.outgoing: asyncio.Queue[dict[str, Any]] | None = None
        self.authorized = False

    @property
    def running(self) -> bool:
        return bool(self.thread and self.thread.is_alive())

    def connect(self, relay_url: str, code: str) -> None:
        if self.running:
            return
        self.authorized = False
        self.thread = threading.Thread(
            target=self._entrypoint,
            args=(relay_url.strip().rstrip("/"), code.strip()),
            daemon=True,
            name="RemoteForgeViewer",
        )
        self.thread.start()

    def _entrypoint(self, relay_url: str, code: str) -> None:
        try:
            asyncio.run(self._network_main(relay_url, code))
        except Exception as exc:  # noqa: BLE001
            self.events.put(AppEvent("viewer", "error", str(exc)))
        finally:
            self.events.put(AppEvent("viewer", "disconnected"))

    async def _network_main(self, relay_url: str, code: str) -> None:
        self.loop = asyncio.get_running_loop()
        self.outgoing = asyncio.Queue()
        uri = f"{relay_url}/ws/viewer/{code}"
        async with connect(uri, max_size=8 * 1024 * 1024, ping_interval=20, ping_timeout=20) as websocket:
            self.websocket = websocket
            self.events.put(AppEvent("viewer", "connected", uri))
            sender = asyncio.create_task(self._sender_loop(websocket))
            try:
                async for message in websocket:
                    if isinstance(message, bytes):
                        self.events.put(AppEvent("viewer", "frame", message))
                        continue
                    try:
                        payload = json.loads(message)
                    except json.JSONDecodeError:
                        continue
                    self._handle_message(payload)
            finally:
                sender.cancel()
                await asyncio.gather(sender, return_exceptions=True)
                self.websocket = None
                self.outgoing = None
                self.loop = None

    async def _sender_loop(self, websocket: ClientConnection) -> None:
        assert self.outgoing is not None
        while True:
            payload = await self.outgoing.get()
            await websocket.send(json.dumps(payload, ensure_ascii=False))

    def _handle_message(self, payload: dict[str, Any]) -> None:
        message_type = payload.get("type")
        if message_type == "waiting_for_consent":
            self.events.put(AppEvent("viewer", "waiting"))
        elif message_type == "authorized":
            self.authorized = True
            self.events.put(AppEvent("viewer", "authorized"))
        elif message_type in {"rejected", "stopped", "error", "host_disconnected"}:
            self.events.put(AppEvent("viewer", "server_message", payload.get("message") or message_type))

    def send_control(self, payload: dict[str, Any]) -> None:
        if not self.authorized or self.loop is None or self.outgoing is None:
            return
        asyncio.run_coroutine_threadsafe(self.outgoing.put(payload), self.loop)

    def disconnect(self) -> None:
        self.authorized = False
        if self.loop is not None and self.websocket is not None:
            asyncio.run_coroutine_threadsafe(self.websocket.close(), self.loop)
