import abc
import copy
import json
import os
import tempfile
import threading
from pathlib import Path
from typing import Any, Sequence
from planner_api.utils.exceptions import ResourceNotFoundException, StorageException

SUPPORTED_COLLECTIONS = frozenset({"users", "teams", "boards", "tasks"})

class BaseStorageManager(abc.ABC):
    @abc.abstractmethod
    def read_all(self, collection: str) -> list[dict[str, Any]]:
        pass

    @abc.abstractmethod
    def write_all(self, collection: str, records: Sequence[dict[str, Any]]) -> None:
        pass

    @abc.abstractmethod
    def get_by_id(self, collection: str, record_id: str) -> dict[str, Any] | None:
        pass

    @abc.abstractmethod
    def add_record(self, collection: str, record: dict[str, Any]) -> dict[str, Any]:
        pass

    @abc.abstractmethod
    def update_record(
        self, collection: str, record_id: str, updated_fields: dict[str, Any]
    ) -> dict[str, Any]:
        pass

    @abc.abstractmethod
    def delete_record(self, collection: str, record_id: str) -> bool:
        pass

    @abc.abstractmethod
    def find_by_field(
        self, collection: str, field_name: str, value: Any
    ) -> list[dict[str, Any]]:
        pass

    @abc.abstractmethod
    def get_lock(self) -> threading.RLock:
        pass

class FileStorageManager(BaseStorageManager):
    _dir_locks: dict[str, threading.RLock] = {}
    _registry_lock = threading.Lock()

    def __init__(self, db_dir: Path | str | None = None) -> None:
        if db_dir is not None:
            self.db_dir = Path(db_dir).resolve()
        else:
            try:
                from django.conf import settings
                self.db_dir = Path(settings.DB_DIR).resolve()
            except Exception:
                self.db_dir = (Path(__file__).resolve().parent.parent.parent / "db").resolve()

        canonical_path = os.path.normcase(str(self.db_dir))
        with FileStorageManager._registry_lock:
            if canonical_path not in FileStorageManager._dir_locks:
                FileStorageManager._dir_locks[canonical_path] = threading.RLock()
            self._lock = FileStorageManager._dir_locks[canonical_path]

        self.init_storage()

    def get_lock(self) -> threading.RLock:
        return self._lock

    def init_storage(self) -> None:
        with self._lock:
            try:
                self.db_dir.mkdir(parents=True, exist_ok=True)
                for collection in SUPPORTED_COLLECTIONS:
                    file_path = self.db_dir / f"{collection}.json"
                    if not file_path.exists():
                        self._write_file_atomically(file_path, [])
            except Exception as exc:
                raise StorageException(f"Failed to initialize storage at '{self.db_dir}': {exc}") from exc

    def _validate_collection(self, collection: str) -> None:
        if not isinstance(collection, str) or collection not in SUPPORTED_COLLECTIONS:
            raise StorageException(
                f"Invalid collection '{collection}'. Allowed: {', '.join(sorted(SUPPORTED_COLLECTIONS))}."
            )

    def _get_collection_path(self, collection: str) -> Path:
        self._validate_collection(collection)
        target = (self.db_dir / f"{collection}.json").resolve()
        try:
            target.relative_to(self.db_dir)
        except ValueError as exc:
            raise StorageException(f"Illegal collection path access: '{collection}'.") from exc
        return target

    def _write_file_atomically(self, file_path: Path, data: Any) -> None:
        serialized = json.dumps(data, indent=2, ensure_ascii=False)
        temp_file = tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=self.db_dir,
            delete=False,
        )
        temp_path = Path(temp_file.name)
        try:
            temp_file.write(serialized)
            temp_file.flush()
            os.fsync(temp_file.fileno())
            temp_file.close()
            os.replace(temp_path, file_path)
        except Exception as exc:
            if temp_path.exists():
                try:
                    os.remove(temp_path)
                except OSError:
                    pass
            raise StorageException(f"Failed atomic write to '{file_path.name}': {exc}") from exc

    def read_all(self, collection: str) -> list[dict[str, Any]]:
        file_path = self._get_collection_path(collection)
        with self._lock:
            if not file_path.exists():
                self._write_file_atomically(file_path, [])
                return []
            try:
                with open(file_path, "r", encoding="utf-8") as file:
                    content = file.read().strip()
                    if not content:
                        return []
                    data = json.loads(content)
            except (json.JSONDecodeError, OSError) as exc:
                raise StorageException(f"Corrupt or unreadable JSON file '{file_path.name}': {exc}") from exc

            if not isinstance(data, list):
                raise StorageException(f"Expected JSON array in '{file_path.name}', got {type(data).__name__}.")

            return copy.deepcopy(data)

    def write_all(self, collection: str, records: Sequence[dict[str, Any]]) -> None:
        file_path = self._get_collection_path(collection)
        if not isinstance(records, (list, tuple)):
            raise StorageException("Records payload must be a list or tuple.")
        with self._lock:
            self._write_file_atomically(file_path, list(records))

    def get_by_id(self, collection: str, record_id: str) -> dict[str, Any] | None:
        records = self.read_all(collection)
        for record in records:
            if record.get("id") == record_id:
                return copy.deepcopy(record)
        return None

    def add_record(self, collection: str, record: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(record, dict):
            raise StorageException("Record to add must be a dictionary.")
        with self._lock:
            records = self.read_all(collection)
            records.append(copy.deepcopy(record))
            self.write_all(collection, records)
            return copy.deepcopy(record)

    def update_record(
        self, collection: str, record_id: str, updated_fields: dict[str, Any]
    ) -> dict[str, Any]:
        if not isinstance(updated_fields, dict):
            raise StorageException("Updated fields must be a dictionary.")
        with self._lock:
            records = self.read_all(collection)
            target_index = -1
            for index, item in enumerate(records):
                if item.get("id") == record_id:
                    target_index = index
                    break

            if target_index == -1:
                raise ResourceNotFoundException(
                    f"Record with ID '{record_id}' not found in collection '{collection}'."
                )

            records[target_index].update(copy.deepcopy(updated_fields))
            self.write_all(collection, records)
            return copy.deepcopy(records[target_index])

    def delete_record(self, collection: str, record_id: str) -> bool:
        with self._lock:
            records = self.read_all(collection)
            filtered = [r for r in records if r.get("id") != record_id]
            if len(filtered) == len(records):
                return False
            self.write_all(collection, filtered)
            return True

    def find_by_field(
        self, collection: str, field_name: str, value: Any
    ) -> list[dict[str, Any]]:
        records = self.read_all(collection)
        return [copy.deepcopy(r) for r in records if r.get(field_name) == value]

