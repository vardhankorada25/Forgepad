"""Local desktop. All Tk operations run on the main thread."""
import difflib
from .languages import syntax
import keyword
import queue
import re
import threading
from .sdk import Client
from concurrent.futures import ThreadPoolExecutor
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
from tkinter.scrolledtext import ScrolledText
from .core import Project, diff, clean
from .provider import Provider

BG, PANEL, FG, DIM, ACCENT = "#10151d", "#19212d", "#edf3fa", "#a8bdd3", "#74e5bd"


def launch(folder, model):
    root = tk.Tk()
    root.title("Forgepad   /   Local workspace")
    root.geometry("1160x740")
    root.minsize(840, 540)
    root.configure(bg=BG)
    pool = ThreadPoolExecutor(1)
    project = Project(folder)
    provider = Provider()
    name, original = None, None
    busy = False
    stop = threading.Event()
    parts = queue.SimpleQueue()
    provider.cancelled = stop
    provider.on_chunk = parts.put
    recent = []
    drafts = {}

    def highlight(event=None):
        editor.tag_remove("keyword", "1.0", "end")
        if name and (name.endswith(".py") or syntax(name)):
            words = syntax(name)[0] if syntax(name) else keyword.kwlist
            for match in re.finditer(r"\b\w+\b", editor.get("1.0", "end-1c")):
                if match.group() in words:
                    editor.tag_add("keyword", f"1.0+{match.start()}c", f"1.0+{match.end()}c")

    def filter_files(*_):
        listing.delete(0, "end")
        for file in all_files:
            if query.get().lower() in file.lower():
                listing.insert("end", file)

    def button(parent, text, fn, primary=False):
        widget = tk.Button(parent, text=text, command=fn, relief="flat", bd=0,
                           bg=ACCENT if primary else PANEL, fg=BG if primary else FG,
                           font=("Segoe UI", 10, "bold"), padx=12, pady=6)
        widget.pack(side="left", padx=3)
        return widget

    def label(parent, text):
        return tk.Label(parent, text=text, bg=BG, fg=DIM, anchor="w",
                        font=("Segoe UI", 10, "bold"), pady=8)

    def area(parent, height=10, wrap="word"):
        return ScrolledText(parent, bg=PANEL, fg=FG, insertbackground=ACCENT,
                            selectbackground="#375d72", font=("Consolas", 11),
                            height=height, width=20, relief="flat", padx=10, pady=10, wrap=wrap)

    def replace(box, text):
        box.delete("1.0", "end")
        box.insert("1.0", text)

    def show(text):
        log.configure(state="normal")
        log.insert("end", text + "\n\n")
        log.see("end")
        log.configure(state="disabled")

    def buffer():
        text = editor.get("1.0", "end-1c").replace("\r\n", "\n")
        if original and "\r\n" in original:
            return text.replace("\n", "\r\n")
        return text

    def dirty():
        return name and buffer() != (original or "")

    def guard():
        return not busy and (not (dirty() or drafts) or
            messagebox.askyesno("Unsaved changes", "Discard all unsaved tabs?"))

    def select(file=None, reset=False):
        nonlocal name, original
        if busy:
            return
        if not reset and dirty():
            drafts[name] = (original, buffer())
        if reset:
            drafts.pop(name, None)
        if file in drafts:
            value, text = drafts.pop(file)
        else:
            value = text = project.read(file) if file else None
        name, original = file, value
        heading.config(text=file or "Select a file")
        replace(editor, (text or "").replace("\r\n", "\n"))
        highlight()
        if file:
            if file in recent:
                recent.remove(file)
            recent.insert(0, file)
            recent[:] = [x for i,x in enumerate(recent) if i < 4 or x in drafts]
        for child in tabs.winfo_children():
            child.destroy()
        for item in recent:
            button(tabs, ("* " if item in drafts else "") + item.split("/")[-1][:14], lambda f=item: select(f), item==file)

    def open_file(event=None):
        if listing.curselection() and not busy:
            select(listing.get(listing.curselection()[0]))

    def refresh():
        all_files[:] = project.files()
        filter_files()
        title.config(text=project.root.name)
        log.config(state="normal")
        replace(log, "")
        for role, body, _, _ in project.history(8):
            if role != "proposal":
                show(role.upper() + "\n" + body)
        log.config(state="disabled")

    def switch():
        nonlocal project
        if guard() and (folder := filedialog.askdirectory()):
            next_project = Project(folder)
            project.db.close()
            project = next_project
            recent.clear()
            drafts.clear()
            query.set("")
            select(reset=True)
            refresh()

    def review(before, after):
        if not name or before == after:
            status.config(text="No change")
            return
        dialog = tk.Toplevel(root, bg=BG)
        dialog.title("Review   /   " + name)
        dialog.geometry("990x590")
        views = ttk.Notebook(dialog)
        views.pack(fill="both", expand=True, padx=12, pady=12)
        split = tk.Frame(views, bg=BG)
        views.add(split, text=" Before   /   Proposed ")
        left_view, right_view = area(split), area(split)
        for box in (left_view, right_view):
            box.pack(side="left", fill="both", expand=True, padx=2)
            box.tag_config("change", foreground=ACCENT if box is right_view else "#ffa8a1")
        a, b = (before or "").splitlines(), (after or "").splitlines()
        for kind, i, j, x, y in difflib.SequenceMatcher(None,a,b).get_opcodes():
            count = max(j-i,y-x)
            for box, lines in ((left_view,a[i:j]),(right_view,b[x:y])):
                box.insert("end", "\n".join(lines+[""]*(count-len(lines)))+"\n",
                           "change" if kind != "equal" else "")
        unified = tk.Frame(views)
        views.add(unified, text=" Unified diff ")
        view = area(unified)
        view.pack(fill="both", expand=True)
        view.insert("end", diff(name, before, after))
        for box in (view,left_view,right_view):
            box.config(state="disabled")

        def apply():
            project.save(name, before, after)
            dialog.destroy()
            select(name if after is not None else None, reset=True)
            status.config(text="Saved")
            refresh()
        button(dialog, "Delete file" if after is None else "Apply changes", apply, True)
        button(dialog, "Reject", dialog.destroy)
        dialog.grab_set()

    def debug():
        nonlocal busy
        if busy or not name:
            return
        if dirty() or drafts:
            raise ValueError("Save all edits before debugging")
        target, folder, chosen = name, project.root, models.get()
        profile = sandbox.get()
        symbol = None
        if profile == "wasi" and len(original or "") > 6000:
            symbol = simpledialog.askstring("Function repair", "Which top-level function should Forgepad edit?")
            if not symbol:
                return
        mode = "read-only WebAssembly unittest snapshot" if profile == "wasi" else "forgepad.cases.json"
        if profile in ("js","lua","ts","rb"):
            mode = f"WebAssembly with forgepad.test.{profile}"
            symbol = simpledialog.askstring("Script scope", "Line range such as L5-12, or blank for whole file")
            if symbol is None:
                return
            symbol = symbol.strip() or None
        task = prompt.get("1.0", "end-1c").strip() or "Correct this code to pass the tests."
        if not messagebox.askyesno("Sandbox debug",
                f"Check {target} using {mode} and up to two local suggestions?"):
            return
        def worker():
            with Client(folder, model=chosen) as client:
                result = client.debug(target, task, cancelled=stop, profile=profile, symbol=symbol,
                                    approve_wasi=lambda path, n: profile in ("js","lua","ts","rb","wasi") and path == folder and n <= 3)
                return result,client.repair_method
        stop.clear()
        busy = True
        editor.configure(state="disabled")
        status.config(text=f"Checking {profile}…")
        future = pool.submit(worker)
        def finish():
            nonlocal busy
            if not future.done():
                root.after(100, finish)
                return
            busy = False
            editor.configure(state="normal")
            status.config(text="Ready")
            if stop.is_set():
                show("Debug cancelled")
                return
            result,method = future.result()
            if result:
                show(f"{profile.upper()} PASSED ({method})   /   {result.tokens} tokens. Review before saving.")
                review(result.before, result.after)
            else:
                show("All tests already pass.")
        finish()

    def send(edit):
        nonlocal busy
        task = prompt.get("1.0", "end-1c").strip()
        if busy or not task:
            return
        if edit and not name:
            raise ValueError("Select a file first")
        if buffer() != (original or ""):
            raise ValueError("Save your changes first")
        busy = True
        stop.clear()
        while not parts.empty():
            parts.get()
        editor.config(state="disabled")
        status.config(text="Generating locally…")
        target, chosen, path = name, models.get(), project.root
        show("YOU\n" + task)
        if not edit:
            show("ASSISTANT")
        replace(prompt, "")

        def worker():
            session = Project(path)
            try:
                return session.ask(provider, chosen, task, target, edit)
            finally:
                session.db.close()
        future = pool.submit(worker)

        def poll():
            nonlocal busy
            chunks = []
            while not parts.empty():
                chunks.append(parts.get())
            if chunks and not edit and not stop.is_set():
                log.config(state="normal")
                log.insert("end", clean("".join(chunks)))
                log.see("end")
                log.config(state="disabled")
            if not future.done():
                root.after(120, poll)
                return
            busy = False
            editor.config(state="normal")
            status.config(text="Ready")
            if stop.is_set():
                status.config(text="Cancelled")
                show("[Cancelled]")
                return
            old, answer, tokens = future.result()
            status.config(text=f"{tokens} tokens")
            if edit:
                review(old, answer)
            else:
                show("")
        poll()

    root.report_callback_exception = lambda kind, exc, tb: messagebox.showerror("Forgepad", str(exc))
    top = tk.Frame(root, bg=BG)
    top.pack(fill="x", padx=12, pady=10)
    label(top, "  FORGEPAD    /    LOCAL   ").pack(side="left")
    button(top, "Open folder", switch)
    sandbox = ttk.Combobox(top, width=7, state="readonly", values=("cases","wasi","js","lua","ts","rb"))
    sandbox.set("cases")
    sandbox.pack(side="left", padx=4)
    button(top, "Sandbox debug", debug)
    models = ttk.Combobox(top, width=25, state="readonly")
    models.set(model)
    models.pack(side="right", padx=6)
    status = label(top, "Ready")
    status.pack(side="right")
    panes = tk.PanedWindow(root, bg=BG, sashwidth=9, bd=0)
    panes.pack(fill="both", expand=True, padx=12, pady=(0,12))
    left, center, right = [tk.Frame(panes, bg=BG) for _ in range(3)]
    for pane, width in zip((left, center, right), (190, 530, 380)):
        panes.add(pane, width=width, minsize=130)
    title = label(left, "")
    title.pack(fill="x")
    all_files = []
    query = tk.StringVar()
    search = tk.Entry(left, textvariable=query, bg=PANEL, fg=FG, insertbackground=FG,
                      relief="flat", font=("Segoe UI", 10))
    search.pack(fill="x", pady=(0,6), ipady=5)
    query.trace_add("write", filter_files)
    listing = tk.Listbox(left, bg=PANEL, fg=FG, selectbackground="#315b62",
                         font=("Segoe UI", 10), relief="flat", bd=0, exportselection=False)
    listing.pack(fill="both", expand=True)
    listing.bind("<<ListboxSelect>>", open_file)
    heading = label(center, "")
    heading.pack(fill="x")
    tabs = tk.Frame(center, bg=BG)
    tabs.pack(fill="x", pady=(0,5))
    editor = area(center, wrap="char")
    editor.tag_config("keyword", foreground=ACCENT)
    editor.bind("<KeyRelease>", highlight)
    editor.pack(fill="both", expand=True)
    actions = tk.Frame(center, bg=BG)
    actions.pack(fill="x", pady=(8,0))
    save = lambda: not busy and review(original, buffer())
    button(actions, "Review save", save)
    button(actions, "Undo…", lambda: name and not busy and not dirty() and review(*project.undo_pair(name)))
    button(actions, "Detach", lambda: select())
    label(right, "Conversation").pack(fill="x")
    log = area(right)
    log.pack(fill="both", expand=True)
    prompt = area(right, 4)
    prompt.pack(fill="x", pady=8)
    bar = tk.Frame(right, bg=BG)
    bar.pack(fill="x")
    button(bar, "Ask", lambda: send(False))
    button(bar, "Propose edit", lambda: send(True), True)
    button(bar, "Stop", stop.set)
    root.bind("<Control-Tab>", lambda event: select(recent[1]) if len(recent)>1 else None)
    root.bind("<Control-p>", lambda event: search.focus_set())
    root.bind("<Escape>", lambda event: stop.set())
    root.bind("<Control-s>", lambda event: save())
    root.bind("<Control-Return>", lambda event: send(False))
    root.protocol("WM_DELETE_WINDOW", lambda: guard() and root.destroy())
    select()
    refresh()
    try:
        models["values"] = provider.models()
    except OSError:
        status.config(text="Start Ollama")
    root.mainloop()
    pool.shutdown()
    project.db.close()
