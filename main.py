# -*- coding: utf-8 -*-
"""行测·言语理解与表达 —— 逻辑填空 刷题悬浮窗（极简轻量版）。

特性：
    * 无边框、常驻置顶，透明背景 + 圆角卡片
    * 紧凑小巧、弱配色、自适应高度
    * 每次一题，做完一题校验一题，即时给出对错与解析
    * 伪随机抽题，支持 5 / 10 / 15 / 20 / 全部 自定义题量
    * 错题本：做错的题自动收录，可查看详情、清空、一键重做
    * 联网下载 ERRRC/xingcezhenti 真题库（言语理解·逻辑填空），本地缓存后离线可用

依赖：仅 Python 标准库 tkinter / urllib / json / random。
运行：pythonw main.py  或  双击 run.bat
"""
import math
import os
import random
import sys
import tempfile
import threading
import tkinter as tk
import webbrowser
from tkinter import font as tkfont
from tkinter import messagebox

import bank
import version
import wrongbook
from bank import is_guokao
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
COUNTS = (5, 10, 15, 20)
QTYPES = ("逻辑填空", "公安专业")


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


def _data_dir():
    """数据目录：打包后写到用户目录（避免 Program Files 无写权限），开发时用脚本目录。"""
    if getattr(sys, "frozen", False):
        base = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")),
                            "LogicFillPractice")
    else:
        base = os.path.dirname(os.path.abspath(__file__))
    os.makedirs(base, exist_ok=True)
    return base


