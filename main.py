# -*- coding: utf-8 -*-
"""行测·言语理解与表达 —— 逻辑填空 刷题悬浮窗（极简轻量版）。

特性：
    * 无边框、常驻置顶，透明背景 + 圆角卡片
    * 紧凑小巧、弱配色、自适应高度
    * 每次一题，做完一题校验一题，即时给出对错与解析
    * 联网下载 ERRRC/xingcezhenti 真题库（言语理解·逻辑填空），本地缓存后离线可用

依赖：仅 Python 标准库 tkinter / urllib。
运行：pythonw main.py  或  双击 run.bat
"""
import math
import os
import threading
import tkinter as tk
from tkinter import font as tkfont

import bank
from questions import QUESTIONS

# ---------------------------- 配色（弱化、柔和） ----------------------------
KEY = "#ff00ff"          # 透明色键（会被系统抠掉）
CARD = "#262a3a"         # 主卡片
CARD_2 = "#2f3448"       # 次级卡片 / 选项
HOVER = "#3c4260"
TEXT = "#e9ebf2"
SUB = "#a7aec4"
ACCENT = "#5b7bd5"
CORRECT = "#4caf82"
WRONG = "#d96a6a"
DIS_BG = "#31364a"
DIS_FG = "#7d8498"

# ---------------------------- 尺寸（紧凑） ----------------------------
WIN_W = 380
RADIUS = 16
PAD = 14

FONT = "Microsoft YaHei UI"


def _f(size, bold=False):
    return (FONT, size, "bold" if bold else "normal")


def round_rect(cv, x1, y1, x2, y2, r, tags, **kw):
    kw["tags"] = tags
    return [
        cv.create_rectangle(x1 + r, y1, x2 - r, y2, **kw),
        cv.create_rectangle(x1, y1 + r, x2, y2 - r, **kw),
        cv.create_oval(x1, y1, x1 + 2 * r, y1 + 2 * r, **kw),
        cv.create_oval(x2 - 2 * r, y1, x2, y1 + 2 * r, **kw),
        cv.create_oval(x1, y2 - 2 * r, x1 + 2 * r, y2, **kw),
        cv.create_oval(x2 - 2 * r, y2 - 2 * r, x2, y2, **kw),
    ]


