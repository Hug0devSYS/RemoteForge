from __future__ import annotations

import io
import queue
import time
import tkinter as tk
from tkinter import messagebox
from typing import Any

import customtkinter as ctk
from PIL import Image, ImageTk

from client.controllers import AppEvent, EmbeddedRelay, HostController, ViewerController, local_ipv4
from client.keymap import browser_key_code


ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

BG = "#07111f"
CARD = "#0f2135"
CARD_ALT = "#10283f"
LINE = "#1e3a54"
TEXT = "#f5f9fd"
MUTED = "#8fa7bd"
BLUE = "#21a8f6"
GREEN = "#2dd4a7"
AMBER = "#f8c04d"
RED = "#f05c7a"


class ConsentDialog(ctk.CTkToplevel):
    def __init__(self, master: "RemoteForgeApp") -> None:
        super().__init__(master)
        self.master_app = master
        self.title("Demande de connexion RemoteForge")
        self.geometry("520x330")
        self.resizable(False, False)
        self.configure(fg_color=BG)
        self.transient(master)
        self.grab_set()
        self.attributes("-topmost", True)

        shell = ctk.CTkFrame(self, fg_color=CARD, corner_radius=18)
        shell.pack(fill="both", expand=True, padx=20, pady=20)

        ctk.CTkLabel(shell, text="Demande d’assistance", font=("Segoe UI", 24, "bold"), text_color=TEXT).pack(pady=(25, 8))
        ctk.CTkLabel(
            shell,
            text="Un technicien souhaite voir et contrôler votre ordinateur.\nAucune image ni commande n’est transmise avant votre accord.",
            font=("Segoe UI", 13),
            text_color=MUTED,
            justify="center",
        ).pack(padx=28, pady=(0, 20))

        warning = ctk.CTkLabel(
            shell,
            text="Vous pouvez arrêter la session à tout moment.",
            fg_color="#341824",
            text_color="#ffd2dc",
            corner_radius=10,
            height=42,
            font=("Segoe UI", 12, "bold"),
        )
        warning.pack(fill="x", padx=28, pady=(0, 22))

        buttons = ctk.CTkFrame(shell, fg_color="transparent")
        buttons.pack(fill="x", padx=28)
        ctk.CTkButton(buttons, text="Refuser", fg_color="#4a2330", hover_color="#65293a", command=self._reject).pack(side="left", expand=True, fill="x", padx=(0, 7))
        ctk.CTkButton(buttons, text="Autoriser la session", fg_color="#0f9f76", hover_color="#0c7f60", command=self._accept).pack(side="left", expand=True, fill="x", padx=(7, 0))
        self.protocol("WM_DELETE_WINDOW", self._reject)

    def _accept(self) -> None:
        self.master_app.host.authorize()
        self.master_app._log("Connexion autorisée explicitement par l’utilisateur local.")
        self.destroy()

    def _reject(self) -> None:
        self.master_app.host.reject()
        self.master_app._log("Demande de connexion refusée.")
        self.destroy()


