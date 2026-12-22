"""Reads four files from SUSEP's complete base (583 MB, 40 files) without downloading the rest.

The server accepts partial requests, so the zip index is read first and only the wanted members are fetched.
IPCA comes from the Central Bank's open API.
"""

import io
import json
import sys
import zipfile
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util import Retry

RAW = Path(__file__).resolve().parents[1] / "data" / "raw"
URL = "https://www2.susep.gov.br/redarq.asp?arq=BaseCompleta%2ezip"
MEMBERS = ["Ses_seguros.csv", "SES_UF2.csv", "Ses_grupos_economicos.csv", "Ses_cias.csv", "Ses_ramos.csv"]
IPCA = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.433/dados?formato=json&dataInicial=01/01/2014&dataFinal=31/12/2030"
HEADERS = {"User-Agent": "Mozilla/5.0"}


def web() -> requests.Session:
    """SUSEP drops connections now and then: wait and try again before giving up."""
    session = requests.Session()
    session.mount("https://", HTTPAdapter(max_retries=Retry(total=4, backoff_factor=5, status_forcelist=[500, 502, 503, 504])))
    return session


class RemoteFile(io.RawIOBase):
    """A file on the web that zipfile can seek and read."""

    def __init__(self, url: str, session: requests.Session):
        self.url, self.session, self.position = url, session, 0
        answer = session.get(url, headers={**HEADERS, "Range": "bytes=0-0"}, timeout=(30, 120))
        if answer.status_code != 206:
            raise OSError(f"server did not accept a partial request (status {answer.status_code})")
        self.size = int(answer.headers["Content-Range"].split("/")[1])

    def seekable(self) -> bool:
        return True

    def readable(self) -> bool:
        return True

    def seek(self, offset: int, whence: int = 0) -> int:
        self.position = offset + {0: 0, 1: self.position, 2: self.size}[whence]
        return self.position

    def tell(self) -> int:
        return self.position

    def readinto(self, buffer) -> int:
        if self.position >= self.size or not len(buffer):
            return 0
        end = min(self.size, self.position + len(buffer)) - 1
        answer = self.session.get(self.url, headers={**HEADERS, "Range": f"bytes={self.position}-{end}"}, timeout=300)
        answer.raise_for_status()
        if answer.status_code != 206 or len(answer.content) != end - self.position + 1:
            raise OSError("server sent a different range")
        buffer[: len(answer.content)] = answer.content
        self.position += len(answer.content)
        return len(answer.content)


def to_utf8(source, target: Path) -> None:
    """SUSEP writes Windows-1252. The temporary name keeps an interrupted run from looking complete."""
    partial = target.with_suffix(".part")
    with io.TextIOWrapper(source, encoding="cp1252", errors="replace", newline="") as i, open(partial, "w", encoding="utf-8", newline="") as o:
        while block := i.read(1 << 22):
            o.write(block)
    partial.replace(target)


def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    refresh = "--refresh" in sys.argv
    missing = [m for m in MEMBERS if refresh or not (RAW / m).exists()]
    if missing:
        with web() as session, zipfile.ZipFile(io.BufferedReader(RemoteFile(URL, session), 1 << 24)) as z:
            for name in missing:
                to_utf8(z.open(name), RAW / name)  # zipfile checks the CRC of each member
                print(f"{name}: {(RAW / name).stat().st_size / 1e6:.0f} MB", flush=True)
    if refresh or not (RAW / "ipca.json").exists():
        answer = requests.get(IPCA, timeout=60)
        answer.raise_for_status()
        rows = answer.json()
        if len(rows) < 140:
            raise ValueError("IPCA came back short")
        (RAW / "ipca.json").write_text(json.dumps(rows), encoding="utf-8")
    print("raw files ready")


if __name__ == "__main__":
    main()