class App:
    def __init__(self):
        self.base_dir = os.path.dirname(os.path.abspath(__file__))
        self.bank_dir = os.path.join(self.base_dir, "bank")
        self.cache_file = os.path.join(self.base_dir, "bank.json")

        self.root = tk.Tk()
        self.root.title("逻辑填空")
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        try:
            self.root.attributes("-transparentcolor", KEY)
        except tk.TclError:
            pass
        self.root.configure(bg=KEY)

        self.canvas = tk.Canvas(self.root, width=WIN_W, height=560,
                                bg=KEY, highlightthickness=0, bd=0)
        self.canvas.pack(fill="both", expand=True)

        self.f_stem = tkfont.Font(family=FONT, size=12)
        self.f_expl = tkfont.Font(family=FONT, size=10)
        self.stem_wrap = WIN_W - 2 * PAD - 24
        self.expl_wrap = WIN_W - 2 * PAD - 24
        self.stem_lh = self.f_stem.metrics("linespace")
        self.expl_lh = self.f_expl.metrics("linespace")
        self.result_lh = 20

        self.idx = 0
        self.correct = 0
        self.selected = None
        self.checked = False
        self._updating = False
        self.questions = self._init_questions()

        self._place_window()
        self._build_header()
        self._build_body()
        self._load_question()

    def _init_questions(self):
        qs = bank.load_bank_questions(self.cache_file)
        if qs:
            return qs
        return list(QUESTIONS)

    # ---------------------------- 窗口 ----------------------------
    def _place_window(self):
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        x = max(sw - WIN_W - 28, 0)
        y = min(28, max(sh - 620, 0))
        self.root.geometry(f"{WIN_W}x560+{x}+{y}")

    def _apply_height(self, new_h):
        sh = self.root.winfo_screenheight()
        h = max(400, min(new_h, sh - 60))
        x = self.root.winfo_x()
        y = self.root.winfo_y()
        self.root.geometry(f"{WIN_W}x{h}+{x}+{y}")

    # ---------------------------- 头部 ----------------------------
    def _build_header(self):
        header = tk.Frame(self.canvas, bg=CARD, bd=0)
        self.canvas.create_window(PAD, 4, anchor="nw", window=header,
                                  width=WIN_W - 2 * PAD, height=30)

        title = tk.Label(header, text="逻辑填空", font=_f(11, True),
                         bg=CARD, fg=TEXT)
        title.pack(side="left", padx=(2, 0))

        close = tk.Label(header, text="✕", font=_f(12), bg=CARD, fg=SUB,
                         cursor="hand2")
        close.pack(side="right", padx=(0, 2))
        close.bind("<Button-1>", lambda e: self.root.destroy())
        close.bind("<Enter>", lambda e: close.config(fg=WRONG))
        close.bind("<Leave>", lambda e: close.config(fg=SUB))

        self.update_lbl = tk.Label(header, text="↻ 更新", font=_f(9),
                                   bg=CARD, fg=SUB, cursor="hand2")
        self.update_lbl.pack(side="right", padx=(0, 8))
        self.update_lbl.bind("<Button-1>", lambda e: self._update_bank())
        self.update_lbl.bind("<Enter>", lambda e: self.update_lbl.config(fg=ACCENT))
        self.update_lbl.bind("<Leave>", lambda e: self._restore_update_label())

        for w in (header, title):
            w.bind("<Button-1>", self._drag_start)
            w.bind("<B1-Motion>", self._drag_move)

    def _restore_update_label(self):
        if not self._updating:
            self.update_lbl.config(text="↻ 更新", fg=SUB)

    def _drag_start(self, e):
        self._dx = e.x_root - self.root.winfo_x()
        self._dy = e.y_root - self.root.winfo_y()

    def _drag_move(self, e):
        self.root.geometry(f"+{e.x_root - self._dx}+{e.y_root - self._dy}")

    # ---------------------------- 主体 ----------------------------
    def _build_body(self):
        self.progress_lbl = tk.Label(self.canvas, text="", font=_f(9),
                                     bg=CARD, fg=SUB, anchor="w")
        self.progress_id = self.canvas.create_window(PAD, 40, anchor="nw",
                                                     window=self.progress_lbl)

        self.stem_lbl = tk.Label(self.canvas, text="", font=_f(12), bg=CARD_2,
                                 fg=TEXT, justify="left", anchor="nw",
                                 wraplength=self.stem_wrap)
        self.stem_id = self.canvas.create_window(PAD + 12, 76, anchor="nw",
                                                 window=self.stem_lbl)

        self.option_btns = []
        self.opt_ids = []
        for i in range(4):
            b = tk.Button(self.canvas, text="", font=_f(11), bg=CARD_2, fg=TEXT,
                          activebackground=HOVER, activeforeground=TEXT,
                          relief="flat", bd=0, cursor="hand2", justify="left",
                          anchor="w", padx=12,
                          command=lambda i=i: self._select(i))
            wid = self.canvas.create_window(PAD, 220, anchor="nw", window=b,
                                            width=WIN_W - 2 * PAD, height=44)
            self.option_btns.append(b)
            self.opt_ids.append(wid)

        self.result_lbl = tk.Label(self.canvas, text="", font=_f(11, True),
                                   bg=CARD_2, fg=CORRECT, justify="left",
                                   anchor="w", wraplength=self.expl_wrap)
        self.expl_lbl = tk.Label(self.canvas, text="", font=_f(10), bg=CARD_2,
                                 fg=TEXT, justify="left", anchor="nw",
                                 wraplength=self.expl_wrap)
        self.expl_id = self.canvas.create_window(PAD + 12, 360, anchor="nw",
                                                 window=self.result_lbl)
        self.expl_id2 = self.canvas.create_window(PAD + 12, 386, anchor="nw",
                                                  window=self.expl_lbl)
        self.canvas.itemconfigure(self.expl_id, state="hidden")
        self.canvas.itemconfigure(self.expl_id2, state="hidden")

        btn_w = (WIN_W - 2 * PAD - 10) // 2
        self.check_btn = tk.Button(self.canvas, text="校验答案", font=_f(12, True),
                                   bg=DIS_BG, fg=DIS_FG, activebackground=ACCENT,
                                   activeforeground="white", relief="flat", bd=0,
                                   cursor="hand2", state="disabled",
                                   command=self._check)
        self.check_id = self.canvas.create_window(PAD, 470, anchor="nw",
                                                  window=self.check_btn,
                                                  width=btn_w, height=40)

        self.next_btn = tk.Button(self.canvas, text="下一题", font=_f(12, True),
                                  bg=DIS_BG, fg=DIS_FG, activebackground=ACCENT,
                                  activeforeground="white", relief="flat", bd=0,
                                  cursor="hand2", state="disabled",
                                  command=self._next)
        self.next_id = self.canvas.create_window(PAD + btn_w + 10, 470, anchor="nw",
                                                 window=self.next_btn,
                                                 width=btn_w, height=40)

    @staticmethod
    def _lines(text, f, wrap):
        if not text:
            return 1
        n = 0
        for seg in str(text).split("\n"):
            w = f.measure(seg)
            n += 1 if w <= wrap else math.ceil(w / wrap)
        return max(1, n)

    def _relayout(self):
        """根据题干/解析长度动态排布并调整窗口高度。"""
        y = 40
        self.canvas.coords(self.progress_id, PAD, y)
        y += 18 + 6

        stem_lines = self._lines(self.stem_lbl.cget("text"), self.f_stem,
                                 self.stem_wrap)
        stem_h = max(48, stem_lines * self.stem_lh + 24)
        self.canvas.delete("stem")
        round_rect(self.canvas, PAD, y, WIN_W - PAD, y + stem_h, 12, tags="stem",
                   fill=CARD_2, outline="")
        self.canvas.coords(self.stem_id, PAD + 12, y + 12)
        y += stem_h + 8

        for i in range(4):
            self.canvas.coords(self.opt_ids[i], PAD, y + i * 52)
        y += 4 * 44 + 3 * 8 + 8

        self.canvas.delete("expl")
        if self.checked:
            expl_lines = self._lines(self.expl_lbl.cget("text"), self.f_expl,
                                     self.expl_wrap)
            expl_h = 12 + self.result_lh + 6 + expl_lines * self.expl_lh + 12
            round_rect(self.canvas, PAD, y, WIN_W - PAD, y + expl_h, 12,
                       tags="expl", fill=CARD_2, outline="")
            self.canvas.coords(self.expl_id, PAD + 12, y + 12)
            self.canvas.coords(self.expl_id2, PAD + 12, y + 12 + self.result_lh + 6)
            self.canvas.itemconfigure(self.expl_id, state="normal")
            self.canvas.itemconfigure(self.expl_id2, state="normal")
            y += expl_h + 8
        else:
            self.canvas.itemconfigure(self.expl_id, state="hidden")
            self.canvas.itemconfigure(self.expl_id2, state="hidden")

        btn_w = (WIN_W - 2 * PAD - 10) // 2
        self.canvas.coords(self.check_id, PAD, y)
        self.canvas.coords(self.next_id, PAD + btn_w + 10, y)
        y += 40 + 12

        self.canvas.delete("card")
        round_rect(self.canvas, 1, 1, WIN_W - 1, y - 1, RADIUS, tags="card",
                   fill=CARD, outline="")
        self._apply_height(y)

    # ---------------------------- 题目逻辑 ----------------------------
    def _load_question(self):
        q = self.questions[self.idx]
        self.selected = None
        self.checked = False
        n = len(self.questions)
        self.progress_lbl.config(text=f"第 {self.idx + 1}/{n} 题 · 对 {self.correct}")
        self.stem_lbl.config(text=q["stem"])

        for i, b in enumerate(self.option_btns):
            b.config(text=f"{chr(65 + i)}.  {q['options'][i]}", state="normal",
                     bg=CARD_2, fg=TEXT, activebackground=HOVER,
                     activeforeground=TEXT)

        self.canvas.delete("expl")
        self.canvas.itemconfigure(self.expl_id, state="hidden")
        self.canvas.itemconfigure(self.expl_id2, state="hidden")
        self._set_disabled(self.check_btn)
        self._set_disabled(self.next_btn)
        self.next_btn.config(text="下一题")
        self._relayout()

    def _select(self, i):
        if self.checked:
            return
        self.selected = i
        for j, b in enumerate(self.option_btns):
            if j == i:
                b.config(bg=ACCENT, fg="white")
            else:
                b.config(bg=CARD_2, fg=TEXT)
        self.check_btn.config(state="normal", bg=ACCENT, fg="white")

    def _check(self):
        if self.selected is None or self.checked:
            return
        q = self.questions[self.idx]
        self.checked = True
        ans = q["answer"]
        ok = (self.selected == ans)
        if ok:
            self.correct += 1
        n = len(self.questions)
        self.progress_lbl.config(text=f"第 {self.idx + 1}/{n} 题 · 对 {self.correct}")

        for i, b in enumerate(self.option_btns):
            b.config(state="disabled")
            if i == ans:
                b.config(bg=CORRECT, fg="#0d241a", disabledforeground="#0d241a")
            elif i == self.selected:
                b.config(bg=WRONG, fg="#2b0e0e", disabledforeground="#2b0e0e")
            else:
                b.config(bg=CARD_2, fg=DIS_FG, disabledforeground=DIS_FG)

        if ok:
            self.result_lbl.config(text="✓ 回答正确", fg=CORRECT)
        else:
            self.result_lbl.config(
                text=f"✗ 回答错误 · 正确答案：{chr(65 + ans)}", fg=WRONG)
        self.expl_lbl.config(text="解析：" + (q.get("explanation") or "暂无解析"))

        self._set_disabled(self.check_btn)
        last = (self.idx == n - 1)
        self.next_btn.config(state="normal", bg=ACCENT, fg="white",
                             text="重新开始" if last else "下一题")
        self._relayout()

    def _next(self):
        if not self.checked:
            return
        if self.idx >= len(self.questions) - 1:
            self.idx = 0
            self.correct = 0
        else:
            self.idx += 1
        self._load_question()

    # ---------------------------- 联网更新 ----------------------------
    def _update_bank(self):
        if self._updating:
            return
        self._updating = True
        self.update_lbl.config(text="下载中…", fg=ACCENT)
        threading.Thread(target=self._download_worker, daemon=True).start()

    def _download_worker(self):
        try:
            qs, ok, total = bank.update_bank(
                self.bank_dir, self.cache_file,
                progress_cb=lambda i, t, n, o: self.root.after(
                    0, self._on_progress, i, t))
            self.root.after(0, self._on_update_done, qs, ok, total)
        except Exception as e:
            self.root.after(0, self._on_update_error, str(e))

    def _on_progress(self, i, total):
        self.update_lbl.config(text=f"{i}/{total}", fg=ACCENT)

    def _on_update_done(self, qs, ok, total):
        self._updating = False
        if qs:
            self.questions = qs
            self.idx = 0
            self.correct = 0
            self.update_lbl.config(text=f"✓ {len(qs)}", fg=CORRECT)
            self._load_question()
        else:
            self.update_lbl.config(text="无题", fg=WRONG)
        self.root.after(3000, self._restore_update_label)

    def _on_update_error(self, msg):
        self._updating = False
        self.update_lbl.config(text="失败", fg=WRONG)
        self.root.after(3000, self._restore_update_label)

    @staticmethod
    def _set_disabled(btn):
        btn.config(state="disabled", bg=DIS_BG, fg=DIS_FG)

    def run(self):
        self.root.mainloop()


def main():
    app = App()
    app.run()


if __name__ == "__main__":
    main()

