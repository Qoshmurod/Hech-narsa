import zipfile

from bot.archiver import append_zip, build_zip, group_by_size, merge_zips, split_zip


def _file(tmp_path, name, data):
    p = tmp_path / name
    p.write_bytes(data)
    return p


def test_build_zip_uses_given_names(tmp_path):
    a = _file(tmp_path, "1", b"bayon")
    b = _file(tmp_path, "2", b"excel")
    target = build_zip(tmp_path / "out" / "Noyabr.zip", [(a, "Bayonnoma.docx"), (b, "Hisobotlar/Moliya.xlsx")])
    with zipfile.ZipFile(target) as zf:
        assert sorted(zf.namelist()) == ["Bayonnoma.docx", "Hisobotlar/Moliya.xlsx"]
        assert zf.read("Hisobotlar/Moliya.xlsx") == b"excel"
    assert not (tmp_path / "out" / "Noyabr.zip.part").exists()


def test_append_zip_keeps_old_entries(tmp_path):
    target = build_zip(tmp_path / "a.zip", [(_file(tmp_path, "1", b"old"), "old.docx")])
    append_zip(target, [(_file(tmp_path, "2", b"new"), "new.xlsx")])
    with zipfile.ZipFile(target) as zf:
        assert zf.namelist() == ["old.docx", "new.xlsx"]
        assert zf.read("old.docx") == b"old"


def test_merge_zips_puts_each_archive_in_its_folder(tmp_path):
    jan = build_zip(tmp_path / "Yanvar.zip", [(_file(tmp_path, "1", b"j"), "Bayon.docx")])
    feb = build_zip(tmp_path / "Fevral.zip", [(_file(tmp_path, "2", b"f"), "Hisobot/Moliya.xlsx")])
    target = merge_zips(tmp_path / "Yillik.zip", [(jan, "Yanvar"), (feb, "Fevral")])
    with zipfile.ZipFile(target) as zf:
        assert zf.namelist() == ["Yanvar/Bayon.docx", "Fevral/Hisobot/Moliya.xlsx"]
        assert zf.read("Fevral/Hisobot/Moliya.xlsx") == b"f"


def test_group_by_size_respects_budget():
    groups = group_by_size([30, 30, 30, 70], lambda x: x, 64)
    assert groups == [[30, 30], [30], [70]]


def test_split_zip_parts_contain_everything(tmp_path):
    import os

    items = [(_file(tmp_path, str(i), os.urandom(40_000)), f"f{i}.bin") for i in range(5)]
    big = build_zip(tmp_path / "Katta.zip", items)
    parts = split_zip(big, tmp_path / "parts", 100_000)
    assert [p.name for p in parts] == ["Katta (1-qism).zip", "Katta (2-qism).zip", "Katta (3-qism).zip"]
    names = []
    for p in parts:
        assert p.stat().st_size < 100_000 + 2_000
        with zipfile.ZipFile(p) as zf:
            assert zf.testzip() is None
            names += zf.namelist()
    assert names == [f"f{i}.bin" for i in range(5)]
