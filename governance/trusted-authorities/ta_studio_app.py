#!/usr/bin/env python3
"""KoreNet Trusted-Authority Studio — a Windows desktop app (Tkinter).

Two functions, both fail-closed and non-authoritative:
  1. REGISTER LIBRARY — create/classify/catalogue trusted-authority registers
     (public key only) into the same library the CLI manages, and export the
     executor ``registry-json``.
  2. INDIVIDUAL SIGNING — an authorised approver, using a PRIVATE KEY THEY
     CONTROL, signs an RS256 approval envelope for a specific runbook +
     parameters. The private key is loaded only into memory for the signing
     click and is never written to the library or logged.

This app NEVER executes a runbook, moves money, pushes to Key Vault/cluster, or
lifts any gate. A signed envelope it produces is still subject to every executor
gate (registry membership, nonce single-use, PNR preflight, receipt signing, and
the exact confirmation phrase).

Run:  python ta_studio_app.py
"""

from __future__ import annotations

import json
import sys
import traceback
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import approval_signing as sig
from trusted_authority_registry import (
    CLASSIFICATION_ENVIRONMENTS,
    CLASSIFICATION_SENSITIVITIES,
    CLASSIFICATION_TIERS,
    Classification,
    RegistryError,
    RegistryLibrary,
    TrustedAuthorityEntry,
)

try:
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk
except Exception as exc:  # pragma: no cover - headless environments
    raise SystemExit(f"Tkinter is required to run TA Studio: {exc}")


