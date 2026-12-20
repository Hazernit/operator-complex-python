"""Audit pinned public file trees and ROS license declarations, without running any project."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import sys
import urllib.parse
import urllib.request
from xml.etree import ElementTree

INVENTORY = Path(__file__).with_name("inventory.json")
NOTICE = re.compile("copyright|licen[cs]e|copying|notice|attribution|spdx", re.I)


def read_url(url):
    request = urllib.request.Request(url, headers={"User-Agent": "OC-education-audit/1"})
    with urllib.request.urlopen(request, timeout=40) as response:
        return response.read()


def inspect_remote(record):
    repo, ref = record["repo"], record["ref"]
    if not re.fullmatch(r"[a-zA-Z0-9_-]+/[a-zA-Z0-9_-]+", repo) or not re.fullmatch("[a-f0-9]{40}", ref):
        raise ValueError("Invalid repository or revision")
    tree = json.loads(read_url(f"https://api.github.com/repos/{repo}/git/trees/{ref}?recursive=1"))
    if tree.get("truncated") is not False:
        raise ValueError(f"{repo}: incomplete tree")
    paths = sorted(entry["path"] for entry in tree["tree"] if entry["type"] == "blob")
    packages = {}
    for path in paths:
        if path.split("/")[-1] == "package.xml":
            url = f"https://raw.githubusercontent.com/{repo}/{ref}/{urllib.parse.quote(path)}"
            root = ElementTree.fromstring(read_url(url))
            packages[path] = [(tag.text or "").strip() for tag in root.findall("license")]
    return {
        "repo": repo,
        "ref": ref,
        "files": len(paths),
        "notices": [p for p in paths if NOTICE.search(p)],
        "extensions": {ext: sum(p.endswith(ext) for p in paths) for ext in record["extensions"]},
        "ros_packages": packages,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--online", action="store_true", help="compare pinned metadata via GitHub")
    args = parser.parse_args()
    saved = json.loads(INVENTORY.read_text(encoding="utf-8"))
    rows = saved
    if args.online:
        with ThreadPoolExecutor(max_workers=3) as pool:
            rows = list(pool.map(inspect_remote, saved))
    print("GITHUB VERIFIED" if args.online and rows == saved else "INVENTORY SUMMARY")
    for row in rows:
        counts = Counter(label for labels in row["ros_packages"].values() for label in labels)
        print(row["repo"], row["ref"][:10], row["files"], "blobs,",
              len(row["notices"]), "notice paths,", dict(counts))
    print("ROS manifests:", sum(len(row["ros_packages"]) for row in rows))
    if args.online and rows != saved:
        for old, new in zip(saved, rows):
            for key, value in new.items():
                if old.get(key) != value:
                    print(old["repo"], old["ref"], key, value, file=sys.stderr)
        raise SystemExit("Pinned data changed or extraction differs")


if __name__ == "__main__":
    main()
