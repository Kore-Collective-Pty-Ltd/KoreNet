#!/usr/bin/env python3
"""Native Windows GUI for the KoreNet ledger device sync bridge."""

from __future__ import annotations

import json
import os
import queue
import sys
import threading
import tkinter as tk
from datetime import datetime, timezone
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk

from bridge_auth import AuthorizationError, load_auth_policy
from device_provisioning import (
    ProvisioningError,
    default_registry_path,
    load_registry,
    provision_device,
    remove_device,
    resolve_device,
)
from ledger_device_sync import SyncError, run_adapter, sync_envelope


APP_DIR = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "KoreNet" / "LedgerDeviceSync"
CONFIG_FILE = APP_DIR / "config.json"
DEFAULT_STATE_FILE = APP_DIR / "ledger-device.cursor"
SOURCE_LEDGER_ADAPTER = Path(__file__).parent / "adapters" / "ledger" / "ledger_adapter.mjs"
INSTALLED_LEDGER_ADAPTER = Path(sys.prefix) / "adapters" / "ledger" / "ledger_adapter.mjs"
BUNDLED_LEDGER_ADAPTER = (
    SOURCE_LEDGER_ADAPTER if SOURCE_LEDGER_ADAPTER.exists() else INSTALLED_LEDGER_ADAPTER
)


class LedgerSyncApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("KoreNet Ledger Device Sync")
        self.geometry("820x730")
        self.minsize(700, 620)
        self.configure(background="#f4f6f8")

        self.endpoint = tk.StringVar(value="https://fabric-ledger.korenet.cloud")
        self.adapter_command = tk.StringVar()
        self.adapter_profile = tk.StringVar()
        self.use_bundled_ledger = tk.BooleanVar(value=True)
        self.token_env = tk.StringVar(value="KORENET_LEDGER_ACCESS_TOKEN")
        self.state_file = tk.StringVar(value=str(DEFAULT_STATE_FILE))
        self.auth_policy = tk.StringVar()
        self.bridge_mode = tk.BooleanVar(value=False)
        self.provisioned_device_id = tk.StringVar()
        self.poll_seconds = tk.IntVar(value=30)
        self.status = tk.StringVar(value="Stopped")
        self.device = tk.StringVar(value="No verified device observed")
        self.last_sync = tk.StringVar(value="Never")

        self._events: queue.Queue[tuple[str, object]] = queue.Queue()
        self._stop_event = threading.Event()
        self._worker: threading.Thread | None = None

        self._configure_style()
        self._build_menu()
        self._build_ui()
        self._load_config()
        self.after(100, self._drain_events)
        self.protocol("WM_DELETE_WINDOW", self._close)

    def _configure_style(self) -> None:
        style = ttk.Style(self)
        if "vista" in style.theme_names():
            style.theme_use("vista")
        style.configure("Title.TLabel", font=("Segoe UI Semibold", 18), background="#f4f6f8", foreground="#16212b")
        style.configure("Subtitle.TLabel", font=("Segoe UI", 10), background="#f4f6f8", foreground="#52606d")
        style.configure("Status.TLabel", font=("Segoe UI Semibold", 10), foreground="#075985")
        style.configure("TButton", padding=(12, 7))

    def _build_menu(self) -> None:
        menu = tk.Menu(self)
        devices = tk.Menu(menu, tearoff=False)
        devices.add_command(label="Provision device...", command=self._provision_device)
        devices.add_command(label="Select provisioned device...", command=self._select_provisioned_device)
        devices.add_command(label="Clear provisioned selection", command=self._clear_provisioned_device)
        devices.add_separator()
        devices.add_command(label="Remove provisioned device...", command=self._remove_provisioned_device)
        menu.add_cascade(label="Devices", menu=devices)
        self.configure(menu=menu)

    def _build_ui(self) -> None:
        root = ttk.Frame(self, padding=8)
        root.pack(fill="both", expand=True)
        ttk.Label(root, text="KoreNet Ledger Device Sync", style="Title.TLabel").pack(anchor="w")
        ttk.Label(
            root,
            text="Verified device observations to KoreNet shadow ledger",
            style="Subtitle.TLabel",
        ).pack(anchor="w", pady=(2, 4))

        form = ttk.LabelFrame(root, text="Connection", padding=8)
        form.pack(fill="x")
        form.columnconfigure(1, weight=1)
        self._field(form, 0, "KoreNet endpoint", self.endpoint)
        self._field(form, 1, "Vendor adapter executable", self.adapter_command, browse=True)
        self._field(form, 2, "Adapter account profile", self.adapter_profile, browse=True)
        self._field(form, 3, "Token environment variable", self.token_env)
        self._field(form, 4, "Authentication policy", self.auth_policy, browse=True)
        self._field(form, 5, "Cursor file", self.state_file, browse=True, save=True)

        ttk.Label(form, text="Poll interval (seconds)").grid(row=6, column=0, sticky="w", pady=7)
        ttk.Spinbox(form, from_=5, to=86400, textvariable=self.poll_seconds, width=10).grid(
            row=6, column=1, sticky="w", padx=(12, 0), pady=7
        )
        ttk.Checkbutton(
            form,
            text="Use bundled Ledger manufacturer USB/HID adapter",
            variable=self.use_bundled_ledger,
        ).grid(row=7, column=0, columnspan=3, sticky="w", pady=(6, 2))
        ttk.Checkbutton(
            form,
            text="Bridge mode: require external authentication quorum before device access",
            variable=self.bridge_mode,
        ).grid(row=8, column=0, columnspan=3, sticky="w", pady=(4, 2))

        controls = ttk.Frame(root, padding=(0, 6, 0, 5))
        controls.pack(fill="x")
        self.test_button = ttk.Button(controls, text="Verify device", command=self._verify_device)
        self.test_button.pack(side="left")
        self.sync_button = ttk.Button(controls, text="Sync once", command=self._sync_once)
        self.sync_button.pack(side="left", padx=(8, 0))
        self.start_button = ttk.Button(controls, text="Start live sync", command=self._start_live)
        self.start_button.pack(side="left", padx=(8, 0))
        self.stop_button = ttk.Button(controls, text="Stop", command=self._stop, state="disabled")
        self.stop_button.pack(side="left", padx=(8, 0))

        summary = ttk.LabelFrame(root, text="Status", padding=8)
        summary.pack(fill="x")
        summary.columnconfigure(1, weight=1)
        self._summary_row(summary, 0, "State", self.status, "Status.TLabel")
        self._summary_row(summary, 1, "Device", self.device)
        self._summary_row(summary, 2, "Last sync", self.last_sync)
        self.progress = ttk.Progressbar(summary, mode="indeterminate")
        self.progress.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(6, 0))

        log_frame = ttk.LabelFrame(root, text="Activity", padding=8)
        log_frame.pack(fill="both", expand=True, pady=(6, 0))
        self.log = tk.Text(
            log_frame,
            height=4,
            wrap="word",
            state="disabled",
            font=("Cascadia Mono", 9),
            background="#101820",
            foreground="#dce7ef",
            insertbackground="#dce7ef",
            relief="flat",
            padx=10,
            pady=10,
        )
        self.log.pack(fill="both", expand=True)

    def _field(
        self,
        parent: ttk.Frame,
        row: int,
        label: str,
        variable: tk.StringVar,
        browse: bool = False,
        save: bool = False,
    ) -> None:
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", pady=3)
        entry = ttk.Entry(parent, textvariable=variable)
        entry.grid(row=row, column=1, sticky="ew", padx=(12, 8 if browse else 0), pady=3)
        if browse:
            ttk.Button(
                parent,
                text="Browse...",
                command=lambda: self._browse(variable, save),
            ).grid(row=row, column=2, pady=3)

    @staticmethod
    def _summary_row(parent: ttk.Frame, row: int, label: str, variable: tk.StringVar, style: str | None = None) -> None:
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="nw", pady=3)
        ttk.Label(parent, textvariable=variable, style=style).grid(row=row, column=1, sticky="w", padx=(16, 0), pady=3)

    def _browse(self, variable: tk.StringVar, save: bool) -> None:
        if save:
            selected = filedialog.asksaveasfilename(initialfile="ledger-device.cursor")
        else:
            selected = filedialog.askopenfilename(title="Select the verified vendor adapter")
        if selected:
            variable.set(selected)

    def _settings(self) -> tuple[str, str, tuple[str, ...], Path, int, Path | None]:
        endpoint = self.endpoint.get().strip()
        provisioned_id = self.provisioned_device_id.get().strip()
        if provisioned_id:
            provisioned = resolve_device(default_registry_path(), provisioned_id)
            command = provisioned.command
            state_file = provisioned.state_file
            auth_policy_path = provisioned.auth_policy_path
            token_env = provisioned.token_env
        else:
            token_env = self.token_env.get().strip()
            adapter_executable = self.adapter_command.get().strip().strip('"')
            profile_value = self.adapter_profile.get().strip().strip('"')
            if self.use_bundled_ledger.get():
                if not profile_value:
                    raise SyncError("The bundled Ledger adapter requires an account profile")
                if not BUNDLED_LEDGER_ADAPTER.exists():
                    raise SyncError("The bundled Ledger adapter is not installed")
                command = ("node", str(BUNDLED_LEDGER_ADAPTER), "--config", profile_value)
            else:
                command = (adapter_executable,) if adapter_executable else ()
                if command and profile_value:
                    command = (*command, "--config", profile_value)
            state_file = Path(self.state_file.get()).expanduser()
            auth_policy_path = None
            if self.bridge_mode.get():
                policy_value = self.auth_policy.get().strip().strip('"')
                if not policy_value:
                    raise SyncError("Bridge mode requires an authentication policy")
                auth_policy_path = Path(policy_value).expanduser()
                policy = load_auth_policy(auth_policy_path)
                self._append_log(
                    f"Bridge policy loaded: {policy.threshold} of {len(policy.providers)} authenticators required"
                )
        if not endpoint.lower().startswith("https://"):
            raise SyncError("The Windows GUI requires an HTTPS KoreNet endpoint")
        if not command:
            raise SyncError("Select or enter the verified vendor adapter")
        if not token_env or not token:
            raise SyncError(f"Set the {token_env or 'token'} environment variable before syncing")
        interval = self.poll_seconds.get()
        if interval < 5:
            raise SyncError("Poll interval must be at least 5 seconds")
        return endpoint, token, command, state_file, interval, auth_policy_path

    def _save_config(self) -> None:
        APP_DIR.mkdir(parents=True, exist_ok=True)
        data = {
            "endpoint": self.endpoint.get().strip(),
            "adapterCommand": self.adapter_command.get().strip(),
            "adapterProfile": self.adapter_profile.get().strip(),
            "useBundledLedger": self.use_bundled_ledger.get(),
            "tokenEnvironmentVariable": self.token_env.get().strip(),
            "stateFile": self.state_file.get().strip(),
            "authPolicy": self.auth_policy.get().strip(),
            "bridgeMode": self.bridge_mode.get(),
            "provisionedDeviceId": self.provisioned_device_id.get().strip(),
            "pollSeconds": self.poll_seconds.get(),
        }
        CONFIG_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")

    def _load_config(self) -> None:
        if not CONFIG_FILE.exists():
            return
        try:
            data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
            self.endpoint.set(data.get("endpoint", self.endpoint.get()))
            self.adapter_command.set(data.get("adapterCommand", ""))
            self.adapter_profile.set(data.get("adapterProfile", ""))
            self.use_bundled_ledger.set(bool(data.get("useBundledLedger", True)))
            self.token_env.set(data.get("tokenEnvironmentVariable", self.token_env.get()))
            self.state_file.set(data.get("stateFile", self.state_file.get()))
            self.auth_policy.set(data.get("authPolicy", ""))
            self.bridge_mode.set(bool(data.get("bridgeMode", False)))
            self.provisioned_device_id.set(data.get("provisionedDeviceId", ""))
            self.poll_seconds.set(int(data.get("pollSeconds", 30)))
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            self._append_log(f"Configuration was not loaded: {exc}")

    def _set_running(self, running: bool, state: str) -> None:
        self.status.set(state)
        self.test_button.configure(state="disabled" if running else "normal")
        self.sync_button.configure(state="disabled" if running else "normal")
        self.start_button.configure(state="disabled" if running else "normal")
        self.stop_button.configure(state="normal" if running else "disabled")
        if running:
            self.progress.start(12)
        else:
            self.progress.stop()

    def _launch(self, action: str, continuous: bool) -> None:
        if self._worker and self._worker.is_alive():
            return
        try:
            settings = self._settings()
            self._save_config()
        except (OSError, AuthorizationError, ProvisioningError, SyncError, tk.TclError) as exc:
            messagebox.showerror("Cannot start", str(exc), parent=self)
            return
        self._stop_event.clear()
        self._set_running(True, action)
        verify_only = action == "Verifying device"
        self._worker = threading.Thread(
            target=self._worker_main,
            args=(settings, continuous, verify_only),
            daemon=True,
        )
        self._worker.start()

    def _verify_device(self) -> None:
        self._launch("Verifying device", continuous=False)

    def _sync_once(self) -> None:
        self._launch("Syncing", continuous=False)

    def _start_live(self) -> None:
        self._launch("Live sync running", continuous=True)

    def _worker_main(
        self,
        settings: tuple[str, str, tuple[str, ...], Path, int, Path | None],
        continuous: bool,
        verify_only: bool,
    ) -> None:
        endpoint, token, command, state_file, interval, auth_policy_path = settings
        try:
            while not self._stop_event.is_set():
                cursor = state_file.read_text(encoding="utf-8").strip() if state_file.exists() else None
                envelope = run_adapter(command, cursor, auth_policy_path)
                identity = envelope["device"]
                self._events.put(("device", f"{identity['manufacturer']} {identity['model']} ({identity['deviceId']})"))
                if verify_only:
                    self._events.put(("log", "Device identity and attestation verified; no records were sent."))
                else:
                    count = sync_envelope(endpoint, token, envelope, state_file, allow_http=False)
                    self._events.put(("synced", count))
                if not continuous or self._stop_event.wait(interval):
                    break
        except (OSError, SyncError) as exc:
            self._events.put(("error", str(exc)))
        finally:
            self._events.put(("stopped", None))

    def _stop(self) -> None:
        self._stop_event.set()
        self.status.set("Stopping")

    def _provision_device(self) -> None:
        device_id = simpledialog.askstring("Provision device", "Device ID", parent=self)
        if not device_id:
            return
        display_name = simpledialog.askstring("Provision device", "Display name", parent=self)
        if not display_name:
            return
        manifest = filedialog.askopenfilename(title="Select adapter manifest", filetypes=[("Adapter manifest", "*.json")])
        if not manifest:
            return
        profile = filedialog.askopenfilename(title="Select adapter profile", filetypes=[("JSON", "*.json")])
        if not profile:
            return
        auth_policy = filedialog.askopenfilename(
            title="Select authentication policy (Cancel for none)", filetypes=[("JSON", "*.json")]
        )
        token_env = simpledialog.askstring(
            "Provision device",
            "KoreNet token environment-variable name",
            initialvalue="KORENET_LEDGER_ACCESS_TOKEN",
            parent=self,
        )
        if not token_env:
            return
        try:
            provisioned = provision_device(
                default_registry_path(),
                device_id.strip(),
                display_name.strip(),
                Path(manifest),
                Path(profile),
                Path(auth_policy) if auth_policy else None,
                token_env.strip(),
            )
            self.provisioned_device_id.set(provisioned.device_id)
            self.status.set(f"Provisioned: {provisioned.display_name}")
            self._save_config()
            messagebox.showinfo("Device provisioned", f"{provisioned.display_name}\n{provisioned.adapter_id}", parent=self)
        except (OSError, ProvisioningError) as exc:
            messagebox.showerror("Provisioning failed", str(exc), parent=self)

    def _select_provisioned_device(self) -> None:
        try:
            registry = load_registry(default_registry_path())
            device_ids = sorted(registry["devices"])
            if not device_ids:
                messagebox.showinfo("Provisioned devices", "No devices are provisioned.", parent=self)
                return
            selected = simpledialog.askstring(
                "Select provisioned device",
                "Enter a device ID:\n\n" + "\n".join(device_ids),
                initialvalue=self.provisioned_device_id.get() or device_ids[0],
                parent=self,
            )
            if not selected:
                return
            provisioned = resolve_device(default_registry_path(), selected.strip())
            self.provisioned_device_id.set(provisioned.device_id)
            self.status.set(f"Selected: {provisioned.display_name}")
            self._save_config()
        except (OSError, ProvisioningError) as exc:
            messagebox.showerror("Device selection failed", str(exc), parent=self)

    def _clear_provisioned_device(self) -> None:
        self.provisioned_device_id.set("")
        self.status.set("Manual adapter mode")
        self._save_config()

    def _remove_provisioned_device(self) -> None:
        device_id = self.provisioned_device_id.get().strip()
        if not device_id:
            device_id = simpledialog.askstring("Remove provisioned device", "Device ID", parent=self) or ""
        if not device_id or not messagebox.askyesno(
            "Remove provisioned device", f"Remove {device_id} from this workstation?", parent=self
        ):
            return
        try:
            remove_device(default_registry_path(), device_id)
            if self.provisioned_device_id.get() == device_id:
                self.provisioned_device_id.set("")
            self.status.set("Device removed")
            self._save_config()
        except (OSError, ProvisioningError) as exc:
            messagebox.showerror("Removal failed", str(exc), parent=self)

    def _drain_events(self) -> None:
        try:
            while True:
                event, value = self._events.get_nowait()
                if event == "device":
                    self.device.set(str(value))
                    self._append_log(f"Verified {value}")
                elif event == "synced":
                    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
                    self.last_sync.set(f"{timestamp} ({value} entries)")
                    self._append_log(f"Shadow sync acknowledged: {value} entries")
                elif event == "log":
                    self._append_log(str(value))
                elif event == "error":
                    self.status.set("Failed closed")
                    self._append_log(f"FAILED: {value}")
                    messagebox.showerror("Sync stopped", str(value), parent=self)
                elif event == "stopped":
                    final_state = "Failed closed" if self.status.get() == "Failed closed" else "Stopped"
                    self._set_running(False, final_state)
        except queue.Empty:
            pass
        self.after(100, self._drain_events)

    def _append_log(self, message: str) -> None:
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.log.configure(state="normal")
        self.log.insert("end", f"[{timestamp}] {message}\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def _close(self) -> None:
        self._stop_event.set()
        self.destroy()


def main() -> None:
    LedgerSyncApp().mainloop()


if __name__ == "__main__":
    main()