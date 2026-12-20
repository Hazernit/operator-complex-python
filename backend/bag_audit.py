"""Offline rosbag2 reconciliation. No ROS graph, message publication or file access from HTTP."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import stat
from tempfile import TemporaryDirectory

LIMIT = 64 * 1024 * 1024
MAX_MESSAGES = 1_000_000


def reconcile(metadata, read, sha256):
    """Keep the original counters. Never repair a discrepancy by guessing a multiplier."""
    def count(value):
        if type(value) is not int or not 0 <= value <= 2**53-1:
            raise ValueError("Недопустимый счётчик сообщений")
        return value

    def total(items):
        if not isinstance(items, list) or not items or len(items) > 1024:
            raise ValueError("Проверьте список тем и файлов")
        return count(sum(count(item["message_count"]) for item in items))

    metadata_count = count(metadata["message_count"])
    topics = total(metadata["topics_with_message_count"])
    files = total(metadata["files"])
    return {
        "schemaVersion": 1, "storage": metadata["storage_identifier"], "sha256": sha256,
        "readMessages": count(read), "metadataMessages": metadata_count,
        "topicMessages": topics, "fileMessages": files,
        "consistent": read == metadata_count == topics == files,
    }


def _read_counts(path, storage):
    # rosbag2 receives the isolated storage file, never user YAML, paths or plugin names.
    import rosbag2_py as bag

    reader = bag.SequentialReader()
    reader.open(bag.StorageOptions(uri=str(path), storage_id=storage), bag.ConverterOptions("cdr", "cdr"))
    count = 0
    while reader.has_next():
        reader.read_next()
        count += 1
        if count > MAX_MESSAGES:
            raise ValueError("Превышен лимит сообщений")
    return count


def audit_bag(folder: Path):
    """Handle trusted, closed, single-file, uncompressed lab captures from rosbag2."""
    import yaml

    path = folder / "metadata.yaml"
    if not stat.S_ISREG(path.lstat().st_mode):
        raise ValueError("Ожидается metadata.yaml без символических ссылок")
    with path.open("rb") as stream:
        raw = stream.read(65537)
    if len(raw) > 65536:
        raise ValueError("Файл metadata.yaml превышает 64 КиБ")
    try:
        # Metadata from the supported writer uses no aliases or custom tags.
        if any(isinstance(t, (yaml.tokens.AliasToken, yaml.tokens.AnchorToken, yaml.tokens.TagToken))
               for t in yaml.scan(raw)):
            raise ValueError("Ссылки и теги YAML не поддерживаются")
        metadata = yaml.safe_load(raw)["rosbag2_bagfile_information"]
        storage = metadata["storage_identifier"]
        suffix = {"mcap": ".mcap", "sqlite3": ".db3"}[storage]
        files = metadata["files"]
        name = files[0]["path"]
        if (len(files) != 1 or not isinstance(name, str) or not name.endswith(suffix)
                or name != Path(name).name or any(c in name for c in "/\\:\x00")
                or metadata["relative_file_paths"] != [name]
                or metadata.get("compression_mode") or metadata.get("compression_format")):
            raise ValueError("Нужна запись из одного локального файла без внешнего сжатия")
        source = folder / name
        if not stat.S_ISREG(source.lstat().st_mode):
            raise ValueError("Ожидается обычный файл архива без символических ссылок")
        with source.open("rb") as stream:
            data = stream.read(LIMIT+1)
        if not 0 < len(data) <= LIMIT:
            raise ValueError("Допустим непустой учебный архив до 64 МиБ")
        if storage == "mcap" and not (data.startswith(b"\x89MCAP0\r\n") and data.endswith(b"\x89MCAP0\r\n")):
            raise ValueError("Повреждено начало или окончание MCAP")
        if storage == "sqlite3" and not data.startswith(b"SQLite format 3\x00"):
            raise ValueError("Повреждён заголовок SQLite3")
        with TemporaryDirectory(prefix="operator-count-") as temp:
            isolated = Path(temp) / ("capture" + suffix)
            isolated.write_bytes(data)
            read = _read_counts(isolated, storage)
        return reconcile(metadata, read, hashlib.sha256(data).hexdigest())
    except (KeyError, IndexError, TypeError, RecursionError, yaml.YAMLError) as exc:
        raise ValueError("Неизвестный формат metadata.yaml или хранилища") from exc


def main():
    parser = argparse.ArgumentParser(description="Сверить счётчики одной локальной записи rosbag2")
    parser.add_argument("folder", type=Path)
    parser.add_argument("output", type=Path, help="Новый файл отчёта .json")
    args = parser.parse_args()
    try:
        if args.output.suffix.lower() != ".json":
            raise ValueError("Выберите новый файл с расширением .json")
        result = audit_bag(args.folder)
        with args.output.open("x", encoding="utf-8") as file:
            json.dump(result, file, indent=2)
            file.write("\n")
    except (OSError, ValueError, ImportError, RuntimeError) as exc:
        parser.error(str(exc))
    print("Счётчики совпадают" if result["consistent"] else "Расхождение счётчиков. Проверьте отчёт.")
    return 0 if result["consistent"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
