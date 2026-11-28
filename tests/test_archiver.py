import zipfile

from bot.archiver import build_zip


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
