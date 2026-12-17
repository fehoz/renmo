"""renmo - batch file renamer with live preview, conflict checking and undo."""
import json
import os
import re
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

APP = "renmo"
CASES = ("keep", "lower", "UPPER", "Title")
NUMBERING = ("off", "prefix", "suffix")


def config_dir():
    """Return (and create) the per-user config directory for this app."""
    if os.name == "nt":
        base = os.environ.get("APPDATA", os.path.expanduser("~"))
    else:
        base = os.path.join(os.path.expanduser("~"), ".config")
    path = os.path.join(base, APP)
    os.makedirs(path, exist_ok=True)
    return path


def new_name(name, index, rules):
    """Apply the rules to one file name (extension is never touched). Raises re.error on bad regex."""
    stem, ext = os.path.splitext(name)
    if rules.get("find"):
        if rules.get("regex"):
            stem = re.sub(rules["find"], rules.get("replace", ""), stem)
        else:
            stem = stem.replace(rules["find"], rules.get("replace", ""))
    case = rules.get("case", "keep")
    stem = {"lower": stem.lower(), "UPPER": stem.upper(), "Title": stem.title()}.get(case, stem)
    mode = rules.get("numbering", "off")
    if mode != "off":
        number = "%0*d" % (rules.get("pad", 1), rules.get("start", 1) + index * rules.get("step", 1))
        stem = number + "_" + stem if mode == "prefix" else stem + "_" + number
    return rules.get("prefix", "") + stem + rules.get("suffix", "") + ext


def plan(names, rules, existing=()):
    """Return [(old, new, status)] where status is ok, same, empty, bad or conflict."""
    results = [(old, new_name(old, i, rules)) for i, old in enumerate(names)]
    counts = {}
    for _, new in results:
        counts[new] = counts.get(new, 0) + 1
    staying = set(existing) - set(names)
    rows = []
    for old, new in results:
        if new == old:
            status = "same"
        elif not new or new in (".", ".."):
            status = "empty"
        elif os.sep in new or (os.altsep and os.altsep in new):
            status = "bad"
        elif counts[new] > 1 or new in staying:
            status = "conflict"
        else:
            status = "ok"
        rows.append((old, new, status))
    return rows


def apply_renames(folder, pairs):
    """Rename via temporary names so swaps and chains work. Returns the pairs done."""
    stamp = "renmo-tmp-%d-" % os.getpid()
    for n, (old, _) in enumerate(pairs):
        os.rename(os.path.join(folder, old), os.path.join(folder, "%s%d" % (stamp, n)))
    for n, (_, new) in enumerate(pairs):
        os.rename(os.path.join(folder, "%s%d" % (stamp, n)), os.path.join(folder, new))
    return pairs


