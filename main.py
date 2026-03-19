
# -*- coding: utf-8 -*-
"""
Question Builder (Tkinter) — Databricks Exam JSON Block Creator (with Category Toggle)
-------------------------------------------------------------------------------------
Features:
- Scrollable choices (checkbox per option)
- Link below Reasoning; Link key always present ("link": "") if empty
- Top JSON input file selector (locked unless Browse). Shows total blocks
- Category & JSON file persist on New Block; other fields reset
- NEW: Category input is toggleable — users can Type (Entry) or Pick (Combobox)
- Combobox values are populated from existing categories found in the loaded JSON
- Auto-number Question ID if blank (smallest missing positive integer)
- Re-index letters after removing a choice (A, B, C…)
- Required: Question, ALL choices, Reasoning
- Category defaults to "N/A" if blank (in either mode)
- Correct answers via checkboxes:
  * 0 checked → invalid (cannot save)
  * 1 checked → correct_answer is a STRING (e.g., "A")
  * >1 checked → correct_answer is a LIST (e.g., ["A", "B"])
- Edit existing question by ID (load into form, update, in-place save)
- Auto-detect duplicate IDs; prompt to OVERWRITE or AUTO-ASSIGN a new smallest missing ID
- Strict validation — if any input contains a double quote (") reject the block
Run: python main.py
"""
import json
import os
from dataclasses import dataclass, asdict
from typing import List, Optional, Set, Union
import tkinter as tk
from tkinter import ttk, messagebox, filedialog

APP_TITLE = "Question Builder — Tkinter"
DEFAULT_SAVE_FILENAME = "questions.json"
LETTER_MAP = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"

@dataclass
class QuestionBlock:
    question_id: int
    category: str
    question: str
    correct_answer: Union[str, List[str]]  # single letter or list of letters
    choices: List[str]
    reasoning: str
    difficulty: int  # 1–5
    can_shuffle: bool
    link: str

class ScrollableFrame(ttk.Frame):
    def __init__(self, parent, height=200):
        super().__init__(parent)
        self.canvas = tk.Canvas(self, borderwidth=0, highlightthickness=0, height=height)
        self.scrollbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.inner = ttk.Frame(self.canvas)
        self.inner.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        self.scrollbar.grid(row=0, column=1, sticky="ns")
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)

class ChoiceRow:
    def __init__(self, master: ttk.Frame, index: int, remove_callback):
        self.master = master
        self.index = index
        self.remove_callback = remove_callback
        self.var_text = tk.StringVar()
        self.var_selected = tk.BooleanVar(value=False)

        self.frm = ttk.Frame(master)
        self.lbl_letter = ttk.Label(self.frm, text=f"{LETTER_MAP[index]}.")
        self.entry = ttk.Entry(self.frm, textvariable=self.var_text, width=70)
        self.chk = ttk.Checkbutton(self.frm, variable=self.var_selected)
        self.btn_remove = ttk.Button(self.frm, text="Remove", command=self._remove)

        self.lbl_letter.grid(row=0, column=0, padx=(0, 6), pady=4, sticky="w")
        self.entry.grid(row=0, column=1, padx=(0, 6), pady=4, sticky="we")
        self.chk.grid(row=0, column=2, padx=(0, 6), pady=4)
        self.btn_remove.grid(row=0, column=3, padx=(0, 6), pady=4)
        self.frm.columnconfigure(1, weight=1)

    def grid(self, **kwargs):
        self.frm.grid(**kwargs)

    def _remove(self):
        self.remove_callback(self)

    def destroy(self):
        self.frm.destroy()

    def get_text(self) -> str:
        return self.var_text.get().strip()

    def is_selected(self) -> bool:
        return bool(self.var_selected.get())

    def set_selected(self, val: bool):
        self.var_selected.set(bool(val))

    def set_text(self, txt: str):
        self.var_text.set(txt)

    def set_letter(self, index: int):
        self.index = index
        self.lbl_letter.configure(text=f"{LETTER_MAP[index]}.")

class QuestionBuilderApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(APP_TITLE)
        self.geometry("1060x860")

        self.loaded_path: Optional[str] = None
        self.loaded_blocks: List[dict] = []

        self.var_json_path = tk.StringVar()
        self.var_total_blocks = tk.IntVar(value=0)

        self.var_category = tk.StringVar()
        self.var_question_id = tk.StringVar()
        self.var_link = tk.StringVar()
        self.var_difficulty = tk.IntVar(value=1)
        self.var_can_shuffle = tk.BooleanVar(value=True)

        # For loading existing
        self.var_load_id = tk.StringVar()

        # --- Category toggle & data ---
        self.var_category_mode = tk.StringVar(value="entry")  # 'entry' or 'dropdown'
        self.var_category_dropdown = tk.StringVar()           # selected value in combobox
        self.existing_categories: List[str] = []              # populated from loaded JSON

        self.frm_main = ttk.Frame(self)
        self.frm_main.pack(fill="both", expand=True)

        self._build_topbar()
        self._build_form()

    # Top bar
    def _build_topbar(self):
        top = ttk.Frame(self.frm_main)
        top.grid(row=0, column=0, columnspan=6, sticky="ew", padx=8, pady=(8, 4))
        top.columnconfigure(1, weight=1)
        top.columnconfigure(4, weight=1)

        ttk.Label(top, text="JSON file:").grid(row=0, column=0, sticky="w")
        self.ent_json = ttk.Entry(top, textvariable=self.var_json_path, state="readonly")
        self.ent_json.grid(row=0, column=1, sticky="ew", padx=8)
        ttk.Button(top, text="Browse", command=self._browse_json).grid(row=0, column=2, sticky="w")

        # Load by ID controls
        ttk.Label(top, text="Load by ID:").grid(row=0, column=3, sticky="e", padx=(24, 4))
        self.ent_load_id = ttk.Entry(top, textvariable=self.var_load_id, width=12)
        self.ent_load_id.grid(row=0, column=4, sticky="w")
        ttk.Button(top, text="Load", command=self.load_existing_by_id).grid(row=0, column=5, sticky="w", padx=4)

        # Count label
        self.lbl_count = ttk.Label(top, textvariable=self._count_text_var())
        self.lbl_count.grid(row=0, column=6, sticky="e", padx=8)

    def _count_text_var(self):
        s = tk.StringVar()

        def update_label(*_):
            s.set(f"Blocks: {self.var_total_blocks.get()}")

        self.var_total_blocks.trace_add('write', update_label)
        update_label()
        return s

    def _browse_json(self):
        path = filedialog.askopenfilename(title="Select questions JSON",
                                          filetypes=[("JSON Files", "*.json"), ("All Files", "*.*")])
        if not path:
            return
        self._load_json(path, show_popup=True)

    def _load_json(self, path: str, show_popup=True):
        """Load JSON blocks from disk, update app state, optionally show popup."""
        try:
            blocks = []
            if os.path.exists(path):
                with open(path, "r", encoding="utf-8") as f:
                    content = f.read().strip()
                    if content:
                        data = json.loads(content)
                        if isinstance(data, list):
                            blocks = data
                        else:
                            blocks = [data]

            self.loaded_path = path
            self.var_json_path.set(path)
            self.loaded_blocks = blocks
            self.var_total_blocks.set(len(blocks))

            # NEW: refresh the dropdown source
            self._refresh_category_sources()

            if show_popup:
                messagebox.showinfo(APP_TITLE, f"Loaded {len(blocks)} block(s) from:\n{path}")
        except Exception as e:
            messagebox.showerror(APP_TITLE, f"Failed to load JSON file:\n{e}")

    # --- Category helpers ---
    def _collect_existing_categories(self) -> List[str]:
        """Scan loaded_blocks and return a sorted unique list of non-empty categories."""
        cats = set()
        for b in self.loaded_blocks:
            cat = str(b.get("category", "")).strip()
            if cat and cat.upper() != "N/A":
                cats.add(cat)
        return sorted(cats)

    def _refresh_category_sources(self):
        """Refresh category list and update combobox values."""
        self.existing_categories = self._collect_existing_categories()
        if hasattr(self, "cmb_category"):
            self.cmb_category["values"] = self.existing_categories
        if self.var_category_dropdown.get() not in self.existing_categories:
            self.var_category_dropdown.set("")

    def _on_category_mode_change(self):
        """Enable/disable widgets based on selected mode."""
        mode = self.var_category_mode.get()
        if mode == "entry":
            self.ent_category.configure(state="normal")
            self.cmb_category.configure(state="disabled")
        else:
            self.ent_category.configure(state="disabled")
            self._refresh_category_sources()
            current = self.var_category.get().strip()
            if current in self.existing_categories:
                self.var_category_dropdown.set(current)
            self.cmb_category.configure(state="readonly")

    # Form
    def _build_form(self):
        row = 1
        # --- Category row ---
        ttk.Label(self.frm_main, text="Category (persists):").grid(row=row, column=0, sticky="w", padx=8, pady=6)
        self.ent_category = ttk.Entry(self.frm_main, textvariable=self.var_category, width=30)
        self.ent_category.grid(row=row, column=1, sticky="we", padx=8, pady=6)

        self.cmb_category = ttk.Combobox(
            self.frm_main,
            textvariable=self.var_category_dropdown,
            state="readonly",
            width=28,
            values=self.existing_categories  # initially empty; filled after JSON load
        )
        self.cmb_category.grid(row=row, column=2, sticky="we", padx=8, pady=6)

        mode_frame = ttk.Frame(self.frm_main)
        mode_frame.grid(row=row, column=3, sticky="w", padx=8, pady=6)

        ttk.Radiobutton(mode_frame, text="User-input", value="entry",
                        variable=self.var_category_mode,
                        command=self._on_category_mode_change).grid(row=0, column=0, padx=2)
        ttk.Radiobutton(mode_frame, text="Existing category", value="dropdown",
                        variable=self.var_category_mode,
                        command=self._on_category_mode_change).grid(row=0, column=1, padx=2)

        self._on_category_mode_change()  # initialize state

        # --- NEXT ROW: Question ID ---
        row += 1
        ttk.Label(self.frm_main, text="Question ID:").grid(row=row, column=0, sticky="e", padx=8, pady=6)
        self.ent_question_id = ttk.Entry(self.frm_main, textvariable=self.var_question_id, width=20)
        self.ent_question_id.grid(row=row, column=1, sticky="w", padx=8, pady=6)
        ttk.Label(self.frm_main,
                  text="(leave blank to auto-assign smallest missing ID)",
                  foreground="#666").grid(row=row, column=2, columnspan=2, sticky="w", padx=8, pady=6)

        # --- Question ---
        row += 1
        ttk.Label(self.frm_main, text="Question:").grid(row=row, column=0, sticky="nw", padx=8, pady=6)
        self.txt_question = tk.Text(self.frm_main, height=5, wrap="word")
        self.txt_question.grid(row=row, column=1, columnspan=3, sticky="nsew", padx=8, pady=6)

        # --- Choices area header ---
        row += 1
        self.sep_choices = ttk.Separator(self.frm_main)
        self.sep_choices.grid(row=row, column=0, columnspan=4, sticky="ew", padx=8, pady=12)

        row += 1
        ttk.Label(self.frm_main, text="Choices (scrollable) – tick correct option(s)").grid(
            row=row, column=0, columnspan=4, sticky="w", padx=8, pady=6
        )

        # --- Scrollable choices ---
        row += 1
        self.scroll_choices = ScrollableFrame(self.frm_main, height=300)
        self.scroll_choices.grid(row=row, column=0, columnspan=4, sticky="nsew", padx=8)
        self.frm_main.rowconfigure(row, weight=1)
        self.frm_main.columnconfigure(3, weight=1)

        self.choice_rows: List[ChoiceRow] = []
        for _ in range(4):
            self.add_choice_row()

        # --- Controls below choices ---
        row += 1
        self.btn_add_choice = ttk.Button(self.frm_main, text="Add Choice", command=self.add_choice_row)
        self.btn_add_choice.grid(row=row, column=0, sticky="w", padx=8, pady=6)

        ttk.Label(self.frm_main, text="Difficulty (1–5):").grid(row=row, column=1, sticky="e", padx=8, pady=6)
        self.spn_difficulty = ttk.Spinbox(self.frm_main, from_=1, to=5, textvariable=self.var_difficulty, width=5)
        self.spn_difficulty.grid(row=row, column=2, sticky="w", padx=8, pady=6)

        self.chk_shuffle = ttk.Checkbutton(self.frm_main, text="Can shuffle choices", variable=self.var_can_shuffle)
        self.chk_shuffle.grid(row=row, column=3, sticky="w", padx=8, pady=6)

        # --- Reasoning ---
        row += 1
        ttk.Label(self.frm_main, text="Reasoning:").grid(row=row, column=0, sticky="nw", padx=8, pady=6)
        self.txt_reasoning = tk.Text(self.frm_main, height=11, wrap="word")
        self.txt_reasoning.grid(row=row, column=1, columnspan=3, sticky="nsew", padx=8, pady=6)
        self.frm_main.rowconfigure(row, weight=1)

        # --- Link below reasoning ---
        row += 1
        ttk.Label(self.frm_main, text="Link:").grid(row=row, column=0, sticky="w", padx=8, pady=6)
        self.ent_link = ttk.Entry(self.frm_main, textvariable=self.var_link)
        self.ent_link.grid(row=row, column=1, columnspan=3, sticky="we", padx=8, pady=6)

        # --- Actions ---
        row += 1
        self.sep_actions = ttk.Separator(self.frm_main)
        self.sep_actions.grid(row=row, column=0, columnspan=4, sticky="ew", padx=8, pady=12)

        row += 1
        self.btn_preview = ttk.Button(self.frm_main, text="Preview JSON", command=self.preview_json)
        self.btn_copy = ttk.Button(self.frm_main, text="Copy JSON", command=self.copy_json)
        self.btn_save = ttk.Button(self.frm_main, text="Save / Append", command=self.save_json)
        self.btn_reset = ttk.Button(self.frm_main, text="New Block (Reset)", command=self.reset_form_preserve)

        self.btn_preview.grid(row=row, column=0, sticky="w", padx=8, pady=8)
        self.btn_copy.grid(row=row, column=1, sticky="w", padx=8, pady=8)
        self.btn_save.grid(row=row, column=2, sticky="w", padx=8, pady=8)
        self.btn_reset.grid(row=row, column=3, sticky="e", padx=8, pady=8)

        # --- JSON preview area ---
        row += 1
        ttk.Label(self.frm_main, text="JSON Preview:").grid(row=row, column=0, sticky="nw", padx=8, pady=6)
        self.txt_preview = tk.Text(self.frm_main, height=13, wrap="none")
        self.txt_preview.grid(row=row, column=1, columnspan=3, sticky="nsew", padx=8, pady=6)
        self.frm_main.rowconfigure(row, weight=1)

    # Choice operations
    def add_choice_row(self):
        idx = len(self.choice_rows)
        row = ChoiceRow(self.scroll_choices.inner, idx, self.remove_choice_row)
        self.choice_rows.append(row)
        row.grid(row=idx, column=0, sticky="ew")
        self._refresh_choice_letters()

    def remove_choice_row(self, row: ChoiceRow):
        try:
            i = self.choice_rows.index(row)
        except ValueError:
            return
        row.destroy()
        del self.choice_rows[i]
        self._refresh_choice_letters()

    def _refresh_choice_letters(self):
        for i, r in enumerate(self.choice_rows):
            r.set_letter(i)

    # Validation helpers
    def _contains_quote(self, s: str) -> bool:
        return '"' in s if s is not None else False

    def _validate(self) -> bool:
        # Question required & no quotes
        q_text = self.txt_question.get("1.0", "end").strip()
        if not q_text:
            messagebox.showerror("Validation", "Question text is required.")
            return False
        if self._contains_quote(q_text):
            messagebox.showerror("Validation", "Question must not contain double quotes (\"\").")
            return False

        # Reasoning required & no quotes
        reasoning_text = self.txt_reasoning.get("1.0", "end").strip()
        if not reasoning_text:
            messagebox.showerror("Validation", "Reasoning is required.")
            return False
        if self._contains_quote(reasoning_text):
            messagebox.showerror("Validation", "Reasoning must not contain double quotes (\"\").")
            return False

        # Category from active mode
        if self.var_category_mode.get() == "entry":
            cat_text = self.var_category.get().strip()
        else:
            cat_text = self.var_category_dropdown.get().strip()
        if self._contains_quote(cat_text):
            messagebox.showerror("Validation", "Category must not contain double quotes (\"\").")
            return False

        # Link no quotes
        link_text = self.var_link.get().strip()
        if self._contains_quote(link_text):
            messagebox.showerror("Validation", "Link must not contain double quotes (\"\").")
            return False

        # Choices: at least 2; ALL must be non-empty and no quotes
        if len(self.choice_rows) < 2:
            messagebox.showerror("Validation", "Provide at least two choices.")
            return False
        for r in self.choice_rows:
            ctxt = r.get_text()
            if not ctxt:
                messagebox.showerror("Validation", "All choices must have a value (no empty options).")
                return False
            if self._contains_quote(ctxt):
                messagebox.showerror("Validation", "Choices must not contain double quotes (\"\").")
                return False

        # Correct selections: must be >= 1
        selected_count = sum(1 for r in self.choice_rows if r.is_selected())
        if selected_count == 0:
            messagebox.showerror("Validation", "Select at least one correct option.")
            return False

        # Difficulty range
        d = self.var_difficulty.get()
        if d < 1 or d > 5:
            messagebox.showerror("Validation", "Difficulty must be between 1 and 5.")
            return False

        return True

    def _smallest_missing_id(self) -> int:
        ids: Set[int] = set()
        for b in self.loaded_blocks:
            try:
                v = int(b.get("question_id"))
                if v >= 1:
                    ids.add(v)
            except Exception:
                continue
        i = 1
        while i in ids:
            i += 1
        return i

    def _find_block_index_by_id(self, qid: int) -> int:
        for i, b in enumerate(self.loaded_blocks):
            try:
                if int(b.get("question_id")) == qid:
                    return i
            except Exception:
                continue
        return -1

    def _build_block(self) -> QuestionBlock:
        qid_str = self.var_question_id.get().strip()
        if qid_str == "":
            qid = self._smallest_missing_id()
        else:
            try:
                qid = int(qid_str)
            except ValueError:
                raise ValueError("Question ID must be an integer or blank for auto-number.")

        # Category from active mode; default to N/A when blank
        if self.var_category_mode.get() == "entry":
            category_src = self.var_category.get().strip()
        else:
            category_src = self.var_category_dropdown.get().strip()
        category = (category_src or "N/A")

        question = self.txt_question.get("1.0", "end").strip()

        choices: List[str] = []
        selected_letters: List[str] = []
        for i, r in enumerate(self.choice_rows):
            txt = r.get_text()
            letter = LETTER_MAP[len(choices)]
            choices.append(txt)
            if r.is_selected():
                selected_letters.append(letter)

        reasoning = self.txt_reasoning.get("1.0", "end").strip()
        difficulty = self.var_difficulty.get()
        can_shuffle = self.var_can_shuffle.get()
        link = self.var_link.get().strip()  # keep key even if empty

        # Output correct_answer: string if 1, list if >1
        if len(selected_letters) == 1:
            correct_field: Union[str, List[str]] = selected_letters[0]
        else:
            correct_field = selected_letters

        return QuestionBlock(
            question_id=qid,
            category=category,
            question=question,
            correct_answer=correct_field,
            choices=choices,
            reasoning=reasoning,
            difficulty=difficulty,
            can_shuffle=can_shuffle,
            link=link
        )

    # Load existing by ID
    def load_existing_by_id(self):
        if not self.loaded_blocks:
            messagebox.showwarning(APP_TITLE, "No JSON file loaded.")
            return

        id_str = self.var_load_id.get().strip()
        if not id_str.isdigit():
            messagebox.showerror(APP_TITLE, "Enter a valid numeric ID to load.")
            return

        qid = int(id_str)
        idx = self._find_block_index_by_id(qid)
        if idx < 0:
            messagebox.showinfo(APP_TITLE, f"ID {qid} not found in file.")
            return
        blk = self.loaded_blocks[idx]

        # Populate fields
        loaded_cat = str(blk.get("category", "N/A")).strip()
        self.var_category.set(loaded_cat)
        self.var_question_id.set(str(blk.get("question_id", qid)))
        self.var_link.set(blk.get("link", ""))
        self.var_difficulty.set(int(blk.get("difficulty", 2)))
        self.var_can_shuffle.set(bool(blk.get("can_shuffle", True)))

        # Question
        self.txt_question.delete("1.0", "end")
        self.txt_question.insert("1.0", blk.get("question", ""))

        # Reasoning
        self.txt_reasoning.delete("1.0", "end")
        self.txt_reasoning.insert("1.0", blk.get("reasoning", ""))

        # Choices & correct letters
        choices = blk.get("choices", [])
        correct = blk.get("correct_answer")

        # Normalize correct to list of letters
        if isinstance(correct, str):
            correct_letters = [correct]
        elif isinstance(correct, list):
            correct_letters = [str(x) for x in correct]
        else:
            correct_letters = []

        # Rebuild choice rows to match loaded choices
        for r in self.choice_rows:
            r.destroy()
        self.choice_rows = []
        for i, txt in enumerate(choices):
            row = ChoiceRow(self.scroll_choices.inner, i, self.remove_choice_row)
            row.set_text(txt)
            letter = LETTER_MAP[i]
            row.set_selected(letter in correct_letters)
            row.grid(row=i, column=0, sticky="ew")
            self.choice_rows.append(row)
        self._refresh_choice_letters()

        # Ensure dropdown source is fresh, reflect category there as well
        self._refresh_category_sources()
        if loaded_cat in self.existing_categories:
            self.var_category_dropdown.set(loaded_cat)
        else:
            self.var_category_dropdown.set("")

        messagebox.showinfo(APP_TITLE, f"Loaded question ID {qid} for editing.")

    # Actions
    def preview_json(self):
        if not self._validate():
            return
        try:
            block = self._build_block()
        except Exception as e:
            messagebox.showerror(APP_TITLE, str(e))
            return
        js = json.dumps(asdict(block), indent=2, ensure_ascii=False)
        self.txt_preview.delete("1.0", "end")
        self.txt_preview.insert("1.0", js)

    def copy_json(self):
        if not self._validate():
            return
        try:
            block = self._build_block()
        except Exception as e:
            messagebox.showerror(APP_TITLE, str(e))
            return
        js = json.dumps(asdict(block), indent=2, ensure_ascii=False)
        self.clipboard_clear()
        self.clipboard_append(js)
        messagebox.showinfo(APP_TITLE, "JSON copied to clipboard.")

    def _save_block_to_path(self, path: str, block: QuestionBlock):
        # Load existing from disk (local read; no popups)
        data = []
        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    content = f.read().strip()
                    if content:
                        data = json.loads(content)
                        if not isinstance(data, list):
                            data = [data]
            except Exception as e:
                messagebox.showerror("Save", f"Failed to read existing file:\n{e}")
                return False

        # Duplicate ID detection using freshest 'data'
        new_id = block.question_id
        existing_ids = {int(b.get("question_id")) for b in data if str(b.get("question_id", "")).isdigit()}
        if new_id in existing_ids:
            resp = messagebox.askyesno(
                APP_TITLE,
                f"ID {new_id} already exists. Overwrite existing block?\nYes = Overwrite\nNo = Auto-assign a new ID and append"
            )
            if resp:
                # find exact index to overwrite
                for i, b in enumerate(data):
                    if str(b.get("question_id", "")) == str(new_id):
                        data[i] = asdict(block)
                        break
                action_msg = f"Overwrote ID {new_id}."
            else:
                auto_id = self._smallest_missing_id()
                block.question_id = auto_id
                data.append(asdict(block))
                action_msg = f"Auto-assigned new ID {auto_id} and appended."
        else:
            data.append(asdict(block))
            action_msg = f"Appended new block ID {new_id}."

        # Save
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            self.loaded_blocks = data
            self.var_total_blocks.set(len(data))
            self._refresh_category_sources()  # refresh categories after save
            messagebox.showinfo(APP_TITLE, f"Saved to: {path}\n{action_msg}")
            return True
        except Exception as e:
            messagebox.showerror("Save", f"Failed to write file:\n{e}")
            return False

    def save_json(self):
        if not self._validate():
            return
        try:
            block = self._build_block()
        except Exception as e:
            messagebox.showerror(APP_TITLE, str(e))
            return

        if self.loaded_path:
            path = self.loaded_path
        else:
            initial = os.path.abspath(DEFAULT_SAVE_FILENAME)
            path = filedialog.asksaveasfilename(title="Save / Append JSON",
                                                defaultextension=".json",
                                                initialfile=os.path.basename(initial),
                                                filetypes=[("JSON Files", "*.json"), ("All Files", "*.*")])
            if not path:
                return
            # Update state for chosen file (no popup)
            self.loaded_path = path
            self.var_json_path.set(path)

        # No reload here (prevents "Loaded ..." dialog); reading happens inside _save_block_to_path
        self._save_block_to_path(path, block)

    def reset_form_preserve(self):
        # Preserve category & JSON path; reset others
        self.var_question_id.set("")
        self.var_link.set("")
        self.var_difficulty.set(1)
        self.var_can_shuffle.set(True)
        self.txt_question.delete("1.0", "end")
        self.txt_reasoning.delete("1.0", "end")
        self.txt_preview.delete("1.0", "end")
        for r in self.choice_rows:
            r.destroy()
        self.choice_rows = []
        for _ in range(4):
            self.add_choice_row()

def main():
    app = QuestionBuilderApp()
    app.mainloop()

if __name__ == "__main__":
    main()
