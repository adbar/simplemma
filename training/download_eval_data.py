"""Fetch the pinned UD archive and copy supported languages' splits to splits/.

New release: take its handle from https://universaldependencies.org/#download, then with
API=https://lindat.mff.cuni.cz/repository/server/api
  curl -sI "$API/pid/find?id=hdl:<handle>"        -> Location: .../items/<item>
  curl -s "$API/core/items/<item>/bundles"        -> ORIGINAL bundle uuid
  curl -s "$API/core/bundles/<bundle>/bitstreams" -> content href + checkSum
update the constants, move training/data/UD/ aside, re-run the evaluation.
"""

import hashlib
import logging
import re
import tarfile
import urllib.request
from pathlib import Path, PurePosixPath

from simplemma.strategies.dictionaries.dictionary_factory import SUPPORTED_LANGUAGES
from training.ud_conllu import UD_LICENSES, UD_SPLITS, dataset_name, dataset_to_lang

log = logging.getLogger(__name__)

UD_VERSION = "2.19"
UD_HANDLE = "11234/1-6316"
BITSTREAM_URL = (
    "https://lindat.mff.cuni.cz/repository/server/api/core/bitstreams/"
    "bd57416d-f1ec-43a0-8ebd-0a53cb9bda59/content"
)
BITSTREAM_MD5 = "b17a48b52be561010470f8c5c2146809"

CLEAN_DATA_FOLDER = UD_SPLITS.parent
DATA_FILE = CLEAN_DATA_FOLDER / "ud-treebanks.tgz"
VERSION_FILE = CLEAN_DATA_FOLDER / "UD_VERSION"

_LICENSE_LINE = re.compile(r"^License:[ \t]*(.+?)[ \t]*$", re.M | re.I)


def _md5(path: Path) -> str:
    h = hashlib.md5()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def copy_splits(archive: Path) -> dict[str, str]:
    """Write supported languages' .conllu files to UD_SPLITS.

    Returns dataset name to the `License:` line of the treebank README."""
    datasets: dict[PurePosixPath, str] = {}
    licenses: dict[PurePosixPath, str] = {}
    with tarfile.open(archive) as tar:
        for member in tar:
            path = PurePosixPath(member.name)
            is_readme = path.name in ("README.md", "README.txt")
            if not (is_readme or path.suffix == ".conllu"):
                continue
            content = tar.extractfile(member)
            if content is None:
                continue
            if is_readme:
                text = content.read().decode("utf-8", errors="replace")
                if match := _LICENSE_LINE.search(text):
                    licenses[path.parent] = match.group(1)
            elif dataset_to_lang(name := dataset_name(path)) in SUPPORTED_LANGUAGES:
                datasets[path.parent] = name
                (UD_SPLITS / path.name).write_bytes(content.read())
    for folder in datasets.keys() - licenses.keys():
        log.warning(f"no license line in {folder.name}")
    return {
        name: licenses[folder]
        for folder, name in datasets.items()
        if folder in licenses
    }


def main() -> None:
    if CLEAN_DATA_FOLDER.exists():
        raise Exception(
            "Data folder seems to be already present. Move it aside before creating new data."
        )
    UD_SPLITS.mkdir(parents=True)

    log.info(f"Downloading UD {UD_VERSION} (handle {UD_HANDLE})...")
    urllib.request.urlretrieve(BITSTREAM_URL, DATA_FILE)
    actual_md5 = _md5(DATA_FILE)
    if actual_md5 != BITSTREAM_MD5:
        raise RuntimeError(
            f"checksum mismatch for UD {UD_VERSION}: expected {BITSTREAM_MD5}, "
            f"got {actual_md5}"
        )

    log.info("Copying splits...")
    licenses = copy_splits(DATA_FILE)
    if not licenses:
        raise RuntimeError("no 'License:' line in any treebank README")
    UD_LICENSES.write_text(
        "".join(f"{name}\t{lic}\n" for name, lic in sorted(licenses.items())),
        encoding="utf-8",
    )
    VERSION_FILE.write_text(
        f"version={UD_VERSION}\nhandle={UD_HANDLE}\nmd5={BITSTREAM_MD5}\n"
    )
    DATA_FILE.unlink()
    log.info(f"Done. Wrote provenance to {VERSION_FILE}")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    main()
