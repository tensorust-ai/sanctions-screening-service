import importlib.util
import pathlib

spec = importlib.util.spec_from_file_location("screen", pathlib.Path(__file__).parent.parent / "api" / "screen.py")
screen = importlib.util.module_from_spec(spec)
spec.loader.exec_module(screen)

RECORDS = [
    {"NAME_ORG": "Shenzhen DJI Technology Co., Ltd.", "NAMES": [{"NAME_ORG": "DJI"}], "LIST_NAME": "DoD 1260H", "LISTED_ON": "2026-06-10"},
    {"NAME_ORG": "Hangzhou Hikvision Digital Technology Co., Ltd.", "NAMES": [], "LIST_NAME": "Section 889"},
]


def test_alias_hit():
    out = screen.free_screen("DJI", RECORDS)
    assert out["decision"] == "hit" and out["matches"][0]["list"] == "DoD 1260H"


def test_partial_is_review_or_hit():
    assert screen.free_screen("Hikvision", RECORDS)["decision"] in ("hit", "review")


def test_clear():
    out = screen.free_screen("Acme Bakery LLC", RECORDS)
    assert out["decision"] == "clear" and out["matches"] == []


def test_suffixes_ignored():
    assert screen.score("Shenzhen DJI Technology Company Limited", "Shenzhen DJI Technology Co., Ltd.") == 1.0


def test_bad_input():
    assert screen.handle({})[0] == 400
    assert screen.handle({"name": ["x" * 500]})[0] == 400


def test_empty_list_fails_closed(monkeypatch):
    class R:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self): return b""
    monkeypatch.setattr(screen.urllib.request, "urlopen", lambda *a, **k: R())
    screen._cache.update(at=0.0, records=[])
    status, body = screen.handle({"name": ["DJI"]})
    assert status == 503 and body["decision"] is None
