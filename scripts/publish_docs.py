"""Fast-forward only the two documentation branches without checking either out."""
import argparse
import subprocess
from pathlib import Path

from weekly_report import URL

WORKFLOW = ".github/workflows/readme-gallery.yml"


def git(*args, data=None):
    return subprocess.check_output(["git", *args], input=data).decode().strip()


def blob(data):
    return git("hash-object", "-w", "--stdin", data=data)


def tree(files, folders=None):
    entries = [f"100644 blob {oid}\t{name}\n" for name, oid in files.items()]
    entries.extend(f"040000 tree {oid}\t{name}\n" for name, oid in (folders or {}).items())
    return git("mktree", data="".join(entries).encode())


def remote(branch):
    return git("for-each-ref", "--format=%(objectname)", f"refs/remotes/origin/{branch}")


def publish(branch, contents, title):
    if branch not in {"weekly-reports", "old"}:
        raise ValueError(branch)
    parent = remote(branch)
    if parent and git("rev-parse", parent + "^{tree}") == contents:
        print(f"{branch} is current")
        return
    args = ["-p", parent] if parent else []
    commit = git("commit-tree", contents, *args, "-m", title)
    git("push", "origin", f"{commit}:refs/heads/{branch}")


def archive():
    # Replay first-parent changes from installation. Re-runs can recover skipped push events.
    install = git("log", "--first-parent", "--diff-filter=A", "--reverse",
                  "--format=%H", "--", WORKFLOW).splitlines()[0]
    changes = git("log", "--first-parent", "--reverse", "--format=%H", f"{install}^..HEAD",
                  "--", "README.md", "docs/readme-gallery").splitlines()
    if not changes:
        return
    old = remote("old")
    index = ["# Архив README", "", "Каждый номер хранит редакцию до принятия следующего изменения.",
             "В исходном коммите доступны все относительные ссылки.", ""]
    snapshots = {}
    for number, change in enumerate(changes, 1):
        parent = git("rev-parse", f"{change}^1")
        key = f"{number:04d}"
        # Reuse the original Git objects, including relative documentation and image links.
        rows = git("ls-tree", parent, "--", "README.md", "CONTRIBUTING.md", "GITHUB_SETUP.md",
                   "docs", "examples", "run-linux.sh", "run.command", "run-python-project.bat",
                   "run-windows.bat").splitlines()
        for folder in ("infrastructure", "installer", "launcher", "frontend/web"):
            item = git("ls-tree", parent, folder + "/README.md")
            if item:
                oid = tree({"README.md": item.split()[2]})
                if folder == "frontend/web":
                    folder, oid = "frontend", tree({}, {"web": oid})
                rows.append(f"040000 tree {oid}\t{folder}")
        snapshots[key] = git("mktree", data=("\n".join(rows) + "\n").encode())
        index.append(f"- [Редакция {key}]({key}/README.md) · "
                     f"[Исходный коммит {parent[:7]}]({URL}/blob/{parent}/README.md)")
    if old:
        # Never silently renumber, replace or discard an existing archive.
        for item in git("ls-tree", old).splitlines():
            meta, name = item.split("\t", 1)
            if name != "README.md" and snapshots.get(name) != meta.split()[2]:
                raise ValueError(f"Existing archive differs at {name}")
    root = tree({"README.md": blob(("\n".join(index) + "\n").encode())}, snapshots)
    publish("old", root, f"docs: сохранить редакции README по № {len(changes):04d}")


def report():
    files = {name: blob((Path("output/weekly") / name).read_bytes())
             for name in ("README.md", "report.pdf", "week.svg", "tasks.xlsx", "team.xlsx")}
    publish("weekly-reports", tree(files), "docs: обновить отчёт за текущую неделю")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", choices=("report", "archive"))
    (report if parser.parse_args().target == "report" else archive)()
