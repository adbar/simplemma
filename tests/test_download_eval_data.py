import io
import tarfile

import pytest

from training import download_eval_data
from training.download_eval_data import _md5, copy_splits


def _make_tar(tar_path, members: dict[str, bytes]):
    with tarfile.open(tar_path, "w") as tar:
        for name, content in members.items():
            info = tarfile.TarInfo(name=name)
            info.size = len(content)
            tar.addfile(info, io.BytesIO(content))
    return tar_path


def test_md5(tmp_path):
    path = tmp_path / "f.bin"
    path.write_bytes(b"hello")
    assert _md5(path) == "5d41402abc4b2a76b9719d911017c592"


def test_main_refuses_existing_folder(tmp_path, monkeypatch):
    monkeypatch.setattr(download_eval_data, "CLEAN_DATA_FOLDER", tmp_path)
    with pytest.raises(Exception, match="already present"):
        download_eval_data.main()


TRAIN = b"# a German treebank line\nHunde\tHund\n"
DEV = b"# a German treebank line\nKatzen\tKatze\n"


def _fake_release(tmp_path, monkeypatch, readme: bytes):
    """Patch main() to 'download' a one-treebank release, return the UD folder."""
    clean_folder = tmp_path / "UD"
    monkeypatch.setattr(download_eval_data, "CLEAN_DATA_FOLDER", clean_folder)
    monkeypatch.setattr(download_eval_data, "DATA_FILE", clean_folder / "ud.tgz")
    monkeypatch.setattr(download_eval_data, "UD_SPLITS", clean_folder / "splits")
    monkeypatch.setattr(download_eval_data, "VERSION_FILE", clean_folder / "UD_VERSION")
    monkeypatch.setattr(download_eval_data, "UD_LICENSES", clean_folder / "lic.tsv")
    monkeypatch.setattr(download_eval_data, "BITSTREAM_MD5", "sentinel-md5")
    monkeypatch.setattr(download_eval_data, "_md5", lambda path: "sentinel-md5")

    def fake_urlretrieve(url, filename):
        base = f"ud-treebanks-v{download_eval_data.UD_VERSION}/UD_German-GSD"
        _make_tar(
            filename,
            {
                f"{base}/de_gsd-ud-train.conllu": TRAIN,
                f"{base}/de_gsd-ud-dev.conllu": DEV,
                f"{base}/README.md": readme,
            },
        )

    monkeypatch.setattr("urllib.request.urlretrieve", fake_urlretrieve)
    return clean_folder


def test_main_downloads_extracts_and_writes_splits(tmp_path, monkeypatch):
    readme = b"# Summary\n\nLicense: CC BY-SA 4.0\n"
    clean_folder = _fake_release(tmp_path, monkeypatch, readme)

    download_eval_data.main()

    assert (clean_folder / "splits" / "de_gsd-ud-train.conllu").read_bytes() == TRAIN
    assert (clean_folder / "splits" / "de_gsd-ud-dev.conllu").read_bytes() == DEV
    assert "sentinel-md5" in (clean_folder / "UD_VERSION").read_text()
    assert (clean_folder / "lic.tsv").read_text() == "de_gsd\tCC BY-SA 4.0\n"
    assert not (clean_folder / "ud.tgz").exists()


def test_main_raises_without_any_license(tmp_path, monkeypatch):
    clean_folder = _fake_release(tmp_path, monkeypatch, b"# Summary\n")
    with pytest.raises(RuntimeError, match="no 'License:' line"):
        download_eval_data.main()
    assert not (clean_folder / "lic.tsv").exists()


def test_main_raises_on_checksum_mismatch(tmp_path, monkeypatch):
    clean_folder = tmp_path / "UD"
    monkeypatch.setattr(download_eval_data, "CLEAN_DATA_FOLDER", clean_folder)
    monkeypatch.setattr(download_eval_data, "DATA_FILE", clean_folder / "ud.tgz")
    monkeypatch.setattr(download_eval_data, "UD_SPLITS", clean_folder / "splits")
    monkeypatch.setattr(download_eval_data, "VERSION_FILE", clean_folder / "UD_VERSION")

    monkeypatch.setattr(download_eval_data, "BITSTREAM_MD5", "expected-md5")
    monkeypatch.setattr(
        "urllib.request.urlretrieve",
        lambda url, filename: filename.write_bytes(b"not the real archive"),
    )

    with pytest.raises(RuntimeError, match="checksum mismatch"):
        download_eval_data.main()


def test_copy_splits(tmp_path, monkeypatch, caplog):
    """Supported languages only, flat file names, one license per treebank."""
    splits = tmp_path / "splits"
    splits.mkdir()
    monkeypatch.setattr(download_eval_data, "UD_SPLITS", splits)
    archive = _make_tar(
        tmp_path / "ud.tar",
        {
            "ud/UD_German-GSD/README.txt": b"License:\n# Log\nlicense:  CC BY 4.0  \n",
            "ud/UD_German-GSD/de_gsd-ud-train.conllu": TRAIN,
            "ud/UD_German-GSD/LICENSE.txt": b"License: no\n",
            "ud/UD_Fake-Test/xx_fake-ud-train.conllu": TRAIN,
            # no_nynorsk maps to nn through the override table
            "ud/UD_Norwegian-Nynorsk/no_nynorsk-ud-dev.conllu": DEV,
            "../../de_escape-ud-test.conllu": DEV,
        },
    )
    assert copy_splits(archive) == {"de_gsd": "CC BY 4.0"}
    assert sorted(p.name for p in splits.iterdir()) == [
        "de_escape-ud-test.conllu",
        "de_gsd-ud-train.conllu",
        "no_nynorsk-ud-dev.conllu",
    ]
    assert not list(tmp_path.parent.glob("de_escape*"))
    assert "no license line in UD_Norwegian-Nynorsk" in caplog.text
