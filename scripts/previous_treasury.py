"""Download the prior public report; only an initial 404 means no baseline."""

from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

URL = "https://akshitmishra1107.github.io/navguard/operations/data.json"


def main():
    target = Path("artifacts/previous-treasury.json")
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        with urlopen(Request(URL, headers={"User-Agent": "NAVGuard/0.2"}), timeout=30) as response:
            payload = response.read(2 * 1024 * 1024 + 1)
        if len(payload) > 2 * 1024 * 1024:
            raise ValueError("Oversized previous Treasury report")
        target.write_bytes(payload)
        print("Downloaded previous public Treasury baseline")
    except HTTPError as error:
        if error.code != 404:
            raise
        print("No published Treasury baseline yet; first verified capture")


if __name__ == "__main__":
    main()
