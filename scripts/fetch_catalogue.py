"""Resume the approved ESCI catalogue download using verified HTTP byte ranges."""

import argparse
import hashlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx

from relevance.dataset import FILES, REVISION

SIZE = 1108857465
CHUNK = 32 * 1024 * 1024
NAME = "shopping_queries_dataset_products.parquet"
URL = (
    "https://media.githubusercontent.com/media/amazon-science/esci-data/"
    f"{REVISION}/shopping_queries_dataset/{NAME}"
)


def fetch(directory: Path, workers: int) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / NAME
    if target.exists() and target.stat().st_size == SIZE:
        with target.open("rb") as source:
            if hashlib.file_digest(source, "sha256").hexdigest() == FILES["products"]:
                return
    staging = directory / "catalogue-parts"
    staging.mkdir(exist_ok=True)
    parts = [(start, min(start + CHUNK, SIZE) - 1) for start in range(0, SIZE, CHUNK)]

    def download(bounds: tuple[int, int]) -> Path:
        start, end = bounds
        part = staging / str(start)
        offset = part.stat().st_size if part.exists() else 0
        if offset == end - start + 1:
            return part
        first = start + offset
        headers = {"Range": f"bytes={first}-{end}", "Accept-Encoding": "identity"}
        with httpx.stream("GET", URL, headers=headers, timeout=60, follow_redirects=True) as resp:
            expected = f"bytes {first}-{end}/{SIZE}"
            if resp.status_code != 206 or resp.headers.get("content-range") != expected:
                raise RuntimeError(f"Unexpected range response for {first}-{end}.")
            with part.open("ab") as output:
                for block in resp.iter_bytes(1024 * 1024):
                    output.write(block)
        if part.stat().st_size != end - start + 1:
            raise RuntimeError(f"Incomplete range {start}-{end}.")
        return part

    checksum = hashlib.sha256()
    assembled = staging / "assembled"
    # All requests are bounded and resumable. Assemble only after all ranges are complete.
    with ThreadPoolExecutor(max_workers=workers) as pool, assembled.open("wb") as output:
        for part in pool.map(download, parts):
            with part.open("rb") as source:
                while block := source.read(1024 * 1024):
                    output.write(block)
                    checksum.update(block)
    if checksum.hexdigest() != FILES["products"]:
        raise RuntimeError("The catalogue SHA-256 did not match the official Git LFS pointer.")
    assembled.replace(target)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--workers", type=int, default=8, choices=range(1, 17))
    args = parser.parse_args()
    fetch(args.directory, args.workers)
