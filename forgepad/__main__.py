"""Command line entry point."""
import argparse
import subprocess
import sys
import json
from .runner import run
from .core import Project, diff, clean
from .provider import Provider, DEFAULT


def confirm(label):
    return input(label + " [type yes] ").strip() == "yes"


def check(project, argv, timeout=60):
    if argv[:1] == ["--"]:
        argv = argv[1:]
    if not argv:
        raise ValueError("Provide an executable and arguments after --")
    if not confirm(f"Run UNSANDBOXED in {project.root}: {argv!r}?"):
        return None
    code, output = run(project.root, argv, timeout)
    print(output)
    project.log("check", f"exit {code} {output}")
    return code, output


def repair(project, provider, args):
    """One local checkpoint. Never store an executable command."""
    if args.action == "resume":
        row = project.db.execute("SELECT payload FROM jobs WHERE project=?", (project.key,)).fetchone()
        if not row:
            raise ValueError("No interrupted task")
        job = json.loads(row[0])
        if job["testing"] and not job.get("profile"):
            raise ValueError("Start a new debug task with cases, wasi or docker for legacy jobs")
        if args.test and args.test != job.get("profile"):
            raise ValueError("Resume uses the original sandbox profile")
        if args.redirect:
            job["task"] = clean(args.redirect)
        print("Resuming", job["file"], job["task"])
    else:
        job = dict(file=args.file, refs=args.ref, task=clean(args.task),
                   remaining=args.attempts, symbol=getattr(args,"symbol",None), testing=bool(args.test), profile=args.test)

    def checkpoint(done=False):
        if provider.remote:
            return
        with project.db:
            if done:
                project.db.execute("DELETE FROM jobs WHERE project=?", (project.key,))
            else:
                project.db.execute("INSERT OR REPLACE INTO jobs VALUES(?,?)",
                                   (project.key, json.dumps(job)))

    if not 1 <= job["remaining"] <= 5:
        raise ValueError("Start a new task with a fresh attempt budget")
    checkpoint()
    name = job["file"]
    if job["testing"]:
        from .sandbox import validator
        profile = job["profile"]
        symbol = job.get("symbol")
        from .focus import validate_scope
        validate_scope(profile,symbol)
        if profile in ("js","lua","ts","rb","wasi") and not confirm(
                f"Run up to {job['remaining']+1} WebAssembly checks on a read-only filtered snapshot?"):
            return 1
        if profile == "docker" and not confirm(
                f"Send filtered snapshots to local Docker for up to {job['remaining']+1} checks?"):
            return 1
        validate = validator(project, name, profile, args.timeout)
        tried = []
        original = current = project.read(name)
        if (not symbol and len(original) > 6000) or clean(original) != original:
            raise ValueError("Select a small non-sensitive file")
        retry = False
        while True:
            if not retry:
                issue = validate(current)
                print(profile, issue or "passed", validate.summary if profile in ("js","lua","ts","rb","wasi") else "")
                project.log("check", "exit 1 " + issue if issue else "exit 0 passed")
            if not issue:
                old, new = original, current
                break
            if not job["remaining"]:
                print("Budget exhausted. No source saved.")
                return 1
            from .focus import repair_candidate, RejectedFunction
            if project.read(name) != original:
                raise ValueError("Source changed during debugging")
            try:
                before,candidate,tokens,method = repair_candidate(
                    project,provider,args.model,name,job["task"],issue,original,current,symbol,job["refs"],tried,retry=retry)
            except RejectedFunction as exc:
                job["remaining"] -= 1
                checkpoint()
                project.log("proposal", "Rejected function", args.model, exc.tokens)
                if not provider.native or not job["remaining"] or retry:
                    raise
                print("Rejected function. Retrying within the original budget.")
                retry = True
                continue
            retry = False
            tried.append(candidate)
            print("Testing",method)
            if before != original:
                raise ValueError("Source changed during debugging")
            job["remaining"] -= 1
            checkpoint()
            print(f"{tokens} tokens, {job['remaining']} attempts left")
            project.log("proposal", "Sandbox attempt", args.model, tokens)
            if current == candidate:
                print("No progress. No source saved.")
                return 1
            current = candidate
    else:
        old, new, tokens = project.ask(provider, args.model, job["task"], name, True, job["refs"])
        print(tokens, "tokens")
    if old != new:
        print(diff(name, old, new))
        if not confirm("Apply this change?"):
            return 1
        if job["testing"]:
            validate.verify()
        project.save(name, old, new)
    checkpoint(True)
    return 0


