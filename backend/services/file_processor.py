import io
import zipfile
from typing import Dict
from fastapi import UploadFile


TEXT_EXTENSIONS = (".py", ".sql", ".js", ".jsx", ".ts", ".tsx", ".json", ".md")


async def read_zip_to_text_map(file: UploadFile) -> Dict[str, str]:
    payload = await file.read()
    zf = zipfile.ZipFile(io.BytesIO(payload))

    file_map: Dict[str, str] = {}
    for name in zf.namelist():
        if name.endswith("/") or not name.endswith(TEXT_EXTENSIONS):
            continue
        with zf.open(name) as member:
            raw = member.read()
            try:
                file_map[name] = raw.decode("utf-8")
            except UnicodeDecodeError:
                file_map[name] = raw.decode("latin-1", errors="ignore")
    return file_map
