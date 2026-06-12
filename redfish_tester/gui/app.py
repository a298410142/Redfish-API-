"""tkinter 簡易 GUI：與 CLI 共用 Config / Runner."""

from __future__ import annotations

import queue
import threading
import tkinter as tk
import webbrowser
from datetime import datetime
from pathlib import Path
from tkinter import messagebox, ttk

from .. import __version__
from ..config import Config
from ..models import ResultStatus
from ..registry import CATEGORIES, WRITE_GROUPS
from ..reporters import generate_reports
from ..runner import Runner, select_tests
from .. import tests  # noqa: F401  匯入以註冊全部測試

_STATUS_COLORS = {
    "PASS": "#2e9e5b", "FAIL": "#d6394a", "WARN": "#b8860b",
    "SKIP": "#808080", "ERROR": "#c2571a",
}


class App:
    def __init__(self, root: tk.Tk):
        self.root = root
        root.title(f"Redfish Tester v{__version__} - BMC Redfish API 自動化測試")
        root.geometry("860x680")
        root.minsize(760, 560)

        self.queue: queue.Queue = queue.Queue()
        self.runner: Runner | None = None
        self.worker: threading.Thread | None = None
        self.report_paths: list[str] = []

        self._build_connection_frame()
        self._build_selection_frame()
        self._build_control_frame()
        self._build_log_frame()
        root.after(100, self._drain_queue)

    # ---- UI 佈局 ----
    def _build_connection_frame(self):
        frame = ttk.LabelFrame(self.root, text="連線設定", padding=8)
        frame.pack(fill="x", padx=10, pady=(10, 4))

        self.var_host = tk.StringVar()
        self.var_port = tk.StringVar(value="443")
        self.var_user = tk.StringVar()
        self.var_password = tk.StringVar()
        self.var_scheme = tk.StringVar(value="https")
        self.var_auth = tk.StringVar(value="auto")
        self.var_verify = tk.BooleanVar(value=False)

        ttk.Label(frame, text="BMC 主機/IP").grid(row=0, column=0, sticky="w")
        ttk.Entry(frame, textvariable=self.var_host, width=22).grid(
            row=0, column=1, padx=(4, 14))
        ttk.Label(frame, text="連接埠").grid(row=0, column=2, sticky="w")
        ttk.Entry(frame, textvariable=self.var_port, width=7).grid(
            row=0, column=3, padx=(4, 14))
        ttk.Label(frame, text="協定").grid(row=0, column=4, sticky="w")
        ttk.Combobox(frame, textvariable=self.var_scheme, width=7,
                     values=["https", "http"], state="readonly").grid(
            row=0, column=5, padx=(4, 0))

        ttk.Label(frame, text="帳號").grid(row=1, column=0, sticky="w", pady=(6, 0))
        ttk.Entry(frame, textvariable=self.var_user, width=22).grid(
            row=1, column=1, padx=(4, 14), pady=(6, 0))
        ttk.Label(frame, text="密碼").grid(row=1, column=2, sticky="w", pady=(6, 0))
        ttk.Entry(frame, textvariable=self.var_password, width=18, show="*").grid(
            row=1, column=3, columnspan=2, padx=(4, 14), pady=(6, 0), sticky="w")
        ttk.Label(frame, text="認證").grid(row=1, column=5, sticky="e", pady=(6, 0))
        ttk.Combobox(frame, textvariable=self.var_auth, width=8,
                     values=["auto", "session", "basic"], state="readonly").grid(
            row=1, column=6, padx=(4, 0), pady=(6, 0))
        ttk.Checkbutton(frame, text="驗證 SSL 憑證",
                        variable=self.var_verify).grid(
            row=0, column=6, padx=(8, 0), sticky="w")

    def _build_selection_frame(self):
        frame = ttk.LabelFrame(self.root, text="測試選擇", padding=8)
        frame.pack(fill="x", padx=10, pady=4)

        readonly_cats = [c for c in CATEGORIES if c != "Write"]
        self.var_categories = {c: tk.BooleanVar(value=True) for c in readonly_cats}
        for i, cat in enumerate(readonly_cats):
            ttk.Checkbutton(frame, text=cat,
                            variable=self.var_categories[cat]).grid(
                row=i // 5, column=i % 5, sticky="w", padx=4, pady=2)

        self.var_enable_write = tk.BooleanVar(value=False)
        write_row = (len(readonly_cats) - 1) // 5 + 1
        ttk.Separator(frame, orient="horizontal").grid(
            row=write_row, column=0, columnspan=5, sticky="ew", pady=6)
        ttk.Checkbutton(
            frame, text="啟用寫入測試（會改變 BMC / 系統狀態！）",
            variable=self.var_enable_write,
            command=self._on_toggle_write).grid(
            row=write_row + 1, column=0, columnspan=3, sticky="w", padx=4)

        self.write_frame = ttk.Frame(frame)
        self.write_frame.grid(row=write_row + 2, column=0, columnspan=5,
                              sticky="w", padx=20)
        self.var_write_groups = {g: tk.BooleanVar(value=False)
                                 for g in WRITE_GROUPS}
        for i, group in enumerate(WRITE_GROUPS):
            cb = ttk.Checkbutton(self.write_frame, text=group,
                                 variable=self.var_write_groups[group])
            cb.grid(row=0, column=i, sticky="w", padx=4)
        self._set_write_groups_state("disabled")

    def _build_control_frame(self):
        frame = ttk.Frame(self.root, padding=(10, 4))
        frame.pack(fill="x")
        self.btn_run = ttk.Button(frame, text="開始測試", command=self.start_run)
        self.btn_run.pack(side="left")
        self.btn_stop = ttk.Button(frame, text="停止", command=self.stop_run,
                                   state="disabled")
        self.btn_stop.pack(side="left", padx=6)
        self.btn_report = ttk.Button(frame, text="開啟 HTML 報告",
                                     command=self.open_report, state="disabled")
        self.btn_report.pack(side="left", padx=6)
        self.progress = ttk.Progressbar(frame, mode="determinate")
        self.progress.pack(side="left", fill="x", expand=True, padx=(12, 0))
        self.lbl_progress = ttk.Label(frame, text="")
        self.lbl_progress.pack(side="left", padx=(8, 0))

    def _build_log_frame(self):
        frame = ttk.LabelFrame(self.root, text="執行紀錄", padding=4)
        frame.pack(fill="both", expand=True, padx=10, pady=(4, 10))
        self.log = tk.Text(frame, state="disabled", font=("Consolas", 9),
                           wrap="none")
        scroll = ttk.Scrollbar(frame, command=self.log.yview)
        self.log.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.log.pack(fill="both", expand=True)
        for status, color in _STATUS_COLORS.items():
            self.log.tag_configure(status, foreground=color)
        self.log.tag_configure("INFO", foreground="#1d3557")

    # ---- 事件 ----
    def _on_toggle_write(self):
        if self.var_enable_write.get():
            ok = messagebox.askyesno(
                "確認啟用寫入測試",
                "寫入測試會執行電源重啟、開機設定修改、建立測試帳號、"
                "BMC 重啟等操作，會改變受測機器狀態。\n\n"
                "請勿對生產環境使用。確定要啟用嗎？")
            if not ok:
                self.var_enable_write.set(False)
                return
            for var in self.var_write_groups.values():
                var.set(True)
            self._set_write_groups_state("normal")
        else:
            self._set_write_groups_state("disabled")

    def _set_write_groups_state(self, state: str):
        for child in self.write_frame.winfo_children():
            child.configure(state=state)

    def start_run(self):
        host = self.var_host.get().strip()
        user = self.var_user.get().strip()
        if not host or not user:
            messagebox.showerror("缺少設定", "請輸入 BMC 主機/IP 與帳號")
            return
        try:
            port = int(self.var_port.get())
        except ValueError:
            messagebox.showerror("設定錯誤", "連接埠必須是數字")
            return

        categories = [c for c, var in self.var_categories.items() if var.get()]
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        cfg = Config(
            host=host, port=port, scheme=self.var_scheme.get(),
            username=user, password=self.var_password.get(),
            auth=self.var_auth.get(), verify_ssl=self.var_verify.get(),
            categories=categories,
            enable_write=self.var_enable_write.get(),
            write_groups=[g for g, var in self.var_write_groups.items()
                          if var.get()] if self.var_enable_write.get() else [],
            output_dir=str(Path("reports") / f"{host}_{stamp}"),
            formats=["html", "xlsx", "json"],
        )
        if not select_tests(cfg):
            messagebox.showerror("無測試項目", "請至少勾選一個測試類別")
            return

        self.btn_run.configure(state="disabled")
        self.btn_stop.configure(state="normal")
        self.btn_report.configure(state="disabled")
        self.report_paths = []
        self._clear_log()
        self._append_log(f"目標: {cfg.base_url}\n", "INFO")

        self.runner = Runner(cfg, on_test_done=self._on_test_done_worker)
        self.worker = threading.Thread(target=self._run_worker, args=(cfg,),
                                       daemon=True)
        self.worker.start()

    def stop_run(self):
        if self.runner:
            self.runner.cancel()
            self._append_log("已要求停止，將在目前測試完成後中止…\n", "INFO")

    def open_report(self):
        for path in self.report_paths:
            if path.endswith(".html"):
                webbrowser.open(Path(path).resolve().as_uri())
                return

    # ---- worker 執行緒（只透過 queue 溝通，不直接碰 UI）----
    def _run_worker(self, cfg: Config):
        try:
            summary = self.runner.run()
            paths = generate_reports(summary, cfg.output_dir, cfg.formats)
            self.queue.put(("done", summary, paths))
        except Exception as exc:
            self.queue.put(("error", str(exc)))

    def _on_test_done_worker(self, result, i, total):
        self.queue.put(("progress", result, i, total))

    # ---- UI 執行緒：定期取出 queue 更新畫面 ----
    def _drain_queue(self):
        try:
            while True:
                item = self.queue.get_nowait()
                kind = item[0]
                if kind == "progress":
                    _, result, i, total = item
                    self.progress.configure(maximum=total, value=i)
                    self.lbl_progress.configure(text=f"{i}/{total}")
                    line = (f"[{result.status.value:<5}] {result.test_id:<12} "
                            f"({result.duration_s:.2f}s) {result.name}\n")
                    self._append_log(line, result.status.value)
                    if result.status in (ResultStatus.FAIL, ResultStatus.ERROR) \
                            and result.message:
                        first = result.message.splitlines()[0]
                        self._append_log(f"        {first}\n", result.status.value)
                elif kind == "done":
                    _, summary, paths = item
                    self.report_paths = paths
                    counts = summary.counts
                    self._append_log(
                        f"\n完成：共 {summary.total} 項｜通過 {counts['PASS']}｜"
                        f"失敗 {counts['FAIL']}｜警告 {counts['WARN']}｜"
                        f"略過 {counts['SKIP']}｜錯誤 {counts['ERROR']}\n", "INFO")
                    for path in paths:
                        self._append_log(f"報告: {path}\n", "INFO")
                    self.btn_run.configure(state="normal")
                    self.btn_stop.configure(state="disabled")
                    self.btn_report.configure(state="normal")
                elif kind == "error":
                    self._append_log(f"\n執行失敗: {item[1]}\n", "ERROR")
                    self.btn_run.configure(state="normal")
                    self.btn_stop.configure(state="disabled")
        except queue.Empty:
            pass
        self.root.after(100, self._drain_queue)

    # ---- log 工具 ----
    def _append_log(self, text: str, tag: str | None = None):
        self.log.configure(state="normal")
        self.log.insert("end", text, tag)
        self.log.see("end")
        self.log.configure(state="disabled")

    def _clear_log(self):
        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        self.log.configure(state="disabled")


def run_gui():
    root = tk.Tk()
    try:
        ttk.Style().theme_use("vista")  # Windows 原生外觀
    except tk.TclError:
        pass
    App(root)
    root.mainloop()