class App:
    def __init__(self):
        self.base_dir = _data_dir()
        self.bank_dir = os.path.join(self.base_dir, "bank")
        self.cache_file = os.path.join(self.base_dir, "bank.json")
        self.wrong_file = os.path.join(self.base_dir, "wrong_book.json")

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

        self.wrong_book = wrongbook.load(self.wrong_file)
        self.count = 10
        self.scope = "全部"
        self.qtype = "逻辑填空"
        self.session = []
        self.reviewing_wrong = False
        self._wrong_win = None
        self._checking_update = False

        self.idx = 0
        self.correct = 0
        self.selected = None
        self.checked = False
        self._updating = False
        self.questions = self._init_questions()

        self._place_window()
        self._build_header()
        self._build_body()
        self._start_session()
        self.root.after(1200, self._auto_check_update)

    def _init_questions(self):
        qs = bank.load_bank_questions(self.cache_file)
        if qs:
            return qs
        return list(QUESTIONS)

    def _start_session(self, review_wrong=False):
        """打乱题目后开启新一轮：按范围/题型过滤并按题量截取（错题重做则用全部错题）。"""
        if review_wrong:
            self.reviewing_wrong = True
            pool = list(self.wrong_book)
        else:
            self.reviewing_wrong = False
            pool = self._current_pool()
        random.shuffle(pool)
        if not review_wrong and self.count is not None:
            pool = pool[:min(self.count, len(pool))]
        self.session = pool
        self.idx = 0
        self.correct = 0
        self._update_count_buttons()
        if not self.session:
            if self.qtype == "公安专业":
                self.stem_lbl.config(
                    text="公安专业题库暂未收录\n\n当前数据源仅含行测真题，\n暂无公安专业知识题库。")
                self.progress_lbl.config(text="暂无题目")
            elif self.scope != "全部":
                self.stem_lbl.config(
                    text=f"「{self.scope}」暂无题目\n\n该范围内没有可练习的题目，\n"
                         "可切换其它范围，或点击右上角「↻ 更新」。")
                self.progress_lbl.config(text="暂无题目")
            else:
                self.stem_lbl.config(text="暂无题目，请点击右上角「↻ 更新」获取题库")
                self.progress_lbl.config(text="暂无题目")
            for b in self.option_btns:
                b.config(text="", state="disabled", bg=CARD_2, fg=DIS_FG)
            self._set_disabled(self.check_btn)
            self._set_disabled(self.next_btn)
            self.next_btn.config(text="下一题")
            self.canvas.itemconfigure(self.expl_id, state="hidden")
            self.canvas.itemconfigure(self.expl_id2, state="hidden")
            self._relayout()
            return
        self._load_question()

    def _current_pool(self):
        """按当前「范围 + 题型」过滤题目池。"""
        if self.qtype == "公安专业":
            return []
        scope = self.scope
        if scope == "全部":
            return list(self.questions)
        if scope == "国考":
            return [q for q in self.questions if is_guokao(q.get("region", ""))]
        if scope == "各省市":
            return [q for q in self.questions
                    if (q.get("region", "") and not is_guokao(q.get("region", "")))]
        return [q for q in self.questions if q.get("region", "") == scope]

    def _province_list(self):
        """题库中出现过的省考地区（去重、排序）。"""
        regions = set()
        for q in self.questions:
            r = (q.get("region") or "").strip()
            if r and not is_guokao(r):
                regions.add(r)
        return sorted(regions)

    def _refresh_scope_menu(self):
        menu = self.scope_menu
        menu.delete(0, "end")
        menu.add_radiobutton(label="全部", variable=self.scope_var, value="全部",
                             command=lambda: self._on_scope_change("全部"),
                             selectcolor=CARD_2)
        menu.add_radiobutton(label="国考", variable=self.scope_var, value="国考",
                             command=lambda: self._on_scope_change("国考"),
                             selectcolor=CARD_2)
        menu.add_radiobutton(label="各省市", variable=self.scope_var,
                             value="各省市",
                             command=lambda: self._on_scope_change("各省市"),
                             selectcolor=CARD_2)
        provinces = self._province_list()
        if provinces:
            menu.add_separator()
            for p in provinces:
                menu.add_radiobutton(label=p, variable=self.scope_var, value=p,
                                     command=lambda v=p: self._on_scope_change(v),
                                     selectcolor=CARD_2)

    def _on_scope_change(self, val):
        self.scope = val
        self._start_session(review_wrong=False)

    def _on_qtype_change(self, val):
        self.qtype = val
        self._start_session(review_wrong=False)

    def _set_count(self, val):
        self.count = val
        self._start_session(review_wrong=False)

    def _update_count_buttons(self):
        for val, b in self.count_btns.items():
            if val == self.count:
                b.config(bg=ACCENT, fg="white")
            else:
                b.config(bg=CARD_2, fg=SUB)

    def _update_wrong_lbl(self):
        self.wrong_lbl.config(text=f"错题{len(self.wrong_book)}")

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

        self.gear = tk.Label(header, text="⚙", font=_f(11), bg=CARD, fg=SUB,
                             cursor="hand2")
        self.gear.pack(side="right", padx=(0, 8))
        self.gear.bind("<Button-1>", lambda e: self._open_settings())
        self.gear.bind("<Enter>", lambda e: self.gear.config(fg=ACCENT))
        self.gear.bind("<Leave>", lambda e: self.gear.config(fg=SUB))

        self.update_lbl = tk.Label(header, text="↻ 更新", font=_f(9),
                                   bg=CARD, fg=SUB, cursor="hand2")
        self.update_lbl.pack(side="right", padx=(0, 8))
        self.update_lbl.bind("<Button-1>", lambda e: self._update_bank())
        self.update_lbl.bind("<Enter>", lambda e: self.update_lbl.config(fg=ACCENT))
        self.update_lbl.bind("<Leave>", lambda e: self._restore_update_label())

        self.wrong_lbl = tk.Label(header, text="", font=_f(9),
                                  bg=CARD, fg=SUB, cursor="hand2")
        self.wrong_lbl.pack(side="right", padx=(0, 8))
        self.wrong_lbl.bind("<Button-1>", lambda e: self._open_wrong_book())
        self.wrong_lbl.bind("<Enter>", lambda e: self.wrong_lbl.config(fg=ACCENT))
        self.wrong_lbl.bind("<Leave>", lambda e: self.wrong_lbl.config(fg=SUB))

        for w in (header, title):
            w.bind("<Button-1>", self._drag_start)
            w.bind("<B1-Motion>", self._drag_move)

        self._update_wrong_lbl()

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
        # ---- 题库范围 / 题型 选择 ----
        self.scope_lbl = tk.Label(self.canvas, text="范围", font=_f(9),
                                  bg=CARD, fg=SUB, anchor="w")
        self.canvas.create_window(PAD, 36, anchor="nw", window=self.scope_lbl)

        self.scope_var = tk.StringVar(value="全部")
        self.scope_btn = tk.Menubutton(self.canvas, textvariable=self.scope_var,
                                       font=_f(9), bg=CARD_2, fg=TEXT,
                                       activebackground=HOVER, activeforeground=TEXT,
                                       relief="flat", bd=0, cursor="hand2",
                                       padx=6, pady=0)
        self.scope_menu = tk.Menu(self.scope_btn, tearoff=0, bg=CARD_2, fg=TEXT,
                                  activebackground=ACCENT, activeforeground="white",
                                  font=_f(9), bd=0,
                                  postcommand=self._refresh_scope_menu)
        self.scope_btn.config(menu=self.scope_menu)
        self.canvas.create_window(PAD + 34, 36, anchor="nw", window=self.scope_btn,
                                  width=96, height=22)

        self.qtype_lbl = tk.Label(self.canvas, text="题型", font=_f(9),
                                  bg=CARD, fg=SUB, anchor="w")
        self.canvas.create_window(PAD + 150, 36, anchor="nw", window=self.qtype_lbl)

        self.qtype_var = tk.StringVar(value="逻辑填空")
        self.qtype_btn = tk.Menubutton(self.canvas, textvariable=self.qtype_var,
                                       font=_f(9), bg=CARD_2, fg=TEXT,
                                       activebackground=HOVER, activeforeground=TEXT,
                                       relief="flat", bd=0, cursor="hand2",
                                       padx=6, pady=0)
        self.qtype_menu = tk.Menu(self.qtype_btn, tearoff=0, bg=CARD_2, fg=TEXT,
                                  activebackground=ACCENT, activeforeground="white",
                                  font=_f(9), bd=0)
        for t in QTYPES:
            self.qtype_menu.add_radiobutton(label=t, variable=self.qtype_var,
                                            value=t,
                                            command=lambda v=t: self._on_qtype_change(v),
                                            selectcolor=CARD_2)
        self.qtype_btn.config(menu=self.qtype_menu)
        self.canvas.create_window(PAD + 184, 36, anchor="nw", window=self.qtype_btn,
                                  width=104, height=22)

        # ---- 题量选择 ----
        self.count_lbl = tk.Label(self.canvas, text="题量", font=_f(9),
                                  bg=CARD, fg=SUB, anchor="w")
        self.count_lbl_id = self.canvas.create_window(PAD, 64, anchor="nw",
                                                      window=self.count_lbl)

        self.count_btns = {}
        x = PAD + 34
        for label, val in (("5", 5), ("10", 10), ("15", 15), ("20", 20),
                           ("全部", None)):
            b = tk.Button(self.canvas, text=label, font=_f(9), bg=CARD_2, fg=SUB,
                          activebackground=HOVER, activeforeground=TEXT,
                          relief="flat", bd=0, cursor="hand2",
                          command=lambda v=val: self._set_count(v))
            self.canvas.create_window(x, 64, anchor="nw", window=b,
                                      width=46, height=22)
            self.count_btns[val] = b
            x += 52

        self.progress_lbl = tk.Label(self.canvas, text="", font=_f(9),
                                     bg=CARD, fg=SUB, anchor="w")
        self.progress_id = self.canvas.create_window(PAD, 92, anchor="nw",
                                                     window=self.progress_lbl)

        self.stem_lbl = tk.Label(self.canvas, text="", font=_f(12), bg=CARD_2,
                                 fg=TEXT, justify="left", anchor="nw",
                                 wraplength=self.stem_wrap)
        self.stem_id = self.canvas.create_window(PAD + 12, 116, anchor="nw",
                                                 window=self.stem_lbl)

        self.option_btns = []
        self.opt_ids = []
        for i in range(4):
            b = tk.Button(self.canvas, text="", font=_f(11), bg=CARD_2, fg=TEXT,
                          activebackground=HOVER, activeforeground=TEXT,
                          relief="flat", bd=0, cursor="hand2", justify="left",
                          anchor="w", padx=12,
                          command=lambda i=i: self._select(i))
            wid = self.canvas.create_window(PAD, 240, anchor="nw", window=b,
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
        y = 92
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
        q = self.session[self.idx]
        self.selected = None
        self.checked = False
        n = len(self.session)
        head = f"第 {self.idx + 1}/{n} 题 · 对 {self.correct}"
        if self.reviewing_wrong:
            head = f"错题重做 {self.idx + 1}/{n} · 对 {self.correct}"
        self.progress_lbl.config(text=head)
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
        q = self.session[self.idx]
        self.checked = True
        ans = q["answer"]
        ok = (self.selected == ans)
        if ok:
            self.correct += 1
            if self.reviewing_wrong:
                self._remove_wrong(q)
        else:
            self._add_wrong(q)
        n = len(self.session)
        head = f"第 {self.idx + 1}/{n} 题 · 对 {self.correct}"
        if self.reviewing_wrong:
            head = f"错题重做 {self.idx + 1}/{n} · 对 {self.correct}"
        self.progress_lbl.config(text=head)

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
        if self.idx >= len(self.session) - 1:
            self._start_session(review_wrong=self.reviewing_wrong)
        else:
            self.idx += 1
            self._load_question()

    # ---------------------------- 错题本 ----------------------------
    def _add_wrong(self, q):
        new = wrongbook.add(self.wrong_book, q)
        if new is not self.wrong_book:
            self.wrong_book = new
            wrongbook.save(self.wrong_file, self.wrong_book)
        self._update_wrong_lbl()

    def _remove_wrong(self, q):
        self.wrong_book = wrongbook.remove(self.wrong_book, q.get("stem"))
        wrongbook.save(self.wrong_file, self.wrong_book)
        self._update_wrong_lbl()

    def _open_wrong_book(self):
        if self._wrong_win is not None:
            try:
                if self._wrong_win.winfo_exists():
                    self._wrong_win.lift()
                    self._refresh_wrong_list()
                    return
            except tk.TclError:
                pass
            self._wrong_win = None

        win = tk.Toplevel(self.root)
        win.title("错题本")
        win.attributes("-topmost", True)
        win.configure(bg=CARD)
        w, h = 520, 560
        x = self.root.winfo_x() - w - 16
        if x < 0:
            x = self.root.winfo_x() + WIN_W + 16
        win.geometry(f"{w}x{h}+{x}+{self.root.winfo_y()}")

        tk.Label(win, text="错题本", font=_f(13, True), bg=CARD, fg=TEXT).pack(
            anchor="w", padx=16, pady=(14, 4))
        self._wrong_info = tk.Label(win, text="", font=_f(10), bg=CARD, fg=SUB,
                                    anchor="w")
        self._wrong_info.pack(anchor="w", padx=16)

        list_frame = tk.Frame(win, bg=CARD)
        list_frame.pack(fill="both", expand=True, padx=16, pady=8)
        scroll = tk.Scrollbar(list_frame)
        scroll.pack(side="right", fill="y")
        self._wrong_list = tk.Listbox(
            list_frame, bg=CARD_2, fg=TEXT, font=_f(10), selectbackground=ACCENT,
            selectforeground="white", activestyle="none", bd=0, highlightthickness=0,
            relief="flat", yscrollcommand=scroll.set)
        self._wrong_list.pack(side="left", fill="both", expand=True)
        scroll.config(command=self._wrong_list.yview)

        self._wrong_detail = tk.Text(
            win, height=11, bg=CARD_2, fg=TEXT, font=_f(10), wrap="word", bd=0,
            highlightthickness=0, relief="flat", state="disabled", padx=12, pady=10)
        self._wrong_detail.pack(fill="x", padx=16, pady=(0, 8))

        btns = tk.Frame(win, bg=CARD)
        btns.pack(fill="x", padx=16, pady=(0, 14))
        redo = tk.Button(btns, text="重做错题", font=_f(11, True), bg=ACCENT,
                         fg="white", activebackground=HOVER, activeforeground="white",
                         relief="flat", bd=0, cursor="hand2", command=self._redo_wrong)
        redo.pack(side="left", ipadx=12, ipady=4)
        clear = tk.Button(btns, text="清空错题本", font=_f(11), bg=CARD_2, fg=TEXT,
                          activebackground=HOVER, activeforeground=TEXT, relief="flat",
                          bd=0, cursor="hand2", command=self._clear_wrong)
        clear.pack(side="left", padx=(8, 0), ipadx=12, ipady=4)
        close = tk.Button(btns, text="关闭", font=_f(11), bg=CARD_2, fg=TEXT,
                          activebackground=HOVER, activeforeground=TEXT, relief="flat",
                          bd=0, cursor="hand2", command=self._close_wrong_win)
        close.pack(side="right", ipadx=12, ipady=4)

        self._wrong_win = win
        self._wrong_list.bind("<<ListboxSelect>>", self._show_wrong_detail)
        win.protocol("WM_DELETE_WINDOW", self._close_wrong_win)
        self._refresh_wrong_list()

    def _close_wrong_win(self):
        if self._wrong_win is not None:
            try:
                self._wrong_win.destroy()
            except tk.TclError:
                pass
            self._wrong_win = None

    def _refresh_wrong_list(self):
        if self._wrong_win is None:
            return
        lb = self._wrong_list
        lb.delete(0, "end")
        for i, q in enumerate(self.wrong_book):
            stem = q.get("stem", "").replace("\n", " ")
            stem = stem[:24] + "…" if len(stem) > 24 else stem
            ans = chr(65 + int(q.get("answer", 0)))
            lb.insert("end", f"{i + 1}. {stem}  【{ans}】")
        self._wrong_info.config(text=f"共 {len(self.wrong_book)} 道错题")
        self._wrong_detail.config(state="normal")
        self._wrong_detail.delete("1.0", "end")
        self._wrong_detail.insert("1.0", "点击左侧题目查看详情")
        self._wrong_detail.config(state="disabled")

    def _show_wrong_detail(self, _evt):
        sel = self._wrong_list.curselection()
        if not sel:
            return
        q = self.wrong_book[sel[0]]
        lines = [q.get("stem", "")]
        for i, opt in enumerate(q.get("options", [])):
            lines.append(f"{chr(65 + i)}. {opt}")
        ans = chr(65 + int(q.get("answer", 0)))
        lines += ["", f"正确答案：{ans}", "解析：" + (q.get("explanation") or "暂无解析")]
        self._wrong_detail.config(state="normal")
        self._wrong_detail.delete("1.0", "end")
        self._wrong_detail.insert("1.0", "\n".join(lines))
        self._wrong_detail.config(state="disabled")

    def _redo_wrong(self):
        if not self.wrong_book:
            messagebox.showinfo("错题本", "错题本是空的，暂无错题可重做。",
                                parent=self._wrong_win)
            return
        self._close_wrong_win()
        self._start_session(review_wrong=True)

    def _clear_wrong(self):
        if not self.wrong_book:
            return
        if messagebox.askyesno("清空错题本",
                               f"确定清空 {len(self.wrong_book)} 道错题吗？",
                               parent=self._wrong_win):
            self.wrong_book = []
            wrongbook.save(self.wrong_file, self.wrong_book)
            self._update_wrong_lbl()
            if self._wrong_win is not None:
                self._refresh_wrong_list()

    # ---------------------------- 程序更新 ----------------------------
    def _auto_check_update(self):
        self._check_update(silent=True)

    def _open_settings(self):
        menu = tk.Menu(self.root, tearoff=0)
        menu.add_command(label="检查更新",
                         command=lambda: self._check_update(silent=False))
        menu.add_command(label="关于", command=self._show_about)
        menu.add_separator()
        menu.add_command(label="退出", command=self.root.destroy)
        try:
            x = self.gear.winfo_rootx()
            y = self.gear.winfo_rooty() + self.gear.winfo_height()
            menu.tk_popup(x, y)
        finally:
            menu.grab_release()

    def _show_about(self):
        messagebox.showinfo(
            "关于",
            f"{version.APP_NAME} v{version.APP_VERSION}\n\n"
            "行测 · 言语理解与表达 —— 逻辑填空 刷题悬浮窗\n\n"
            f"项目主页：{version.repo_url()}\n"
            "题库来源：ERRRC/xingcezhenti（仅个人学习使用）")

    def _check_update(self, silent=False):
        if self._checking_update:
            return
        self._checking_update = True
        threading.Thread(target=self._check_update_worker,
                         args=(silent,), daemon=True).start()

    def _check_update_worker(self, silent):
        try:
            rel = version.fetch_latest()
            tag = rel.get("tag_name", "")
            if version.is_newer(version.APP_VERSION, tag):
                self.root.after(0, self._on_update_available, rel)
            else:
                self.root.after(0, self._on_update_none, silent)
        except Exception as e:
            self.root.after(0, self._on_update_error, silent, str(e))

    def _on_update_available(self, rel):
        self._checking_update = False
        tag = rel.get("tag_name", "")
        asset = version.find_exe_asset(rel)
        if asset is None:
            if messagebox.askyesno(
                    "发现新版本",
                    f"发现新版本 {tag}（当前 v{version.APP_VERSION}）。\n"
                    "是否打开下载页面？"):
                webbrowser.open(rel.get("html_url") or version.repo_url())
            return
        if messagebox.askyesno(
                "发现新版本",
                f"发现新版本 {tag}（当前 v{version.APP_VERSION}）。\n"
                "是否立即下载安装包并更新？"):
            self.gear.config(text="下载中…", fg=ACCENT)
            threading.Thread(target=self._download_and_run,
                             args=(asset,), daemon=True).start()

    def _on_update_none(self, silent):
        self._checking_update = False
        if not silent:
            messagebox.showinfo("检查更新",
                                f"当前已是最新版本（v{version.APP_VERSION}）。")

    def _on_update_error(self, silent, msg):
        self._checking_update = False
        self.gear.config(text="⚙", fg=SUB)
        if not silent:
            messagebox.showerror("检查更新", f"检查更新失败：{msg}")

    def _download_and_run(self, asset):
        try:
            name = asset.get("name") or "LogicFillPractice_Setup.exe"
            dest = os.path.join(tempfile.gettempdir(), name)
            version.download(asset["browser_download_url"], dest,
                             progress_cb=lambda d, t: self.root.after(
                                 0, self._on_update_download, d, t))
            self.root.after(0, self._on_update_ready, dest)
        except Exception as e:
            self.root.after(0, self._on_update_error, False, str(e))

    def _on_update_download(self, done, total):
        pct = int(done * 100 / total) if total else 0
        self.gear.config(text=f"{pct}%", fg=ACCENT)

    def _on_update_ready(self, dest):
        self.gear.config(text="⚙", fg=SUB)
        if messagebox.askyesno("更新就绪",
                               "安装包已下载完成，是否立即关闭程序并开始更新？"):
            try:
                os.startfile(dest)
                self.root.destroy()
            except OSError as e:
                messagebox.showerror("更新", f"无法启动安装包：{e}")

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
            self.update_lbl.config(text=f"✓ {len(qs)}", fg=CORRECT)
            self._start_session(review_wrong=False)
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