class TrustedAuthorityStudio(tk.Tk):
    def __init__(self, library_dir: str | None = None) -> None:
        super().__init__()
        self.title("KoreNet Trusted-Authority Studio")
        self.geometry("980x760")
        self.minsize(860, 680)
        self.library = RegistryLibrary(library_dir or RegistryLibrary().library_dir)

        notebook = ttk.Notebook(self)
        notebook.pack(fill="both", expand=True, padx=8, pady=8)
        self._register_tab = self._build_register_tab(notebook)
        self._signing_tab = self._build_signing_tab(notebook)
        notebook.add(self._register_tab, text="Register Library")
        notebook.add(self._signing_tab, text="Individual Signing")

        self._status = tk.StringVar(value=f"Library: {self.library.library_dir}")
        ttk.Label(self, textvariable=self._status, relief="sunken", anchor="w").pack(
            fill="x", side="bottom"
        )
        self._refresh_catalogue()

    # ------------------------------------------------------------------ helpers
    def _set_status(self, text: str) -> None:
        self._status.set(text)

    @staticmethod
    def _csv(value: str) -> list[str]:
        return [part.strip() for part in value.split(",") if part.strip()]

    def _report_error(self, exc: Exception) -> None:
        messagebox.showerror("Error", str(exc))
        self._set_status(f"ERROR: {exc}")

    # ---------------------------------------------------------- register tab UI
    def _build_register_tab(self, parent: ttk.Notebook) -> ttk.Frame:
        frame = ttk.Frame(parent)
        form = ttk.LabelFrame(
            frame, text="Create / update trusted-authority register (public key only)"
        )
        form.pack(fill="x", padx=8, pady=6)

        self._r_authority = self._labeled_entry(form, "Authority ID", 0)
        self._r_roles = self._labeled_entry(form, "Roles (comma-separated)", 1)
        self._r_channels = self._labeled_entry(
            form, "Source channels (comma-separated)", 2
        )
        self._r_description = self._labeled_entry(form, "Description", 3)
        self._r_tags = self._labeled_entry(form, "Meta tags (comma-separated)", 4)

        ttk.Label(form, text="Classification").grid(
            row=5, column=0, sticky="w", padx=6, pady=4
        )
        cls_row = ttk.Frame(form)
        cls_row.grid(row=5, column=1, sticky="w")
        self._r_tier = self._combo(cls_row, CLASSIFICATION_TIERS, 0, "tier")
        self._r_env = self._combo(
            cls_row, CLASSIFICATION_ENVIRONMENTS, 1, "environment"
        )
        self._r_sensitivity = self._combo(
            cls_row, CLASSIFICATION_SENSITIVITIES, 2, "sensitivity"
        )
        self._r_scope = tk.StringVar(value="global")
        ttk.Entry(cls_row, textvariable=self._r_scope, width=14).grid(
            row=0, column=3, padx=3
        )

        ttk.Label(form, text="Public key PEM").grid(
            row=6, column=0, sticky="nw", padx=6, pady=4
        )
        self._r_pem = tk.Text(form, height=8, width=80)
        self._r_pem.grid(row=6, column=1, sticky="we", padx=6, pady=4)
        form.columnconfigure(1, weight=1)

        self._r_enabled = tk.BooleanVar(value=True)
        self._r_overwrite = tk.BooleanVar(value=False)
        opts = ttk.Frame(form)
        opts.grid(row=7, column=1, sticky="w")
        ttk.Checkbutton(opts, text="Enabled", variable=self._r_enabled).pack(
            side="left"
        )
        ttk.Checkbutton(
            opts, text="Overwrite if exists", variable=self._r_overwrite
        ).pack(side="left", padx=12)

        buttons = ttk.Frame(form)
        buttons.grid(row=8, column=1, sticky="w", pady=6)
        ttk.Button(
            buttons, text="Load PEM file…", command=self._load_pem_into_register
        ).pack(side="left")
        ttk.Button(
            buttons, text="Generate keypair…", command=self._generate_keypair
        ).pack(side="left", padx=6)
        ttk.Button(buttons, text="Validate", command=self._validate_register_form).pack(
            side="left", padx=6
        )
        ttk.Button(buttons, text="Add to library", command=self._add_register).pack(
            side="left", padx=6
        )

        cat = ttk.LabelFrame(frame, text="Catalogue")
        cat.pack(fill="both", expand=True, padx=8, pady=6)
        cols = ("authorityId", "enabled", "classification", "tags", "roles")
        self._tree = ttk.Treeview(cat, columns=cols, show="headings", height=8)
        widths = {
            "authorityId": 240,
            "enabled": 70,
            "classification": 220,
            "tags": 160,
            "roles": 160,
        }
        for col in cols:
            self._tree.heading(col, text=col)
            self._tree.column(col, width=widths[col], anchor="w")
        self._tree.pack(fill="both", expand=True, side="left")
        scroll = ttk.Scrollbar(cat, orient="vertical", command=self._tree.yview)
        scroll.pack(side="right", fill="y")
        self._tree.configure(yscrollcommand=scroll.set)
        self._tree.bind("<<TreeviewSelect>>", self._on_catalogue_select)

        actions = ttk.Frame(frame)
        actions.pack(fill="x", padx=8, pady=4)
        ttk.Button(actions, text="Refresh", command=self._refresh_catalogue).pack(
            side="left"
        )
        ttk.Button(
            actions, text="Enable selected", command=lambda: self._toggle_selected(True)
        ).pack(side="left", padx=6)
        ttk.Button(
            actions,
            text="Disable selected",
            command=lambda: self._toggle_selected(False),
        ).pack(side="left", padx=6)
        ttk.Button(
            actions, text="Export registry-json…", command=self._export_registry
        ).pack(side="left", padx=6)
        return frame

    # ---------------------------------------------------------- signing tab UI
    def _build_signing_tab(self, parent: ttk.Notebook) -> ttk.Frame:
        frame = ttk.Frame(parent)
        note = (
            "Individual approval-envelope signing. The private key you select is used only for this\n"
            "signing action, held in memory, never stored or logged. This authorises nothing on its own —\n"
            "the executor still enforces registry membership, single-use nonce, PNR preflight, and the phrase."
        )
        ttk.Label(frame, text=note, foreground="#804000", justify="left").pack(
            anchor="w", padx=10, pady=6
        )

        form = ttk.LabelFrame(frame, text="Approval envelope")
        form.pack(fill="x", padx=8, pady=6)
        self._s_authority = self._labeled_entry(form, "Authority ID", 0)
        self._s_role = self._labeled_entry(form, "Authority role", 1)
        self._s_channel = self._labeled_entry(form, "Source channel", 2)
        self._s_runbook = self._labeled_entry(form, "Runbook ID", 3)
        self._s_correlation = self._labeled_entry(form, "Correlation ID (UUID)", 4)
        self._s_correlation.insert(0, str(uuid.uuid4()))
        self._s_lifetime = self._labeled_entry(form, "Lifetime seconds (<=300)", 5)
        self._s_lifetime.insert(0, "300")

        ttk.Label(form, text="Parameters (JSON)").grid(
            row=6, column=0, sticky="nw", padx=6, pady=4
        )
        self._s_params = tk.Text(form, height=6, width=80)
        self._s_params.insert("1.0", "{\n}\n")
        self._s_params.grid(row=6, column=1, sticky="we", padx=6, pady=4)
        form.columnconfigure(1, weight=1)

        self._s_private_path = tk.StringVar(value="")
        key_row = ttk.Frame(form)
        key_row.grid(row=7, column=1, sticky="w", pady=4)
        ttk.Entry(key_row, textvariable=self._s_private_path, width=64).pack(
            side="left"
        )
        ttk.Button(
            key_row, text="Select private key…", command=self._select_private_key
        ).pack(side="left", padx=6)

        btns = ttk.Frame(form)
        btns.grid(row=8, column=1, sticky="w", pady=6)
        ttk.Button(btns, text="New correlation ID", command=self._new_correlation).pack(
            side="left"
        )
        ttk.Button(btns, text="Sign envelope", command=self._sign_envelope).pack(
            side="left", padx=6
        )
        ttk.Button(btns, text="Save envelope…", command=self._save_envelope).pack(
            side="left", padx=6
        )

        out = ttk.LabelFrame(frame, text="Signed envelope (self-verified)")
        out.pack(fill="both", expand=True, padx=8, pady=6)
        self._s_output = tk.Text(out, height=14, width=100)
        self._s_output.pack(fill="both", expand=True)
        return frame

    # -------------------------------------------------------------- UI helpers
    def _labeled_entry(self, parent: tk.Widget, label: str, row: int) -> tk.Entry:
        ttk.Label(parent, text=label).grid(
            row=row, column=0, sticky="w", padx=6, pady=3
        )
        entry = ttk.Entry(parent, width=64)
        entry.grid(row=row, column=1, sticky="we", padx=6, pady=3)
        return entry

    def _combo(self, parent: tk.Widget, values, col: int, _name: str) -> tk.StringVar:
        var = tk.StringVar(value=values[0])
        ttk.Combobox(
            parent, textvariable=var, values=list(values), width=13, state="readonly"
        ).grid(row=0, column=col, padx=3)
        return var

    # ------------------------------------------------------------ register ops
    def _load_pem_into_register(self) -> None:
        path = filedialog.askopenfilename(
            title="Select public key PEM",
            filetypes=[("PEM", "*.pem *.pub *.crt"), ("All", "*.*")],
        )
        if path:
            self._r_pem.delete("1.0", "end")
            self._r_pem.insert("1.0", Path(path).read_text(encoding="utf-8"))

    def _generate_keypair(self) -> None:
        try:
            pub_path = filedialog.asksaveasfilename(
                title="Save PUBLIC key as",
                defaultextension=".pem",
                filetypes=[("PEM", "*.pem")],
            )
            if not pub_path:
                return
            private_pem, public_pem = sig.generate_rsa_keypair(4096)
            Path(pub_path).write_text(public_pem, encoding="utf-8")
            priv_path = filedialog.asksaveasfilename(
                title="Save PRIVATE key (PROTECT / keep offline) — Cancel to skip",
                defaultextension=".pem",
                filetypes=[("PEM", "*.pem")],
            )
            if priv_path:
                Path(priv_path).write_text(private_pem, encoding="utf-8")
            self._r_pem.delete("1.0", "end")
            self._r_pem.insert("1.0", public_pem)
            self._set_status(
                f"Keypair generated. Fingerprint {sig.public_key_fingerprint(public_pem)}"
            )
        except Exception as exc:  # noqa: BLE001
            self._report_error(exc)

    def _build_entry_from_form(self) -> TrustedAuthorityEntry:
        return TrustedAuthorityEntry(
            authorityId=self._r_authority.get().strip(),
            enabled=bool(self._r_enabled.get()),
            roles=self._csv(self._r_roles.get()),
            sourceChannels=self._csv(self._r_channels.get()),
            publicKeyPem=self._r_pem.get("1.0", "end").strip() + "\n",
            classification=Classification(
                tier=self._r_tier.get(),
                environment=self._r_env.get(),
                sensitivity=self._r_sensitivity.get(),
                scope=self._r_scope.get().strip() or "global",
            ),
            description=self._r_description.get().strip(),
            tags=self._csv(self._r_tags.get()),
        )

    def _validate_register_form(self) -> None:
        try:
            self._build_entry_from_form().validate()
            messagebox.showinfo(
                "Valid", "Register entry is valid against the executor contract."
            )
            self._set_status("Register entry valid.")
        except (RegistryError, sig.ApprovalSigningError) as exc:
            self._report_error(exc)

    def _add_register(self) -> None:
        try:
            entry = self._build_entry_from_form()
            self.library.add(
                entry, actor="ta-studio", overwrite=bool(self._r_overwrite.get())
            )
            self._set_status(f"Registered {entry.authorityId}  {entry.fingerprint}")
            self._refresh_catalogue()
        except (RegistryError, sig.ApprovalSigningError) as exc:
            self._report_error(exc)

    def _refresh_catalogue(self) -> None:
        for item in self._tree.get_children():
            self._tree.delete(item)
        for entry in sorted(self.library.load().values(), key=lambda x: x.authorityId):
            c = entry.classification
            self._tree.insert(
                "",
                "end",
                iid=entry.authorityId,
                values=(
                    entry.authorityId,
                    "yes" if entry.enabled else "no",
                    f"{c.tier}/{c.environment}/{c.sensitivity}",
                    ",".join(entry.tags),
                    ",".join(entry.roles),
                ),
            )

    def _on_catalogue_select(self, _event=None) -> None:
        selection = self._tree.selection()
        if selection:
            self._set_status(f"Selected {selection[0]}")

    def _toggle_selected(self, enabled: bool) -> None:
        selection = self._tree.selection()
        if not selection:
            messagebox.showinfo(
                "No selection", "Select an authority in the catalogue first."
            )
            return
        try:
            for authority_id in selection:
                self.library.set_enabled(authority_id, enabled, actor="ta-studio")
            self._refresh_catalogue()
            self._set_status(
                ("Enabled " if enabled else "Disabled ") + ", ".join(selection)
            )
        except RegistryError as exc:
            self._report_error(exc)

    def _export_registry(self) -> None:
        try:
            registry = self.library.build_registry()
            path = filedialog.asksaveasfilename(
                title="Export registry-json",
                defaultextension=".json",
                filetypes=[("JSON", "*.json")],
            )
            if not path:
                return
            Path(path).write_text(
                json.dumps(registry, indent=2) + "\n", encoding="utf-8"
            )
            self._set_status(
                f"Exported {len(registry)} authorities -> {path} (provisioning to KV/CSI is a separate governed step)"
            )
        except RegistryError as exc:
            self._report_error(exc)

    # ------------------------------------------------------------- signing ops
    def _new_correlation(self) -> None:
        self._s_correlation.delete(0, "end")
        self._s_correlation.insert(0, str(uuid.uuid4()))

    def _select_private_key(self) -> None:
        path = filedialog.askopenfilename(
            title="Select PRIVATE key PEM",
            filetypes=[("PEM", "*.pem *.key"), ("All", "*.*")],
        )
        if path:
            self._s_private_path.set(path)

    def _sign_envelope(self) -> None:
        try:
            params_text = self._s_params.get("1.0", "end").strip() or "{}"
            parameters = json.loads(params_text)
            if not isinstance(parameters, dict):
                raise sig.ApprovalSigningError("parameters must be a JSON object")
            private_path = self._s_private_path.get().strip()
            if not private_path:
                raise sig.ApprovalSigningError("select a private key PEM to sign with")
            private_pem = Path(private_path).read_text(encoding="utf-8")
            envelope = sig.build_signed_envelope(
                private_key_pem=private_pem,
                authority_id=self._s_authority.get().strip(),
                authority_role=self._s_role.get().strip(),
                source_channel=self._s_channel.get().strip(),
                runbook_id=self._s_runbook.get().strip(),
                parameters=parameters,
                correlation_id=self._s_correlation.get().strip() or None,
                lifetime_seconds=int(self._s_lifetime.get().strip() or "300"),
            )
            self._s_output.delete("1.0", "end")
            self._s_output.insert(
                "1.0", json.dumps(envelope.to_dict(), indent=2) + "\n"
            )
            self._set_status(
                "Envelope signed and self-verified. It still passes through every executor gate."
            )
        except (sig.ApprovalSigningError, ValueError) as exc:
            self._report_error(exc)
        except Exception as exc:  # noqa: BLE001
            self._report_error(
                RuntimeError(traceback.format_exc().splitlines()[-1] or str(exc))
            )

    def _save_envelope(self) -> None:
        content = self._s_output.get("1.0", "end").strip()
        if not content:
            messagebox.showinfo("Nothing to save", "Sign an envelope first.")
            return
        path = filedialog.asksaveasfilename(
            title="Save signed envelope",
            defaultextension=".json",
            filetypes=[("JSON", "*.json")],
        )
        if path:
            Path(path).write_text(content + "\n", encoding="utf-8")
            self._set_status(f"Saved envelope -> {path}")


def main() -> int:
    app = TrustedAuthorityStudio()
    app.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
