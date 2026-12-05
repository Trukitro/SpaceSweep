import os
import zipfile

import pytest

from spacesweep import fastcopy


@pytest.fixture(autouse=True)
def private_app_data(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "appdata"))  # never write the user's real history


class J:
    cancelled = False
    message = current = ""
    progress = count = 0

    def update(self, message=None, current=None, progress=None, count=None):
        pass

    def check(self):
        pass


def make_src(tmp_path):
    src = tmp_path / "src" / "Fotos"
    (src / "sub").mkdir(parents=True)
    (src / "a.txt").write_bytes(b"a" * 100)
    (src / "sub" / "b.txt").write_bytes(b"b" * 200)
    (src / "big.bin").write_bytes(os.urandom(fastcopy.BIG + 5))
    dest = tmp_path / "dest"
    dest.mkdir()
    return src, dest


def test_copy_then_resume_skips_identical(tmp_path):
    src, dest = make_src(tmp_path)
    r = fastcopy.run(J(), [str(src)], str(dest), workers=2)
    assert r["files"] == 3 and r["error_count"] == 0 and not r["cancelled"]
    assert (dest / "Fotos" / "sub" / "b.txt").read_bytes() == b"b" * 200
    assert (dest / "Fotos" / "big.bin").read_bytes() == (src / "big.bin").read_bytes()
    assert not list(dest.rglob("*" + fastcopy.PART))
    p = fastcopy.plan([str(src)], str(dest))
    assert p["files"] == 0 and p["skipped"] == 3


def test_never_overwrites_a_different_file(tmp_path):
    src, dest = make_src(tmp_path)
    (dest / "Fotos").mkdir()
    (dest / "Fotos" / "a.txt").write_bytes(b"mine")
    r = fastcopy.run(J(), [str(src)], str(dest))
    assert (dest / "Fotos" / "a.txt").read_bytes() == b"mine"
    assert r["conflicts"] == 1 and r["files"] == 2


def test_leftover_part_is_replaced(tmp_path):
    src, dest = make_src(tmp_path)
    (dest / "Fotos").mkdir()
    (dest / "Fotos" / ("a.txt" + fastcopy.PART)).write_bytes(b"half")
    fastcopy.run(J(), [str(src)], str(dest))
    assert (dest / "Fotos" / "a.txt").read_bytes() == b"a" * 100
    assert not list(dest.rglob("*" + fastcopy.PART))


def test_pack_small_files(tmp_path):
    src, dest = make_src(tmp_path)
    r = fastcopy.run(J(), [str(src)], str(dest), pack_small=True)
    assert len(r["zips"]) == 1 and (dest / "Fotos" / "big.bin").exists()
    with zipfile.ZipFile(r["zips"][0]) as z:
        assert z.testzip() is None
        assert sorted(z.namelist()) == ["Fotos/a.txt", "Fotos/sub/b.txt"]
        assert z.read("Fotos/sub/b.txt") == b"b" * 200


def test_single_file_source(tmp_path):
    src, dest = make_src(tmp_path)
    fastcopy.run(J(), [str(src / "a.txt")], str(dest))
    assert (dest / "a.txt").read_bytes() == b"a" * 100


def test_rejects_destination_inside_source(tmp_path):
    src, _ = make_src(tmp_path)
    with pytest.raises(ValueError):
        fastcopy.plan([str(src)], str(src / "sub"))


def test_stats_rate():
    s = fastcopy.Stats(100)
    s.add(50, file_done=True)
    assert s.done == 50 and s.files == 1 and s.average() >= 0
