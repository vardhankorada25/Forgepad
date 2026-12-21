"""Portable source and project data snapshots. Restore only into a fresh directory."""
import hashlib
import json
from pathlib import Path
import zipfile

from .core import Project, safe_name, clean

TABLES = {"events": "role,body,model,tokens", "snapshots": "path,before,after",
          "jobs": "payload", "memory": "note"}
LIMIT = 64 * 1024 * 1024


def export(project, output):
    output = Path(output).resolve()
    if output.is_relative_to(project.root):
        raise ValueError("Choose a path outside your project")
    data = {"version": 1, "files": {}, "skipped": []}
    for table, columns in TABLES.items():
        data[table] = project.db.execute(
            f"SELECT {columns} FROM {table} WHERE project=? ORDER BY rowid", (project.key,)).fetchall()
    names = project.files()
    if len(names) == 3000:
        raise ValueError("File list may be incomplete. Make a full independent backup.")
    total = 0
    with zipfile.ZipFile(output, "x", zipfile.ZIP_DEFLATED) as archive:
        for name in names:
            try:
                contents = project.read(name)
                if contents is None or clean(contents) != contents:
                    raise ValueError
            except (ValueError, OSError):
                data["skipped"].append(name)
                continue
            raw = contents.encode()
            total += len(raw)
            if total > LIMIT:
                raise ValueError("Source exceeds backup limit")
            archive.writestr("src/" + name, raw)
            data["files"][name] = hashlib.sha256(raw).hexdigest()
        manifest = json.dumps(data).encode()
        if len(manifest) + total > LIMIT:
            raise ValueError("History exceeds backup limit")
        archive.writestr("project.json", manifest)
    return len(data["files"]), data["skipped"]


def restore(archive_path, destination, state=None):
    target = Path(destination).absolute()
    if target.exists() or target.is_symlink():
        raise ValueError("Restore requires a new directory")
    with zipfile.ZipFile(archive_path) as archive:
        if sum(i.file_size for i in archive.infolist()) > LIMIT:
            raise ValueError("Invalid archive size")
        data = json.loads(archive.read("project.json"))
        if data["version"] != 1 or len(data["files"]) > 3000:
            raise ValueError("Unsupported archive")
        files = {}
        for name, digest in data["files"].items():
            if not safe_name(name) or "\\" in name:
                raise ValueError("Invalid archive path")
            raw = archive.read("src/" + name)
            if len(raw) > 100000 or hashlib.sha256(raw).hexdigest() != digest:
                raise ValueError("Damaged backup")
            files[name] = raw
    target.mkdir()
    project = Project(target, state)
    try:
        with project.db:
            for table, columns in TABLES.items():
                if project.db.execute(f"SELECT 1 FROM {table} WHERE project=?", (project.key,)).fetchone():
                    raise ValueError("Destination already has project data")
                marks = ",".join("?" for _ in columns.split(","))
                project.db.executemany(f"INSERT INTO {table}(project,{columns}) VALUES(?,{marks})",
                                       ((project.key, *row) for row in data[table]))
            for name, raw in files.items():
                path = project.path(name)
                path.parent.mkdir(parents=True, exist_ok=True)
                with path.open("xb") as f:
                    f.write(raw)
    finally:
        project.db.close()
    return len(files)
