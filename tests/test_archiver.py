import zipfile

from bot.archiver import build_zip, split_items


def test_build_zip_uses_given_names(tmp_path):
    a = tmp_path / "1"
    b = tmp_path / "2"
    a.write_bytes(b"bayon")
    b.write_bytes(b"excel")
    target = build_zip(tmp_path / "out" / "Noyabr.zip", [(a, "Bayonnoma.docx"), (b, "Hisobotlar/Moliya.xlsx")])
    with zipfile.ZipFile(target) as zf:
        assert sorted(zf.namelist()) == ["Bayonnoma.docx", "Hisobotlar/Moliya.xlsx"]
        assert zf.read("Hisobotlar/Moliya.xlsx") == b"excel"
    assert not (tmp_path / "out" / "Noyabr.zip.part").exists()


def test_split_items_respects_budget(tmp_path):
    files = []
    for i, size in enumerate([30, 30, 30, 70]):
        f = tmp_path / str(i)
        f.write_bytes(b"x" * size)
        files.append((f, f"{i}.xlsx"))
    groups = split_items(files, 64)
    assert [[n for _, n in g] for g in groups] == [["0.xlsx", "1.xlsx"], ["2.xlsx"], ["3.xlsx"]]
