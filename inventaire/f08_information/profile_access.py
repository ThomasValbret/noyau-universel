"""Read-only selection and checked staging of explicitly selected reserve profiles.

A profile is content, never a provider of authoritative game state. Staging
preserves historical import paths in a caller-owned temporary directory; it
does not execute anything or provide a security sandbox.
"""
import ast
import hashlib
import json
from pathlib import Path, PurePosixPath


ROOT = Path(__file__).resolve().parents[2]


def _relative(value):
    if not isinstance(value, str) or not value or "\\" in value:
        raise ValueError("invalid relative path")
    path = PurePosixPath(value)
    if path.is_absolute() or ".." in path.parts or path.as_posix() != value or value == ".":
        raise ValueError("invalid relative path")
    return path


def _inside(root, value):
    root = Path(root).resolve()
    path = (root / _relative(value)).resolve()
    if not path.is_relative_to(root):
        raise ValueError("path leaves root")
    return path


def _json(root, path):
    return json.loads(_inside(root, path).read_text(encoding="utf-8"))


def entries(*, genre=None, universe=None, family=None, root=ROOT):
    """Generic entries by default. Specialized entries require explicit universe.

    Genre restricts selected entries; naming a genre never activates a world.
    References and executable modules retain their distinct statuses.
    """
    index = _json(root, "inventaire/index.json")
    result, seen = [], set()
    for item in index["families"]:
        if family is not None and family != item["family"]:
            continue
        data = _json(root, item["index"])
        if data["family"] != item["family"] or len(data["entries"]) != item["count"]:
            raise ValueError("family index mismatch")
        for record in data["entries"]:
            key = record["id"]
            if key in seen:
                raise ValueError("duplicate inventory id")
            seen.add(key)
            selected = record["universe"] is None or (
                universe is not None and record["universe"] == universe)
            genres = record["world_genres"]
            if selected and (genre is None or "all" in genres or genre in genres):
                result.append(record)
    return tuple(result)


def git_blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data,
                        usedforsecurity=False).hexdigest()


def verified_sources(manifest, *, root=ROOT):
    """Return original bytes by source path; reject any missing or changed file."""
    if manifest["schema"] != "reserve-profile/v1":
        raise ValueError("unknown profile schema")
    result = {}
    for item in manifest["files"]:
        path = _relative(item["source"]).as_posix()
        if path in result:
            raise ValueError("duplicate source")
        data = _inside(root, item["path"]).read_bytes()
        if git_blob(data) != item["blob"]:
            raise ValueError("source changed: " + path)
        result[path] = data
    return result


def stage_runtime(manifest, directory, *, root=ROOT):
    """Copy verified runtime members into an existing empty directory."""
    directory = Path(directory).resolve()
    if not directory.is_dir() or any(directory.iterdir()):
        raise ValueError("staging directory must be empty")
    data = verified_sources(manifest, root=root)
    for item in manifest["files"]:
        if item["runtime"] is True:
            path = _inside(directory, item["source"])
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data[item["source"]])
    return directory


def literal_tables(source, names):
    """Read exactly one initial top-level literal assignment per named table.

    No imports, calls, name resolution, or subsequent mutation are evaluated.
    """
    tree = ast.parse(source)
    result = {}
    for name in names:
        matches = [node.value for node in tree.body if isinstance(node, ast.Assign)
                   and any(isinstance(t, ast.Name) and t.id == name for t in node.targets)]
        if len(matches) != 1:
            raise ValueError("expected one literal declaration: " + name)
        result[name] = ast.literal_eval(matches[0])
    return result