def offline_status(model, profile):
    """Inspect local dependencies without opening a project or starting inference."""
    from .wasi import verified_archive, engine_package, ARCHIVES, SCRIPTS, TSC_HASH
    from http.client import HTTPException

    try:
        available = model in Provider(retries=0).models()
        model_status = "installed" if available else "not listed locally"
    except (OSError, HTTPException, ValueError, KeyError, TypeError, AttributeError):
        model_status = "cannot read local Ollama model list"
    problems = []
    if profile != "cases":
        try:
            files = {"rt.whl": engine_package()[1]}
            files.update(ARCHIVES if profile == "wasi" else [SCRIPTS[profile]])
            if profile == "ts":
                files["ts.js"] = TSC_HASH
            for name, digest in files.items():
                try:
                    verified_archive(name, digest)
                except (OSError, ValueError):
                    problems.append(name)
        except RuntimeError:
            problems.append("unsupported host")
    return {"model_status": model_status, "profile": profile,
            "missing_or_invalid": problems,
            "ready": model_status == "installed" and not problems}


def main():
    parser = argparse.ArgumentParser(prog="forgepad")
    parser.add_argument("--root", default=".")
    parser.add_argument("--model", default=DEFAULT)
    parser.add_argument("--timeout", type=int, default=60)
    parser.add_argument("--base", help="Compatible base URL including /v1")
    parser.add_argument("--remote", action="store_true", help="Allow HTTPS API (may cost money)")
    parser.add_argument("--max-requests", type=int, choices=range(1, 11), default=5)
    parser.add_argument("--prices", type=float, nargs=2, metavar=("INPUT", "OUTPUT"),
                        help="Estimate USD using your prices per million input and output tokens")
    parser.add_argument("--vault", action="store_true", help="Read key from optional OS keyring")
    parser.add_argument("--retries", type=int, choices=range(4), default=1)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("backup").add_argument("archive")
    restore = sub.add_parser("restore")
    restore.add_argument("archive")
    restore.add_argument("destination")
    sub.add_parser("search").add_argument("query")
    sub.add_parser("memory").add_argument("note", nargs="?")
    sub.add_parser("usage")
    sub.add_parser("container-test")
    sub.add_parser("script-test").add_argument("file")
    detect_parser = sub.add_parser("detect")
    detect_parser.add_argument("--profile", default="wasi",
                               choices=("wasi", "scripts", "js", "ts", "lua", "rb"))
    sub.add_parser("wasi-test")
    sub.add_parser("describe")
    sub.add_parser("branch")
    sub.add_parser("staged")
    sub.add_parser("store-key")
    for action in ("models", "map", "history", "summary", "gui", "status", "commit-preview"):
        sub.add_parser(action)
    sub.add_parser("locate", help="Find a Python definition without inference").add_argument("task")
    sub.add_parser("ask-project", help="Answer from a local Python definition").add_argument("task")
    ask = sub.add_parser("ask")
    ask.add_argument("task")
    ask.add_argument("--file")
    ask.add_argument("--ref", action="append", default=[])
    batch = sub.add_parser("batch", help="Propose related changes to two to four small files")
    batch.add_argument("task")
    batch.add_argument("files", nargs="+")
    edit = sub.add_parser("edit")
    edit.add_argument("file")
    edit.add_argument("task")
    edit.add_argument("--ref", action="append", default=[])
    edit.add_argument("--attempts", type=int, choices=range(1, 6), default=2)
    edit.add_argument("--test", choices=("cases","wasi","js","lua","ts","rb","docker"))
    resume = sub.add_parser("resume")
    resume.add_argument("--redirect")
    resume.add_argument("--test", choices=("cases","wasi","js","lua","ts","rb","docker"))
    debug = sub.add_parser("debug")
    debug.add_argument("--symbol",help="Python function name or script line span e.g. L5-12")
    debug.add_argument("file")
    debug.add_argument("task")
    debug.add_argument("--attempts", type=int, choices=range(1,6), default=2)
    debug.add_argument("--ref", action="append", default=[])
    debug.add_argument("--test", choices=("cases","wasi","js","lua","ts","rb","docker"), default="cases")
    sub.add_parser("undo").add_argument("file")
    sub.add_parser("check").add_argument("argv", nargs=argparse.REMAINDER)
    status = sub.add_parser("offline-status", help="Check local model and runtime files without inference")
    status.add_argument("--profile", default="wasi", choices=("cases","wasi","js","lua","ts","rb"))
    args = parser.parse_args()
    if args.action == "offline-status":
        if args.base is not None or args.remote or args.vault:
            parser.error("offline-status only uses local Ollama without credentials")
        result = offline_status(args.model, args.profile)
        print(json.dumps(result))
        return 0 if result["ready"] else 1
    provider = Provider(args.base, args.remote, args.retries)
    if args.prices is not None:
        provider.estimate_usd(*args.prices)  # Validate before any network call.
    provider.vault = args.vault
    provider.calls_left = args.max_requests
    if args.action == "store-key":
        if not provider.remote or not confirm(f"Store a credential for {provider.base} in your keyring?"):
            return 1
        import getpass
        import keyring
        keyring.set_password("Forgepad", provider.base, getpass.getpass("Provider key: "))
        return 0
    if provider.remote and args.action == "resume":
        raise ValueError("Resume is local only")
    if provider.remote and args.action in ("models", "ask", "edit", "batch", "debug", "describe"):
        if not confirm(f"Allow potentially BILLABLE calls to {provider.base} for this task, "
                       "including file names, instructions, selected text and test output?"):
            return 1
    if args.action == "models":
        print(*provider.models(), sep="\n")
        return 0
    if args.action == "describe":
        print(json.dumps(provider.describe(args.model), indent=2))
        return 0
    if args.action == "gui":
        from .desktop import launch
        if args.base:
            raise ValueError("Desktop uses local Ollama only")
        launch(args.root, args.model)
        return 0
    if args.action == "restore":
        from .backup import restore
        if not confirm("Restore trusted source archive into a new folder?"):
            return 1
        print("Restored files:", restore(args.archive, args.destination))
        return 0
    if args.action in ("ask-project", "locate"):
        from .sdk import Client
        if not provider.native:
            raise ValueError("Project questions require native Ollama")
        with Client(args.root, model=args.model) as client:
            lookup = client.locate if args.action == "locate" else client.ask_project
            answer, location = lookup(args.task)
            print(answer, f"\n[Source {location}]")
        return 0
    project = Project(args.root)
    try:
        if args.action == "script-test":
            from .scripts import script_validator
            profile = args.file.rsplit(".",1)[-1]
            if not confirm(f"Run {args.file} and its paired {profile} tests in WebAssembly?"):
                return 1
            validate = script_validator(project,args.file,profile,args.timeout)
            issue = validate(project.read(args.file))
            print(issue or "Script passed",validate.summary)
            return int(bool(issue))
        if args.action == "detect":
            if args.profile != "wasi":
                from .script_detection import scan

                def allow_scan(root, count):
                    return confirm(f"Run {count} isolated script suites under {root} in WebAssembly?")

                results = scan(project, args.profile, allow_scan, args.timeout)
                for row in results:
                    status = "INCOMPLETE" if not row.checks else "FAIL" if row.issue else "PASS"
                    print(f"{status} {row.path} ({row.test}, {row.checks} checks)")
                    if row.issue:
                        print(row.issue)
                    for hit in row.findings:
                        print(f"  case {hit.case} ({row.test}:{hit.test_line}) "
                              f"calls {hit.symbol} at {row.path}:{hit.line} (candidate)")
                return int(any(row.issue for row in results))
            from .detection import detect
            if not confirm("Trace one unittest suite in read-only Python WebAssembly?"):
                return 1
            issue, findings = detect(project, args.timeout)
            if not issue:
                print("WASI tests passed")
                return 0
            print(issue)
            print("Likely failure locations" if findings else "No supported function identified")
            for item in findings:
                print(f"{item.path}:{item.line} {item.symbol} "
                      f"({item.failures} failing, {item.passes} passing)"
                      + (" traceback" if item.traceback else ""))
            return 1
        if args.action == "wasi-test":
            from .wasi import wasi_validator
            if not confirm("Run unittest on a read-only snapshot in WebAssembly?"):
                return 1
            validate = wasi_validator(project, None, args.timeout)
            issue = validate(None)
            print(issue or "WASI tests passed", validate.summary)
            return int(bool(issue))
        if args.action == "container-test":
            from .container_check import check_container
            if not confirm("Send filtered project snapshot to your trusted Docker daemon and run unittest?"):
                return 1
            return check_container(project)
        elif args.action == "backup":
            from .backup import export
            if not confirm("Export plaintext source, notes, checkpoints and chat outside the project?"):
                return 1
            count, skipped = export(project, args.archive)
            print("Source files:", count, "Skipped after filtering:", skipped)
        elif args.action == "memory":
            print(project.memory(args.note))
        elif args.action == "usage":
            for model, calls, tokens in project.db.execute(
                    "SELECT model,count(*),sum(tokens) FROM events WHERE project=? "
                    "AND role IN ('proposal','assistant') GROUP BY model", (project.key,)):
                print(model, calls, "responses,", tokens, "reported tokens")
        elif args.action == "search":
            from .index import ranked
            for score, name, symbols, imports in ranked(project, args.query):
                print(-score, name, symbols, imports)
        elif args.action == "map":
            print(*project.outline(), sep="\n")
        elif args.action == "commit-preview":
            out = subprocess.check_output(["git", "-c", "core.fsmonitor=false", "diff", "--cached",
                    "--no-ext-diff", "--no-textconv", "--stat", "--patch"], cwd=project.root)
            print(clean(out[:32000].decode(errors="replace")))
            if len(out) > 32000:
                print("Preview truncated")
        elif args.action in ("branch", "staged"):
            command = ["branch", "--show-current"] if args.action == "branch" else [
                "diff", "--cached", "--stat", "--no-ext-diff", "--no-textconv"]
            print(clean(subprocess.check_output(["git", "-c", "core.fsmonitor=false", *command],
                        cwd=project.root).decode(errors="replace")))
        elif args.action == "status":
            return subprocess.call(["git", "-c", "core.fsmonitor=false", "status", "--short"],
                                   cwd=project.root)
        elif args.action == "summary":
            print(project.summary())
        elif args.action == "history":
            for role, body, model, tokens in project.history():
                print(f"[{role} {model} {tokens}]\n{body}")
        elif args.action == "ask":
            _, answer, usage = project.ask(provider, args.model, args.task, args.file,
                                           references=args.ref)
            print(answer, f"\n[{usage} tokens]")
        elif args.action == "batch":
            if not 2 <= len(args.files) <= 4:
                raise ValueError("Choose 2 to 4 files")
            paths = {project.path(name) for name in args.files}
            if len(paths) != len(args.files):
                raise ValueError("Duplicate paths")
            for target in args.files:
                refs = [f for f in args.files if f != target and project.path(f).exists()]
                task = args.task + f"\nOnly return the updated file {target} for this step."
                old, new, tokens = project.ask(provider, args.model, task, target, True, refs)
                print(f"[{target}, {tokens} tokens]", diff(target, old, new), sep="\n")
                if old != new and confirm(f"Apply to {target}?"):
                    project.save(target, old, new)
        elif args.action == "check":
            result = check(project, args.argv, args.timeout)
            return result[0] if result else 1
        elif args.action == "undo":
            old, new = project.undo_pair(args.file)
            print(diff(args.file, old, new))
            if confirm("Delete newly created file?" if new is None else "Restore previous version?"):
                project.save(args.file, old, new)
            else:
                return 1
        elif args.action in ("edit", "debug", "resume"):
            return repair(project, provider, args)
    finally:
        if provider.rate:
            print("Rate limits", provider.rate)
        if args.prices is not None:
            estimate = provider.estimate_usd(*args.prices)
            if estimate is not None:
                print(f"Estimated reported text cost: USD {estimate:.8f} (not a cap)")
            else:
                print("Cost unavailable. No token breakdown reported.")
        project.db.close()
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit("Interrupted. For local edits, use resume [--redirect TASK] and repeat --test.")
    except Exception as exc:
        sys.exit(f"Forgepad: {exc}")
