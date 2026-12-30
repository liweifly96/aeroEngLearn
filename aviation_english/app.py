"""Tkinter user interface for the aviation English study tool."""

from __future__ import annotations

import queue
import threading
import uuid
from datetime import datetime
from tkinter import messagebox, ttk
import tkinter as tk
from typing import Any

from . import knowledge, storage
from .translation import TranslationLookupError, translate_word


BG = "#F3F6FA"
CARD = "#FFFFFF"
INK = "#172B4D"
MUTED = "#64748B"
ACCENT = "#246BFD"
GREEN = "#16865B"
ORANGE = "#C36B12"
LINE = "#DCE4EF"


def _now() -> str:
    return datetime.now().astimezone().isoformat(timespec="minutes")


def _record_title(record: dict[str, Any]) -> str:
    if record.get("kind") == "word":
        return record.get("english", "")
    abbreviation = record.get("abbreviation", "")
    full_form = record.get("full_form", "")
    return f"{abbreviation} — {full_form}" if full_form else abbreviation


class AviationEnglishApp:
    def __init__(self) -> None:
        self.root = tk.Tk()
        self.root.title("航空英语学习工具")
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        window_width = min(1120, max(640, screen_width - 64))
        window_height = min(780, max(520, screen_height - 128))
        self.root.geometry(f"{window_width}x{window_height}")
        self.root.minsize(min(640, window_width), min(520, window_height))
        self.root.configure(bg=BG)
        self.records: list[dict[str, Any]] = []
        self.translation_queue: queue.Queue[tuple[str, str, str, str]] = queue.Queue()
        self.translation_busy = False
        self.selected_list_id: str | None = None
        self.editing_record_id: str | None = None
        self._configure_style()
        self._build_ui()
        self._reload_records()
        self.root.after(120, self._poll_translation)

    def run(self) -> None:
        self.root.mainloop()

    def _configure_style(self) -> None:
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("TFrame", background=BG)
        style.configure("Card.TFrame", background=CARD)
        style.configure("TLabel", background=BG, foreground=INK, font=("Helvetica Neue", 10))
        style.configure("Card.TLabel", background=CARD, foreground=INK, font=("Helvetica Neue", 10))
        style.configure("Muted.TLabel", background=BG, foreground=MUTED, font=("Helvetica Neue", 9))
        style.configure("CardMuted.TLabel", background=CARD, foreground=MUTED, font=("Helvetica Neue", 9))
        style.configure("Title.TLabel", background=BG, foreground=INK, font=("Helvetica Neue", 22, "bold"))
        style.configure("Section.TLabel", background=CARD, foreground=INK, font=("Helvetica Neue", 13, "bold"))
        style.configure("TButton", font=("Helvetica Neue", 10), padding=(12, 7))
        style.configure("Accent.TButton", background=ACCENT, foreground="#FFFFFF", font=("Helvetica Neue", 10, "bold"))
        style.map("Accent.TButton", background=[("active", "#1458DF"), ("disabled", "#A7B9D9")])
        style.configure("Good.TButton", background=GREEN, foreground="#FFFFFF")
        style.map("Good.TButton", background=[("active", "#0F704A")])
        style.configure("TNotebook", background=BG, borderwidth=0)
        style.configure("TNotebook.Tab", padding=(15, 9), font=("Helvetica Neue", 10))
        style.map("TNotebook.Tab", background=[("selected", CARD)], foreground=[("selected", ACCENT)])
        style.configure("Treeview", background=CARD, fieldbackground=CARD, foreground=INK, rowheight=32, font=("Helvetica Neue", 10))
        style.configure("Treeview.Heading", background="#EDF2F8", foreground=INK, font=("Helvetica Neue", 9, "bold"), padding=7)
        style.map("Treeview", background=[("selected", "#DCE9FF")], foreground=[("selected", INK)])
        style.configure("TCombobox", padding=5)

    def _build_ui(self) -> None:
        header = ttk.Frame(self.root, padding=(28, 22, 28, 10))
        header.pack(fill="x")
        ttk.Label(header, text="航空英语学习工具", style="Title.TLabel").pack(anchor="w")
        ttk.Label(header, text="收集术语 · 复习巩固 · 建立自己的航空英语词库", style="Muted.TLabel").pack(anchor="w", pady=(4, 0))

        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill="both", expand=True, padx=20, pady=(8, 18))
        self.entry_page = ttk.Frame(self.notebook, padding=18)
        self.review_page = ttk.Frame(self.notebook, padding=18)
        self.list_page = ttk.Frame(self.notebook, padding=18)
        self.notebook.add(self.entry_page, text="录入词条")
        self.notebook.add(self.review_page, text="逐条复习")
        self.notebook.add(self.list_page, text="记录列表")
        self._build_entry_page()
        self._build_review_page()
        self._build_list_page()

    def _build_entry_page(self) -> None:
        intro = ttk.Frame(self.entry_page)
        intro.pack(fill="x", pady=(0, 12))
        ttk.Label(intro, text="添加学习内容", style="Section.TLabel").pack(anchor="w")
        ttk.Label(intro, text="单词可自动匹配中文；航空缩写可从内置知识库补全。", style="Muted.TLabel").pack(anchor="w", pady=(4, 0))

        self.entry_notebook = ttk.Notebook(self.entry_page)
        self.entry_notebook.pack(fill="both", expand=True)
        word_tab = ttk.Frame(self.entry_notebook, padding=22)
        acronym_tab = ttk.Frame(self.entry_notebook, padding=22)
        self.entry_notebook.add(word_tab, text="英文单词 / 短语")
        self.entry_notebook.add(acronym_tab, text="航空英文缩写")
        self._build_word_form(word_tab)
        self._build_acronym_form(acronym_tab)

    def _build_word_form(self, parent: ttk.Frame) -> None:
        scroll_area = ttk.Frame(parent)
        scroll_area.pack(fill="both", expand=True)
        canvas = tk.Canvas(scroll_area, bg=BG, highlightthickness=0, bd=0)
        scrollbar = ttk.Scrollbar(scroll_area, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        card = ttk.Frame(canvas, style="Card.TFrame", padding=22)
        card_window = canvas.create_window((0, 0), window=card, anchor="nw")
        card.bind("<Configure>", lambda _event: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda event: canvas.itemconfigure(card_window, width=event.width))

        self.word_form_title = ttk.Label(card, text="记录一个生词", style="Section.TLabel")
        self.word_form_title.pack(anchor="w", pady=(0, 15))
        ttk.Label(card, text="英文单词或短语", style="Card.TLabel").pack(anchor="w")
        self.word_entry = ttk.Entry(card, font=("Helvetica Neue", 12))
        self.word_entry.pack(fill="x", pady=(5, 14))
        ttk.Label(card, text="中文释义", style="Card.TLabel").pack(anchor="w")
        self.word_meaning = tk.Text(card, height=3, wrap="word", font=("Helvetica Neue", 11), relief="solid", bd=1, padx=9, pady=7, highlightthickness=0)
        self.word_meaning.pack(fill="x", pady=(5, 8))
        ttk.Label(card, text="补充笔记", style="Card.TLabel").pack(anchor="w")
        self.word_knowledge = tk.Text(card, height=3, wrap="word", font=("Helvetica Neue", 10), relief="solid", bd=1, padx=9, pady=7, highlightthickness=0)
        self.word_knowledge.pack(fill="x", pady=(5, 8))
        self.word_status = ttk.Label(card, text="", style="CardMuted.TLabel")
        self.word_status.pack(anchor="w", pady=(0, 7))
        actions = ttk.Frame(card, style="Card.TFrame")
        actions.pack(fill="x", pady=(2, 0))
        self.word_lookup_button = ttk.Button(actions, text="匹配中文释义", command=self._translate_current_word)
        self.word_lookup_button.pack(side="left")
        ttk.Button(actions, text="清空", command=self._clear_word_form).pack(side="left", padx=(8, 0))
        self.word_save_button = ttk.Button(actions, text="保存单词", style="Accent.TButton", command=self._save_word)
        self.word_save_button.pack(side="right")
        translation_note = ttk.Label(
            parent,
            text="释义查询：先查本地航空词表；未命中时会将当前英文词条发送至 MyMemory 在线翻译服务。",
            style="Muted.TLabel",
            wraplength=850,
        )
        translation_note.pack(anchor="w", pady=(12, 0))
        parent.bind(
            "<Configure>",
            lambda event: translation_note.configure(wraplength=max(280, event.width - 24)),
        )

    def _build_acronym_form(self, parent: ttk.Frame) -> None:
        actions = ttk.Frame(parent, padding=(0, 7))
        actions.pack(fill="x", side="bottom")
        ttk.Button(actions, text="匹配航空知识", command=self._lookup_acronym).pack(side="left")
        ttk.Button(actions, text="清空", command=self._clear_acronym_form).pack(side="left", padx=(8, 0))
        self.acronym_save_button = ttk.Button(actions, text="保存缩写", style="Accent.TButton", command=self._save_acronym)
        self.acronym_save_button.pack(side="right")

        scroll_area = ttk.Frame(parent)
        scroll_area.pack(fill="both", expand=True)
        canvas = tk.Canvas(scroll_area, bg=BG, highlightthickness=0, bd=0)
        scrollbar = ttk.Scrollbar(scroll_area, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        card = ttk.Frame(canvas, style="Card.TFrame", padding=22)
        card_window = canvas.create_window((0, 0), window=card, anchor="nw")
        card.bind("<Configure>", lambda _event: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda event: canvas.itemconfigure(card_window, width=event.width))

        self.acronym_form_title = ttk.Label(card, text="记录航空缩写", style="Section.TLabel")
        self.acronym_form_title.pack(anchor="w", pady=(0, 4))
        ttk.Label(
            card,
            text="可先只保存缩写；之后再次输入相同缩写补录信息，留空项会保留已有内容。",
            style="CardMuted.TLabel",
            wraplength=850,
        ).pack(anchor="w", pady=(0, 12))
        top = ttk.Frame(card, style="Card.TFrame")
        top.pack(fill="x")
        left = ttk.Frame(top, style="Card.TFrame")
        right = ttk.Frame(top, style="Card.TFrame")
        left.pack(side="left", fill="x", expand=True, padx=(0, 8))
        right.pack(side="left", fill="x", expand=True, padx=(8, 0))
        ttk.Label(left, text="英文缩写", style="Card.TLabel").pack(anchor="w")
        self.acronym_entry = ttk.Entry(left, font=("Helvetica Neue", 11))
        self.acronym_entry.pack(fill="x", pady=(4, 10))
        ttk.Label(right, text="英文全称", style="Card.TLabel").pack(anchor="w")
        self.full_form_entry = ttk.Entry(right, font=("Helvetica Neue", 11))
        self.full_form_entry.pack(fill="x", pady=(4, 10))
        ttk.Label(card, text="中文释义", style="Card.TLabel").pack(anchor="w")
        self.acronym_meaning_entry = ttk.Entry(card, font=("Helvetica Neue", 10))
        self.acronym_meaning_entry.pack(fill="x", pady=(4, 10))
        ttk.Label(card, text="解释", style="Card.TLabel").pack(anchor="w")
        self.acronym_explanation = tk.Text(card, height=3, wrap="word", font=("Helvetica Neue", 10), relief="solid", bd=1, padx=8, pady=6)
        self.acronym_explanation.pack(fill="x", pady=(4, 10))
        ttk.Label(card, text="相关专业知识 / 个人笔记", style="Card.TLabel").pack(anchor="w")
        self.acronym_knowledge = tk.Text(card, height=4, wrap="word", font=("Helvetica Neue", 10), relief="solid", bd=1, padx=8, pady=6)
        self.acronym_knowledge.pack(fill="x", pady=(4, 8))
        self.acronym_status = ttk.Label(card, text="输入缩写或英文全称，可查询内置航空知识库。", style="CardMuted.TLabel")
        self.acronym_status.pack(anchor="w", pady=(0, 8))

    def _build_review_page(self) -> None:
        toolbar = ttk.Frame(self.review_page)
        toolbar.pack(fill="x", pady=(0, 12))
        ttk.Label(toolbar, text="逐条复习", style="Section.TLabel").pack(side="left")
        ttk.Label(toolbar, text="双击词条可编辑", style="Muted.TLabel").pack(side="left", padx=(12, 0))
        self.review_filter_var = tk.StringVar(value="全部记录")
        ttk.Label(toolbar, text="范围", style="Muted.TLabel").pack(side="right", padx=(10, 5))
        review_filter = ttk.Combobox(toolbar, textvariable=self.review_filter_var, values=("全部记录", "未完全了解", "完全了解"), state="readonly", width=15)
        review_filter.pack(side="right")
        review_filter.bind("<<ComboboxSelected>>", lambda _event: self._refresh_review())

        actions = ttk.Frame(self.review_page)
        actions.pack(fill="x", side="bottom", pady=(12, 0))
        ttk.Button(actions, text="上一条", command=lambda: self._move_review(-1)).pack(side="left")
        ttk.Button(actions, text="下一条", command=lambda: self._move_review(1)).pack(side="left", padx=(8, 0))
        ttk.Button(actions, text="仍需学习", command=lambda: self._mark_review(False), style="TButton").pack(side="right", padx=(8, 0))
        ttk.Button(actions, text="完全了解", command=lambda: self._mark_review(True), style="Good.TButton").pack(side="right")

        self.review_notebook = ttk.Notebook(self.review_page)
        self.review_notebook.pack(fill="both", expand=True)
        self.review_trees: dict[str, ttk.Treeview] = {}
        self.review_details: dict[str, tk.Text] = {}
        self.review_ids_by_kind: dict[str, list[str]] = {}
        self.review_tab_kinds: dict[str, str] = {}
        self.current_review_kind = "word"
        for kind, title in (("word", "单词 / 短语"), ("acronym", "航空缩写")):
            page = ttk.Frame(self.review_notebook, padding=8)
            self.review_notebook.add(page, text=title)
            self.review_tab_kinds[str(page)] = kind
            panes = ttk.Panedwindow(page, orient="horizontal")
            panes.pack(fill="both", expand=True)
            left = ttk.Frame(panes, style="Card.TFrame", padding=8)
            right = ttk.Frame(panes, style="Card.TFrame", padding=18)
            panes.add(left, weight=1)
            panes.add(right, weight=3)
            tree = self._make_tree(left, headings=("词条", "状态"), widths=(290, 105))
            tree.bind("<<TreeviewSelect>>", self._on_review_select)
            tree.bind("<Double-1>", self._on_review_double_click)
            self.review_trees[kind] = tree
            self.review_details[kind] = self._make_detail(right)
        self.review_notebook.bind("<<NotebookTabChanged>>", self._on_review_tab_changed)

    def _build_list_page(self) -> None:
        ttk.Label(self.list_page, text="全部记录", style="Section.TLabel").pack(anchor="w", pady=(0, 12))
        lists = ttk.Notebook(self.list_page)
        lists.pack(fill="both", expand=True)
        self.list_trees: dict[tuple[bool, str], ttk.Treeview] = {}
        self.list_details: dict[tuple[bool, str], tk.Text] = {}
        for mastered, title in ((False, "未完全了解"), (True, "完全了解")):
            frame = ttk.Frame(lists, padding=8)
            lists.add(frame, text=title)
            type_tabs = ttk.Notebook(frame)
            type_tabs.pack(fill="both", expand=True)
            for kind, type_title in (("word", "单词 / 短语"), ("acronym", "航空缩写")):
                type_page = ttk.Frame(type_tabs, padding=8)
                type_tabs.add(type_page, text=type_title)
                panes = ttk.Panedwindow(type_page, orient="horizontal")
                panes.pack(fill="both", expand=True)
                list_frame = ttk.Frame(panes, style="Card.TFrame", padding=8)
                detail_frame = ttk.Frame(panes, style="Card.TFrame", padding=15)
                panes.add(list_frame, weight=3)
                panes.add(detail_frame, weight=2)
                tree = self._make_tree(list_frame, headings=("词条", "更新于"), widths=(420, 160))
                tree.bind("<<TreeviewSelect>>", self._on_list_select)
                key = (mastered, kind)
                self.list_trees[key] = tree
                self.list_details[key] = self._make_detail(detail_frame)

    def _make_tree(self, parent: ttk.Frame, headings: tuple[str, ...], widths: tuple[int, ...]) -> ttk.Treeview:
        columns = tuple(f"c{index}" for index in range(len(headings)))
        tree = ttk.Treeview(parent, columns=columns, show="headings", selectmode="browse")
        for column, title, width in zip(columns, headings, widths):
            tree.heading(column, text=title)
            tree.column(column, width=width, minwidth=75, stretch=column == columns[0], anchor="w")
        scrollbar = ttk.Scrollbar(parent, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        return tree

    def _make_detail(self, parent: ttk.Frame) -> tk.Text:
        detail_frame = ttk.Frame(parent, style="Card.TFrame")
        detail_frame.pack(fill="both", expand=True)
        detail = tk.Text(detail_frame, wrap="word", font=("Helvetica Neue", 11), bg=CARD, fg=INK, relief="flat", padx=4, pady=4, spacing1=4, spacing3=6, state="disabled")
        scrollbar = ttk.Scrollbar(detail_frame, orient="vertical", command=detail.yview)
        detail.configure(yscrollcommand=scrollbar.set)
        detail.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        return detail

    def _reload_records(self) -> None:
        try:
            self.records = storage.load_records()
        except (OSError, ValueError) as exc:
            messagebox.showerror("读取失败", f"无法读取本地记录：\n{exc}")
            self.records = []
        self._refresh_review()
        self._refresh_lists()

    def _write_record(self, record: dict[str, Any]) -> bool:
        try:
            self.records = storage.upsert_record(record)
        except OSError as exc:
            messagebox.showerror("保存失败", f"无法保存记录：\n{exc}")
            return False
        self._refresh_review()
        self._refresh_lists()
        self.notebook.select(self.list_page)
        return True

    def _refresh_review(self, preferred_index: int | None = None) -> None:
        mode = self.review_filter_var.get() if hasattr(self, "review_filter_var") else "全部记录"
        if not hasattr(self, "review_trees"):
            return
        for kind, tree in self.review_trees.items():
            old_id = tree.focus()
            records = [
                record
                for record in self.records
                if record.get("kind") == kind
                and (mode == "全部记录" or record.get("mastered", False) == (mode == "完全了解"))
            ]
            records.sort(key=lambda item: item.get("created_at", ""), reverse=True)
            ids = [record.get("id", "") for record in records]
            self.review_ids_by_kind[kind] = ids
            tree.delete(*tree.get_children())
            for record in records:
                state = "完全了解" if record.get("mastered") else "待复习"
                tree.insert("", "end", iid=record["id"], values=(_record_title(record), state))
            if records:
                if old_id in ids:
                    index = ids.index(old_id)
                elif kind == self.current_review_kind and preferred_index is not None:
                    index = min(max(preferred_index, 0), len(records) - 1)
                else:
                    index = 0
                item_id = records[index]["id"]
                tree.selection_set(item_id)
                tree.focus(item_id)
                tree.see(item_id)
                self._show_detail(self.review_details[kind], records[index])
            else:
                self._show_empty(self.review_details[kind], "暂无符合条件的词条。\n先去「录入词条」添加学习内容。")

    def _refresh_lists(self) -> None:
        if not hasattr(self, "list_trees"):
            return
        for (mastered, kind), tree in self.list_trees.items():
            tree.delete(*tree.get_children())
            records = [
                record
                for record in self.records
                if bool(record.get("mastered")) == mastered and record.get("kind") == kind
            ]
            records.sort(key=lambda item: item.get("updated_at", item.get("created_at", "")), reverse=True)
            for record in records:
                updated = record.get("updated_at", "")[:10]
                tree.insert("", "end", iid=record["id"], values=(_record_title(record), updated))
            if self.selected_list_id and tree.exists(self.selected_list_id):
                tree.selection_set(self.selected_list_id)
                selected = self._find_record(self.selected_list_id)
                if selected:
                    self._show_detail(self.list_details[(mastered, kind)], selected)
            else:
                self._show_empty(self.list_details[(mastered, kind)], "此分类暂无记录。")
        selected = next((item for item in self.records if item.get("id") == self.selected_list_id), None)
        if not selected:
            self.selected_list_id = None

    def _show_empty(self, widget: tk.Text, text: str) -> None:
        widget.configure(state="normal")
        widget.delete("1.0", "end")
        widget.insert("1.0", text)
        widget.configure(state="disabled")

    def _show_detail(self, widget: tk.Text, record: dict[str, Any]) -> None:
        widget.configure(state="normal")
        widget.delete("1.0", "end")
        mastered = "完全了解" if record.get("mastered") else "未完全了解"
        kind = "英文单词 / 短语" if record.get("kind") == "word" else "航空英文缩写"
        widget.insert("end", f"{kind}    ·    {mastered}\n", ("meta",))
        widget.insert("end", f"{_record_title(record)}\n\n", ("heading",))
        if record.get("kind") == "word":
            self._insert_section(widget, "中文释义", record.get("meaning", ""))
            self._insert_section(widget, "补充笔记", record.get("knowledge", ""))
        else:
            self._insert_section(widget, "英文全称", record.get("full_form", ""))
            self._insert_section(widget, "中文释义", record.get("meaning", ""))
            self._insert_section(widget, "解释", record.get("explanation", ""))
            self._insert_section(widget, "相关专业知识 / 笔记", record.get("knowledge", ""))
            if record.get("source"):
                self._insert_section(widget, "参考资料", record["source"])
        widget.tag_configure("meta", foreground=MUTED, font=("Helvetica Neue", 9))
        widget.tag_configure("heading", foreground=INK, font=("Helvetica Neue", 17, "bold"))
        widget.tag_configure("section", foreground=ACCENT, font=("Helvetica Neue", 10, "bold"))
        widget.configure(state="disabled")

    def _insert_section(self, widget: tk.Text, title: str, value: str) -> None:
        if not value:
            return
        widget.insert("end", f"{title}\n", ("section",))
        widget.insert("end", f"{value}\n\n")

    def _on_review_select(self, _event: tk.Event) -> None:
        tree = _event.widget
        selection = tree.selection()
        if not selection:
            return
        record = self._find_record(selection[0])
        if record:
            self._show_detail(self.review_details[record.get("kind", "word")], record)

    def _on_review_double_click(self, event: tk.Event) -> str | None:
        tree = event.widget
        record_id = tree.identify_row(event.y)
        if not record_id:
            return None
        tree.selection_set(record_id)
        tree.focus(record_id)
        record = self._find_record(record_id)
        if not record:
            return None

        previous = self._find_record(self.editing_record_id) if self.editing_record_id else None
        if previous and previous.get("id") != record_id:
            if previous.get("kind") == "word":
                self._clear_word_form()
            elif previous.get("kind") == "acronym":
                self._clear_acronym_form()
        self.editing_record_id = record_id
        self.notebook.select(self.entry_page)
        if record.get("kind") == "word":
            self.entry_notebook.select(0)
            self.word_entry.delete(0, "end")
            self.word_entry.insert(0, record.get("english", ""))
            self._set_text(self.word_meaning, record.get("meaning", ""))
            self._set_text(self.word_knowledge, record.get("knowledge", ""))
            self.word_form_title.configure(text="编辑单词 / 短语")
            self.word_save_button.configure(text="保存修改")
            self.word_status.configure(text="修改释义或补充笔记后，点击“保存修改”更新原记录。")
            self.word_entry.focus_set()
        else:
            self.entry_notebook.select(1)
            self.acronym_entry.delete(0, "end")
            self.acronym_entry.insert(0, record.get("abbreviation", ""))
            self.full_form_entry.delete(0, "end")
            self.full_form_entry.insert(0, record.get("full_form", ""))
            self.acronym_meaning_entry.delete(0, "end")
            self.acronym_meaning_entry.insert(0, record.get("meaning", ""))
            self._set_text(self.acronym_explanation, record.get("explanation", ""))
            self._set_text(self.acronym_knowledge, record.get("knowledge", ""))
            self.acronym_form_title.configure(text="编辑航空缩写")
            self.acronym_save_button.configure(text="保存修改")
            self.acronym_status.configure(text="补充或修改信息后，点击“保存修改”更新原记录。")
            self.acronym_entry.focus_set()
        return "break"

    def _on_review_tab_changed(self, _event: tk.Event) -> None:
        selected_tab = self.review_notebook.select()
        self.current_review_kind = self.review_tab_kinds.get(selected_tab, "word")

    def _on_list_select(self, event: tk.Event) -> None:
        selection = event.widget.selection()
        if not selection:
            return
        self.selected_list_id = selection[0]
        record = self._find_record(self.selected_list_id)
        for key, tree in self.list_trees.items():
            if event.widget is tree and record:
                self._show_detail(self.list_details[key], record)

    def _find_record(self, record_id: str) -> dict[str, Any] | None:
        return next((record for record in self.records if record.get("id") == record_id), None)

    def _move_review(self, offset: int) -> None:
        kind = self.current_review_kind
        ids = self.review_ids_by_kind.get(kind, [])
        if not ids:
            return
        tree = self.review_trees[kind]
        current = tree.focus()
        try:
            index = ids.index(current)
        except ValueError:
            index = 0
        index = (index + offset) % len(ids)
        record_id = ids[index]
        tree.selection_set(record_id)
        tree.focus(record_id)
        tree.see(record_id)
        record = self._find_record(record_id)
        if record:
            self._show_detail(self.review_details[kind], record)

    def _mark_review(self, mastered: bool) -> None:
        kind = self.current_review_kind
        ids = self.review_ids_by_kind.get(kind, [])
        if not ids:
            return
        current = self.review_trees[kind].focus()
        if not current:
            return
        try:
            index = ids.index(current)
            self.records = storage.set_mastery(current, mastered)
        except (ValueError, OSError) as exc:
            messagebox.showerror("更新失败", f"无法更新掌握状态：\n{exc}")
            return
        self._refresh_review(preferred_index=index)
        self._refresh_lists()

    def _translate_current_word(self) -> None:
        self._start_translation(auto_save=False)

    def _start_translation(self, auto_save: bool) -> None:
        english = self.word_entry.get().strip()
        if not english:
            messagebox.showinfo("需要英文内容", "请先输入英文单词或短语。")
            return
        if self.translation_busy:
            return
        self.translation_busy = True
        self.word_lookup_button.configure(state="disabled")
        self.word_save_button.configure(state="disabled")
        self.word_status.configure(text="正在匹配中文释义…")

        def lookup() -> None:
            try:
                meaning, source = translate_word(english)
                self.translation_queue.put((english, meaning, source, "save" if auto_save else "fill"))
            except TranslationLookupError as exc:
                self.translation_queue.put((english, "", str(exc), "error"))

        threading.Thread(target=lookup, daemon=True).start()

    def _poll_translation(self) -> None:
        try:
            while True:
                english, meaning, info, action = self.translation_queue.get_nowait()
                self.translation_busy = False
                self.word_lookup_button.configure(state="normal")
                self.word_save_button.configure(state="normal")
                if self.word_entry.get().strip() != english:
                    self.word_status.configure(text="已忽略：输入内容已变化，请重新匹配。")
                    continue
                if action == "error":
                    self.word_status.configure(text=info)
                    if info:
                        messagebox.showinfo("释义匹配未完成", info)
                    continue
                self._set_text(self.word_meaning, meaning)
                self.word_status.configure(text=f"已匹配中文释义（{info}）。")
                if action == "save":
                    self._persist_word(english, meaning, self.word_knowledge.get("1.0", "end").strip())
        except queue.Empty:
            pass
        self.root.after(120, self._poll_translation)

    def _save_word(self) -> None:
        english = self.word_entry.get().strip()
        meaning = self.word_meaning.get("1.0", "end").strip()
        if not english:
            messagebox.showinfo("需要英文内容", "请先输入英文单词或短语。")
            return
        if not meaning:
            self._start_translation(auto_save=True)
            return
        self._persist_word(english, meaning, self.word_knowledge.get("1.0", "end").strip())

    def _persist_word(self, english: str, meaning: str, knowledge_note: str = "") -> None:
        existing = self._find_record(self.editing_record_id) if self.editing_record_id else None
        if not existing or existing.get("kind") != "word":
            existing = next((item for item in self.records if item.get("kind") == "word" and item.get("english", "").casefold() == english.casefold()), None)
        editing_existing = bool(existing and self.editing_record_id == existing.get("id"))
        duplicate = next(
            (
                item
                for item in self.records
                if item.get("kind") == "word"
                and item.get("english", "").casefold() == english.casefold()
                and (not existing or item.get("id") != existing.get("id"))
            ),
            None,
        )
        if duplicate:
            messagebox.showinfo("词条已存在", "已有相同单词或短语，请检查英文内容。")
            return
        record = {
            "id": existing.get("id") if existing else str(uuid.uuid4()),
            "kind": "word",
            "english": english,
            "meaning": meaning,
            "knowledge": knowledge_note if editing_existing else knowledge_note or (existing.get("knowledge", "") if existing else ""),
            "mastered": existing.get("mastered", False) if existing else False,
            "created_at": existing.get("created_at", _now()) if existing else _now(),
            "updated_at": _now(),
        }
        if not self._write_record(record):
            return
        self._clear_word_form()
        self.word_status.configure(text="单词已保存。")

    def _clear_word_form(self) -> None:
        editing = self._find_record(self.editing_record_id) if self.editing_record_id else None
        if editing and editing.get("kind") == "word":
            self.editing_record_id = None
        self.word_entry.delete(0, "end")
        self._set_text(self.word_meaning, "")
        self._set_text(self.word_knowledge, "")
        self.word_form_title.configure(text="记录一个生词")
        self.word_save_button.configure(text="保存单词")
        self.word_status.configure(text="")

    def _lookup_acronym(self) -> None:
        query = self.acronym_entry.get().strip() or self.full_form_entry.get().strip()
        term = knowledge.find_term(query)
        if not term:
            term = knowledge.find_term(self.full_form_entry.get().strip())
        if not term:
            self.acronym_status.configure(text="内置知识库暂无匹配项；可手动填写全称、解释和专业笔记后保存。")
            return
        self.acronym_entry.delete(0, "end")
        self.acronym_entry.insert(0, term["abbreviation"])
        self.full_form_entry.delete(0, "end")
        self.full_form_entry.insert(0, term.get("full_form", ""))
        self.acronym_meaning_entry.delete(0, "end")
        self.acronym_meaning_entry.insert(0, term.get("meaning", ""))
        self._set_text(self.acronym_explanation, term.get("explanation", ""))
        self._set_text(self.acronym_knowledge, term.get("knowledge", ""))
        self.acronym_status.configure(text=f"已从内置航空知识库匹配：{term['abbreviation']}。内容可编辑后保存。")

    def _save_acronym(self) -> None:
        abbreviation = self.acronym_entry.get().strip().upper()
        full_form = self.full_form_entry.get().strip()
        meaning = self.acronym_meaning_entry.get().strip()
        explanation = self.acronym_explanation.get("1.0", "end").strip()
        supplemental = self.acronym_knowledge.get("1.0", "end").strip()
        if not abbreviation:
            messagebox.showinfo("需要缩写", "请先输入英文缩写。")
            return
        existing = self._find_record(self.editing_record_id) if self.editing_record_id else None
        if not existing or existing.get("kind") != "acronym":
            existing = next((item for item in self.records if item.get("kind") == "acronym" and item.get("abbreviation", "").casefold() == abbreviation.casefold()), None)
        editing_existing = bool(existing and self.editing_record_id == existing.get("id"))
        duplicate = next(
            (
                item
                for item in self.records
                if item.get("kind") == "acronym"
                and item.get("abbreviation", "").casefold() == abbreviation.casefold()
                and (not existing or item.get("id") != existing.get("id"))
            ),
            None,
        )
        if duplicate:
            messagebox.showinfo("缩写已存在", "已有相同缩写，请检查英文缩写。")
            return
        term = knowledge.find_term(abbreviation)
        source = term.get("source", "") if term and full_form.casefold() == term.get("full_form", "").casefold() else ""
        record = {
            "id": existing.get("id") if existing else str(uuid.uuid4()),
            "kind": "acronym",
            "abbreviation": abbreviation,
            "full_form": full_form if editing_existing else full_form or (existing.get("full_form", "") if existing else ""),
            "meaning": meaning if editing_existing else meaning or (existing.get("meaning", "") if existing else ""),
            "explanation": explanation if editing_existing else explanation or (existing.get("explanation", "") if existing else ""),
            "knowledge": supplemental if editing_existing else supplemental or (existing.get("knowledge", "") if existing else ""),
            "source": source or (existing.get("source", "") if existing else ""),
            "mastered": existing.get("mastered", False) if existing else False,
            "created_at": existing.get("created_at", _now()) if existing else _now(),
            "updated_at": _now(),
        }
        if not self._write_record(record):
            return
        self._clear_acronym_form()
        self.acronym_status.configure(text="缩写已保存。")

    def _clear_acronym_form(self) -> None:
        editing = self._find_record(self.editing_record_id) if self.editing_record_id else None
        if editing and editing.get("kind") == "acronym":
            self.editing_record_id = None
        self.acronym_entry.delete(0, "end")
        self.full_form_entry.delete(0, "end")
        self.acronym_meaning_entry.delete(0, "end")
        self._set_text(self.acronym_explanation, "")
        self._set_text(self.acronym_knowledge, "")
        self.acronym_form_title.configure(text="记录航空缩写")
        self.acronym_save_button.configure(text="保存缩写")
        self.acronym_status.configure(text="输入缩写或英文全称，可查询内置航空知识库。")

    @staticmethod
    def _set_text(widget: tk.Text, value: str) -> None:
        widget.delete("1.0", "end")
        if value:
            widget.insert("1.0", value)

