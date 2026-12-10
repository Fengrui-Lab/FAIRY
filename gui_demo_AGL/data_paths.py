"""Select the maintainer's sources or one complete, locally installed data pack."""
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
SOURCE_DATA = HERE / "additional-data-sources"
INSTALLS = SOURCE_DATA / "installed"
ACTIVE = HERE / "local-state" / "active-pack"
DATA = SOURCE_DATA
ARCHIVE_ROOT = REPO
if ACTIVE.is_file():
    pack_id = ACTIVE.read_text(encoding="ascii").strip()
    if not re.fullmatch(r"[0-9a-f]{64}", pack_id):
        raise ValueError("Invalid active data pack. Import a valid AGL pack.")
    DATA = INSTALLS / pack_id / "library"
    ARCHIVE_ROOT = INSTALLS / pack_id / "archive"
