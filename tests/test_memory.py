from __future__ import annotations

from multitalent_agent.memory import MemoryStore


def test_add_and_persist(tmp_path):
    path = tmp_path / "memory.json"
    store = MemoryStore(path)
    item = store.add("Pengguna suka jawaban singkat", "preferensi")
    assert item["id"] == 1

    reloaded = MemoryStore(path)
    assert reloaded.count() == 1
    assert "jawaban singkat" in reloaded.recent(5)[0]["content"]


def test_search_is_case_insensitive(tmp_path):
    store = MemoryStore(tmp_path / "memory.json")
    store.add("Proyek bernama Garuda", "proyek")
    store.add("Hobi membaca buku", "hobi")
    results = store.search("garuda")
    assert len(results) == 1
    assert "Garuda" in results[0]["content"]


def test_search_without_match_returns_empty(tmp_path):
    store = MemoryStore(tmp_path / "memory.json")
    store.add("Satu", "")
    assert store.search("tidak-ada") == []


def test_recent_limit_and_clear(tmp_path):
    store = MemoryStore(tmp_path / "memory.json")
    for index in range(5):
        store.add(f"catatan {index}")
    assert len(store.recent(2)) == 2
    assert store.clear() == 5
    assert store.count() == 0


def test_empty_note_rejected(tmp_path):
    store = MemoryStore(tmp_path / "memory.json")
    try:
        store.add("   ")
    except ValueError:
        pass
    else:
        raise AssertionError("catatan kosong seharusnya ditolak")