class Renmo(ttk.Frame):
    def __init__(self, root):
        super().__init__(root, padding=8)
        self.pack(fill="both", expand=True)
        self.root = root
        self.log_file = os.path.join(config_dir(), "last_batch.json")
        self.folder = ""
        self.rows = []
        self.vars = {k: tk.StringVar() for k in ("find", "replace", "prefix", "suffix")}
        self.vars.update(start=tk.StringVar(value="1"), step=tk.StringVar(value="1"), pad=tk.StringVar(value="2"),
                         case=tk.StringVar(value="keep"), numbering=tk.StringVar(value="off"))
        self.regex = tk.BooleanVar()
        self.status = tk.StringVar(value="Choose a folder to begin.")
        self.build()
        for var in list(self.vars.values()) + [self.regex]:
            var.trace_add("write", lambda *_: self.preview())
        root.bind("<Control-o>", lambda e: self.choose())
        root.bind("<Control-Return>", lambda e: self.apply())
        root.bind("<Control-z>", lambda e: self.undo())

    def build(self):
        top = ttk.Frame(self)
        top.pack(fill="x")
        ttk.Button(top, text="Choose folder...", command=self.choose).pack(side="left")
        ttk.Button(top, text="Undo last batch", command=self.undo).pack(side="right")
        ttk.Button(top, text="Apply", command=self.apply).pack(side="right", padx=6)
        grid = ttk.LabelFrame(self, text="Rules", padding=6)
        grid.pack(fill="x", pady=6)
        fields = [("Find", "find"), ("Replace", "replace"), ("Prefix", "prefix"), ("Suffix", "suffix")]
        for n, (label, key) in enumerate(fields):
            ttk.Label(grid, text=label).grid(row=n // 2, column=(n % 2) * 2, sticky="e", padx=4, pady=2)
            ttk.Entry(grid, textvariable=self.vars[key], width=24).grid(row=n // 2, column=(n % 2) * 2 + 1, pady=2)
        ttk.Checkbutton(grid, text="Regex", variable=self.regex).grid(row=0, column=4, padx=6)
        ttk.Label(grid, text="Case").grid(row=2, column=0, sticky="e")
        ttk.Combobox(grid, textvariable=self.vars["case"], values=CASES, state="readonly", width=8).grid(row=2, column=1, sticky="w")
        ttk.Label(grid, text="Numbering").grid(row=2, column=2, sticky="e")
        num = ttk.Frame(grid)
        num.grid(row=2, column=3, sticky="w")
        ttk.Combobox(num, textvariable=self.vars["numbering"], values=NUMBERING, state="readonly", width=7).pack(side="left")
        for key in ("start", "step", "pad"):
            ttk.Label(num, text=key).pack(side="left", padx=(6, 1))
            ttk.Spinbox(num, from_=0, to=999999, textvariable=self.vars[key], width=4).pack(side="left")
        cols = ("old", "new", "state")
        self.tree = ttk.Treeview(self, columns=cols, show="headings", height=14)
        for col, width in zip(cols, (280, 280, 80)):
            self.tree.heading(col, text=col.capitalize())
            self.tree.column(col, width=width)
        self.tree.tag_configure("conflict", foreground="#b00020")
        self.tree.tag_configure("same", foreground="#888888")
        self.tree.pack(fill="both", expand=True)
        ttk.Label(self, textvariable=self.status).pack(fill="x", pady=(6, 0))

    def rules(self):
        def number(key, default):
            try:
                return max(0, int(self.vars[key].get()))
            except ValueError:
                return default
        data = {k: self.vars[k].get() for k in ("find", "replace", "prefix", "suffix", "case", "numbering")}
        data.update(regex=self.regex.get(), start=number("start", 1), step=number("step", 1), pad=number("pad", 1))
        return data

    def choose(self):
        path = filedialog.askdirectory()
        if path:
            self.folder = path
            self.preview()

    def preview(self):
        self.tree.delete(*self.tree.get_children())
        if not self.folder:
            return
        names = sorted(n for n in os.listdir(self.folder) if os.path.isfile(os.path.join(self.folder, n)))
        try:
            self.rows = plan(names, self.rules(), os.listdir(self.folder))
        except re.error as exc:
            self.rows = []
            self.status.set("Bad regular expression: %s" % exc)
            return
        for old, new, state in self.rows:
            self.tree.insert("", "end", values=(old, new, state), tags=(state,))
        todo = sum(1 for r in self.rows if r[2] == "ok")
        bad = sum(1 for r in self.rows if r[2] in ("conflict", "empty", "bad"))
        self.status.set("%d file(s) to rename, %d problem(s)." % (todo, bad))

    def apply(self):
        pairs = [(o, n) for o, n, s in self.rows if s == "ok"]
        if not pairs or any(s in ("conflict", "empty", "bad") for _, _, s in self.rows):
            self.status.set("Nothing to apply, or conflicts need fixing first.")
            return
        if not messagebox.askyesno("renmo", "Rename %d file(s)?" % len(pairs)):
            return
        try:
            apply_renames(self.folder, pairs)
        except OSError as exc:
            self.status.set("Rename failed: %s" % exc)
            return
        with open(self.log_file, "w", encoding="utf-8") as handle:
            json.dump({"folder": self.folder, "pairs": pairs}, handle)
        self.preview()
        self.status.set("Renamed %d file(s). Undo is available." % len(pairs))

    def undo(self):
        try:
            with open(self.log_file, encoding="utf-8") as handle:
                log = json.load(handle)
            back = [(new, old) for old, new in log["pairs"]]
            apply_renames(log["folder"], back)
        except (OSError, ValueError, KeyError) as exc:
            self.status.set("Cannot undo: %s" % exc)
            return
        os.remove(self.log_file)
        self.folder = log["folder"]
        self.preview()
        self.status.set("Restored %d name(s)." % len(back))


def main():
    root = tk.Tk()
    root.title("renmo")
    root.minsize(700, 520)
    Renmo(root)
    root.mainloop()


if __name__ == "__main__":
    main()