class RemoteForgeApp(ctk.CTk):
    def __init__(self) -> None:
        super().__init__()
        self.title("RemoteForge")
        self.geometry("1220x800")
        self.minsize(980, 680)
        self.configure(fg_color=BG)

        self.events: queue.Queue[AppEvent] = queue.Queue()
        self.relay = EmbeddedRelay(self.events)
        self.host = HostController(self.events)
        self.viewer = ViewerController(self.events)

        self.local_relay_enabled = tk.BooleanVar(value=True)
        self.relay_url = tk.StringVar(value="ws://127.0.0.1:8765")
        self.partner_code = tk.StringVar()
        self.host_status = tk.StringVar(value="Initialisation…")
        self.viewer_status = tk.StringVar(value="Prêt à apporter une assistance")

        self.current_image: Image.Image | None = None
        self.tk_image: ImageTk.PhotoImage | None = None
        self.image_bounds = (0, 0, 1, 1)
        self.last_motion_sent = 0.0
        self.consent_dialog: ConsentDialog | None = None

        self._build_layout()
        self._bind_remote_controls()
        self.after(100, self._process_events)
        self.after(500, self._auto_start)
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _build_layout(self) -> None:
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        sidebar = ctk.CTkFrame(self, width=230, fg_color="#081727", corner_radius=0)
        sidebar.grid(row=0, column=0, sticky="nsew")
        sidebar.grid_propagate(False)

        brand = ctk.CTkFrame(sidebar, fg_color="transparent")
        brand.pack(fill="x", padx=22, pady=(28, 36))
        mark = ctk.CTkLabel(brand, text="RF", width=48, height=48, corner_radius=14, fg_color=BLUE, text_color="#03111d", font=("Segoe UI", 18, "bold"))
        mark.pack(side="left")
        name = ctk.CTkFrame(brand, fg_color="transparent")
        name.pack(side="left", padx=(12, 0))
        ctk.CTkLabel(name, text="RemoteForge", font=("Segoe UI", 17, "bold"), text_color=TEXT).pack(anchor="w")
        ctk.CTkLabel(name, text="Assistance sécurisée", font=("Segoe UI", 10), text_color=MUTED).pack(anchor="w")

        self.home_nav = ctk.CTkButton(sidebar, text="  Accueil", anchor="w", height=42, fg_color="#123653", hover_color="#174663", command=lambda: self._show_page("home"))
        self.home_nav.pack(fill="x", padx=16, pady=4)
        self.remote_nav = ctk.CTkButton(sidebar, text="  Session distante", anchor="w", height=42, fg_color="transparent", hover_color="#10283f", command=lambda: self._show_page("remote"))
        self.remote_nav.pack(fill="x", padx=16, pady=4)
        self.remote_nav.configure(state="disabled")

        network = ctk.CTkFrame(sidebar, fg_color=CARD, corner_radius=14)
        network.pack(side="bottom", fill="x", padx=16, pady=18)
        ctk.CTkLabel(network, text="RÉSEAU LOCAL", font=("Segoe UI", 10, "bold"), text_color=BLUE).pack(anchor="w", padx=14, pady=(13, 4))
        self.network_address = ctk.CTkLabel(network, text=f"ws://{local_ipv4()}:8765", font=("Consolas", 10), text_color=TEXT)
        self.network_address.pack(anchor="w", padx=14, pady=(0, 4))
        ctk.CTkLabel(network, text="À utiliser sur les autres PC du même réseau.", wraplength=175, justify="left", font=("Segoe UI", 9), text_color=MUTED).pack(anchor="w", padx=14, pady=(0, 13))

        self.content = ctk.CTkFrame(self, fg_color=BG, corner_radius=0)
        self.content.grid(row=0, column=1, sticky="nsew")
        self.content.grid_rowconfigure(0, weight=1)
        self.content.grid_columnconfigure(0, weight=1)

        self.home_page = ctk.CTkFrame(self.content, fg_color=BG, corner_radius=0)
        self.remote_page = ctk.CTkFrame(self.content, fg_color=BG, corner_radius=0)
        self.home_page.grid(row=0, column=0, sticky="nsew")
        self.remote_page.grid(row=0, column=0, sticky="nsew")
        self._build_home_page()
        self._build_remote_page()
        self._show_page("home")

    def _build_home_page(self) -> None:
        page = self.home_page
        page.grid_columnconfigure((0, 1), weight=1, uniform="cards")
        page.grid_rowconfigure(2, weight=1)

        header = ctk.CTkFrame(page, fg_color="transparent")
        header.grid(row=0, column=0, columnspan=2, sticky="ew", padx=34, pady=(30, 20))
        ctk.CTkLabel(header, text="Assistance à distance", font=("Segoe UI", 32, "bold"), text_color=TEXT).pack(anchor="w")
        ctk.CTkLabel(header, text="Un seul logiciel pour recevoir ou apporter une assistance, avec consentement obligatoire.", font=("Segoe UI", 12), text_color=MUTED).pack(anchor="w", pady=(5, 0))

        own = ctk.CTkFrame(page, fg_color=CARD, corner_radius=18, border_width=1, border_color=LINE)
        own.grid(row=1, column=0, sticky="nsew", padx=(34, 10), pady=(0, 18))
        ctk.CTkLabel(own, text="VOTRE POSTE", font=("Segoe UI", 11, "bold"), text_color=BLUE).pack(anchor="w", padx=24, pady=(22, 4))
        ctk.CTkLabel(own, text="Autoriser une assistance", font=("Segoe UI", 22, "bold"), text_color=TEXT).pack(anchor="w", padx=24)
        ctk.CTkLabel(own, text="Communiquez ce code uniquement à la personne autorisée.", font=("Segoe UI", 11), text_color=MUTED).pack(anchor="w", padx=24, pady=(5, 18))

        code_box = ctk.CTkFrame(own, fg_color="#071827", corner_radius=14)
        code_box.pack(fill="x", padx=24)
        self.code_label = ctk.CTkLabel(code_box, text="------", font=("Consolas", 43, "bold"), text_color=BLUE)
        self.code_label.pack(pady=(14, 3))
        self.host_status_label = ctk.CTkLabel(code_box, textvariable=self.host_status, font=("Segoe UI", 10, "bold"), text_color=GREEN)
        self.host_status_label.pack(pady=(0, 13))

        own_actions = ctk.CTkFrame(own, fg_color="transparent")
        own_actions.pack(fill="x", padx=24, pady=18)
        self.new_code_button = ctk.CTkButton(own_actions, text="Nouveau code", fg_color="#163a56", hover_color="#1c4b6d", command=self._new_code)
        self.new_code_button.pack(side="left", expand=True, fill="x", padx=(0, 6))
        self.stop_host_button = ctk.CTkButton(own_actions, text="Arrêter le partage", fg_color="#47212d", hover_color="#65293a", command=self._stop_host)
        self.stop_host_button.pack(side="left", expand=True, fill="x", padx=(6, 0))

        assist = ctk.CTkFrame(page, fg_color=CARD, corner_radius=18, border_width=1, border_color=LINE)
        assist.grid(row=1, column=1, sticky="nsew", padx=(10, 34), pady=(0, 18))
        ctk.CTkLabel(assist, text="ASSISTANCE DISTANTE", font=("Segoe UI", 11, "bold"), text_color=GREEN).pack(anchor="w", padx=24, pady=(22, 4))
        ctk.CTkLabel(assist, text="Contrôler un autre poste", font=("Segoe UI", 22, "bold"), text_color=TEXT).pack(anchor="w", padx=24)
        ctk.CTkLabel(assist, text="Entrez le code affiché sur l’ordinateur distant.", font=("Segoe UI", 11), text_color=MUTED).pack(anchor="w", padx=24, pady=(5, 18))

        self.partner_entry = ctk.CTkEntry(assist, textvariable=self.partner_code, height=58, justify="center", font=("Consolas", 25, "bold"), placeholder_text="000000", fg_color="#071827", border_color=LINE)
        self.partner_entry.pack(fill="x", padx=24)
        self.connect_button = ctk.CTkButton(assist, text="Demander la connexion", height=44, fg_color="#118bc5", hover_color="#0e73a3", command=self._connect_partner)
        self.connect_button.pack(fill="x", padx=24, pady=(18, 8))
        ctk.CTkLabel(assist, textvariable=self.viewer_status, font=("Segoe UI", 10, "bold"), text_color=AMBER).pack(pady=(2, 18))

        settings = ctk.CTkFrame(page, fg_color=CARD, corner_radius=18, border_width=1, border_color=LINE)
        settings.grid(row=2, column=0, columnspan=2, sticky="nsew", padx=34, pady=(0, 30))
        settings.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(settings, text="Paramètres de connexion", font=("Segoe UI", 17, "bold"), text_color=TEXT).grid(row=0, column=0, columnspan=3, sticky="w", padx=22, pady=(18, 4))
        ctk.CTkLabel(settings, text="Relais WebSocket", font=("Segoe UI", 11), text_color=MUTED).grid(row=1, column=0, sticky="w", padx=22, pady=(12, 16))
        self.relay_entry = ctk.CTkEntry(settings, textvariable=self.relay_url, height=38, fg_color="#071827", border_color=LINE)
        self.relay_entry.grid(row=1, column=1, sticky="ew", padx=8, pady=(12, 16))
        self.local_relay_switch = ctk.CTkSwitch(settings, text="Héberger le relais local", variable=self.local_relay_enabled, command=self._toggle_local_relay)
        self.local_relay_switch.grid(row=1, column=2, sticky="e", padx=22, pady=(12, 16))

        self.log_box = ctk.CTkTextbox(settings, height=115, fg_color="#071827", border_width=0, text_color="#bfd0df", font=("Consolas", 10))
        self.log_box.grid(row=2, column=0, columnspan=3, sticky="nsew", padx=22, pady=(0, 20))
        self.log_box.configure(state="disabled")
        self._log("RemoteForge démarre. Aucun accès permanent n’est activé.")

    def _build_remote_page(self) -> None:
        page = self.remote_page
        page.grid_rowconfigure(1, weight=1)
        page.grid_columnconfigure(0, weight=1)

        toolbar = ctk.CTkFrame(page, fg_color=CARD, corner_radius=0, height=70)
        toolbar.grid(row=0, column=0, sticky="ew")
        toolbar.grid_columnconfigure(1, weight=1)
        ctk.CTkButton(toolbar, text="← Retour", width=110, fg_color="#163a56", hover_color="#1c4b6d", command=lambda: self._show_page("home")).grid(row=0, column=0, padx=18, pady=14)
        self.remote_status_label = ctk.CTkLabel(toolbar, text="Session distante", font=("Segoe UI", 14, "bold"), text_color=TEXT)
        self.remote_status_label.grid(row=0, column=1, sticky="w")
        ctk.CTkButton(toolbar, text="Déconnecter", width=120, fg_color="#a62949", hover_color="#811f39", command=self._disconnect_viewer).grid(row=0, column=2, padx=18, pady=14)

        canvas_frame = ctk.CTkFrame(page, fg_color="#020817", corner_radius=0)
        canvas_frame.grid(row=1, column=0, sticky="nsew")
        self.canvas = tk.Canvas(canvas_frame, bg="#020817", highlightthickness=0, cursor="arrow", takefocus=True)
        self.canvas.pack(fill="both", expand=True)
        self.placeholder = self.canvas.create_text(28, 28, anchor="nw", text="En attente de l’autorisation de l’utilisateur distant…", fill=MUTED, font=("Segoe UI", 13))

        footer = ctk.CTkFrame(page, fg_color=CARD, corner_radius=0, height=48)
        footer.grid(row=2, column=0, sticky="ew")
        ctk.CTkLabel(footer, text="Cliquez dans l’écran distant pour activer le clavier. Les commandes sont bloquées avant autorisation.", font=("Segoe UI", 10), text_color=MUTED).pack(side="left", padx=18, pady=12)

    def _show_page(self, name: str) -> None:
        if name == "remote":
            self.remote_page.tkraise()
            self.home_nav.configure(fg_color="transparent")
            self.remote_nav.configure(fg_color="#123653")
        else:
            self.home_page.tkraise()
            self.home_nav.configure(fg_color="#123653")
            self.remote_nav.configure(fg_color="transparent")

    def _auto_start(self) -> None:
        if self.local_relay_enabled.get():
            self.relay.start()
        self.after(450, self._start_host)

    def _start_host(self) -> None:
        relay = self.relay_url.get().strip()
        if not relay.startswith(("ws://", "wss://")):
            self.host_status.set("Adresse relais invalide")
            return
        if self.host.running:
            return
        self.host.code = self.host.code or self.host.restart_with_new_code(relay)
        self.code_label.configure(text=self.host.code)
        self.host_status.set("Connexion au relais…")
        self.host.start(relay, self.host.code)

    def _new_code(self) -> None:
        relay = self.relay_url.get().strip()
        code = self.host.restart_with_new_code(relay)
        self.code_label.configure(text=code)
        self.host_status.set("Renouvellement du code…")
        self._log("Nouveau code temporaire généré.")

    def _stop_host(self) -> None:
        self.host.stop()
        self.host_status.set("Partage arrêté")
        self._log("Partage et contrôle arrêtés par l’utilisateur local.")

    def _toggle_local_relay(self) -> None:
        if self.local_relay_enabled.get():
            self.relay.start()
            self.relay_url.set("ws://127.0.0.1:8765")
            self._log("Relais local intégré activé.")
        else:
            self._log("Relais local désactivé pour les prochaines connexions. Utilisez un relais distant ou LAN.")

    def _connect_partner(self) -> None:
        code = self.partner_code.get().strip()
        relay = self.relay_url.get().strip().rstrip("/")
        if not (len(code) == 6 and code.isdigit()):
            messagebox.showerror("Code invalide", "Le code doit contenir exactement six chiffres.")
            return
        if not relay.startswith(("ws://", "wss://")):
            messagebox.showerror("Relais invalide", "L’adresse doit commencer par ws:// ou wss://")
            return
        self.viewer_status.set("Connexion au poste distant…")
        self.connect_button.configure(state="disabled")
        self.viewer.connect(relay, code)

    def _disconnect_viewer(self) -> None:
        self.viewer.disconnect()
        self.viewer_status.set("Déconnexion…")

    def _process_events(self) -> None:
        newest_frame: bytes | None = None
        while True:
            try:
                event = self.events.get_nowait()
            except queue.Empty:
                break

            if event.source == "relay":
                if event.kind == "starting":
                    self._log("Relais local intégré démarré sur le port 8765.")
                elif event.kind == "already_running":
                    self._log("Un relais local fonctionne déjà : cette instance l’utilisera.")
                elif event.kind == "error":
                    self._log(f"Erreur relais : {event.data}")

            elif event.source == "host":
                if event.kind == "connected":
                    self.host_status.set("Disponible — en attente d’une demande")
                    self._log("Votre poste est disponible avec un code temporaire.")
                elif event.kind == "viewer_request":
                    self.host_status.set("AUTORISATION REQUISE")
                    self.bell()
                    if self.consent_dialog is None or not self.consent_dialog.winfo_exists():
                        self.consent_dialog = ConsentDialog(self)
                elif event.kind == "authorized":
                    self.host_status.set("Session active — écran et contrôle autorisés")
                    self.stop_host_button.configure(fg_color="#a62949")
                elif event.kind == "viewer_disconnected":
                    self.host_status.set("Disponible — technicien déconnecté")
                    self._log("Le technicien s’est déconnecté. Le contrôle est bloqué.")
                elif event.kind == "error":
                    self.host_status.set("Erreur de connexion")
                    self._log(f"Erreur côté assistance reçue : {event.data}")
                elif event.kind == "stopped":
                    if not self.host.stop_flag.is_set():
                        self.host_status.set("Session interrompue")

            elif event.source == "viewer":
                if event.kind == "frame":
                    newest_frame = event.data
                elif event.kind == "connected":
                    self.viewer_status.set("Demande envoyée — autorisation en attente")
                    self.remote_nav.configure(state="normal")
                    self._show_page("remote")
                elif event.kind == "waiting":
                    self.viewer_status.set("L’utilisateur distant doit autoriser la session")
                    self.remote_status_label.configure(text="Autorisation locale en attente")
                elif event.kind == "authorized":
                    self.viewer_status.set("Session autorisée — contrôle actif")
                    self.remote_status_label.configure(text="Contrôle distant actif")
                    self.canvas.configure(cursor="crosshair")
                    self.canvas.focus_set()
                elif event.kind == "server_message":
                    self.viewer_status.set(str(event.data))
                    self.remote_status_label.configure(text=str(event.data))
                elif event.kind == "error":
                    self.viewer_status.set("Échec de connexion")
                    messagebox.showerror("RemoteForge", str(event.data))
                elif event.kind == "disconnected":
                    self.viewer_status.set("Prêt à apporter une assistance")
                    self.connect_button.configure(state="normal")
                    self.remote_nav.configure(state="disabled")
                    self.canvas.configure(cursor="arrow")
                    self._show_page("home")

        if newest_frame is not None:
            self._set_frame(newest_frame)
        self.after(75, self._process_events)

    def _log(self, message: str) -> None:
        timestamp = time.strftime("%H:%M:%S")
        self.log_box.configure(state="normal")
        self.log_box.insert("end", f"[{timestamp}] {message}\n")
        self.log_box.see("end")
        self.log_box.configure(state="disabled")

    def _bind_remote_controls(self) -> None:
        self.canvas.bind("<Configure>", lambda _event: self._redraw_image())
        self.canvas.bind("<Motion>", self._on_mouse_move)
        self.canvas.bind("<ButtonPress-1>", lambda event: self._on_button(event, "left", "down"))
        self.canvas.bind("<ButtonRelease-1>", lambda event: self._on_button(event, "left", "up"))
        self.canvas.bind("<ButtonPress-3>", lambda event: self._on_button(event, "right", "down"))
        self.canvas.bind("<ButtonRelease-3>", lambda event: self._on_button(event, "right", "up"))
        self.canvas.bind("<ButtonPress-2>", lambda event: self._on_button(event, "middle", "down"))
        self.canvas.bind("<ButtonRelease-2>", lambda event: self._on_button(event, "middle", "up"))
        self.canvas.bind("<MouseWheel>", self._on_wheel)
        self.canvas.bind("<KeyPress>", self._on_key_down)
        self.canvas.bind("<KeyRelease>", self._on_key_up)

    def _normalized_position(self, event: tk.Event) -> tuple[float, float] | None:
        left, top, width, height = self.image_bounds
        if width <= 1 or height <= 1 or not (left <= event.x <= left + width and top <= event.y <= top + height):
            return None
        return (
            max(0.0, min(1.0, (event.x - left) / width)),
            max(0.0, min(1.0, (event.y - top) / height)),
        )

    def _on_mouse_move(self, event: tk.Event) -> None:
        now = time.monotonic()
        if now - self.last_motion_sent < 0.035:
            return
        position = self._normalized_position(event)
        if position is not None:
            self.last_motion_sent = now
            self.viewer.send_control({"type": "mouse_move", "x": position[0], "y": position[1]})

    def _on_button(self, event: tk.Event, button: str, action: str) -> None:
        position = self._normalized_position(event)
        if position is None:
            return
        self.canvas.focus_set()
        self.viewer.send_control({"type": "mouse_move", "x": position[0], "y": position[1]})
        self.viewer.send_control({"type": "mouse_button", "button": button, "action": action})

    def _on_wheel(self, event: tk.Event) -> None:
        self.viewer.send_control({"type": "wheel", "delta": 1 if event.delta > 0 else -1})

    def _on_key_down(self, event: tk.Event) -> str | None:
        code = browser_key_code(event)
        if code:
            self.viewer.send_control({"type": "key_down", "code": code})
            return "break"
        return None

    def _on_key_up(self, event: tk.Event) -> str | None:
        code = browser_key_code(event)
        if code:
            self.viewer.send_control({"type": "key_up", "code": code})
            return "break"
        return None

    def _set_frame(self, frame_data: bytes) -> None:
        try:
            image = Image.open(io.BytesIO(frame_data)).convert("RGB")
            self.current_image = image.copy()
        except Exception:  # noqa: BLE001
            return
        self._redraw_image()

    def _redraw_image(self) -> None:
        if self.current_image is None:
            return
        canvas_width = max(1, self.canvas.winfo_width())
        canvas_height = max(1, self.canvas.winfo_height())
        source_width, source_height = self.current_image.size
        scale = min(canvas_width / source_width, canvas_height / source_height)
        target_width = max(1, int(source_width * scale))
        target_height = max(1, int(source_height * scale))
        left = (canvas_width - target_width) // 2
        top = (canvas_height - target_height) // 2
        resized = self.current_image.resize((target_width, target_height), Image.Resampling.LANCZOS)
        self.tk_image = ImageTk.PhotoImage(resized)
        self.canvas.delete("remote_screen")
        self.canvas.itemconfigure(self.placeholder, state="hidden")
        self.canvas.create_image(left, top, image=self.tk_image, anchor="nw", tags="remote_screen")
        self.image_bounds = (left, top, target_width, target_height)

    def _on_close(self) -> None:
        self.host.stop()
        self.viewer.disconnect()
        self.after(180, self.destroy)


def main() -> int:
    app = RemoteForgeApp()
    app.mainloop()
    return 0
