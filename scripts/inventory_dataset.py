from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from pathlib import Path

import fitz
from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "1797832538736-starr_claims_v1"
CLAIMS = PACK / "claims"
OUT = ROOT / "evals"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def dhash(path: Path, size: int = 8) -> str:
    with Image.open(path) as image:
        image = image.convert("L").resize((size + 1, size), Image.Resampling.LANCZOS)
        pixels = list(image.getdata())
        bits = []
        for y in range(size):
            row = y * (size + 1)
            for x in range(size):
                bits.append("1" if pixels[row + x] > pixels[row + x + 1] else "0")
    value = int("".join(bits), 2)
    return f"{value:016x}"


def hamming(a: str, b: str) -> int:
    return sum(x != y for x, y in zip(a, b))


def pdf_info(path: Path) -> dict:
    with fitz.open(path) as doc:
        text_chars = sum(len(page.get_text("text")) for page in doc)
        return {
            "page_count": len(doc),
            "text_character_count": text_chars,
            "classification": "native_text" if text_chars >= 100 else "scanned_or_text_sparse",
        }


def image_info(path: Path) -> dict:
    with Image.open(path) as image:
        return {"width": image.width, "height": image.height}


def main() -> None:
    claims_index = json.loads((PACK / "claims_index.json").read_text(encoding="utf-8"))
    gold = json.loads((PACK / "gold_set_20.json").read_text(encoding="utf-8"))

    files = []
    hash_groups: dict[str, list[str]] = defaultdict(list)
    image_hashes: dict[str, tuple[str, str]] = {}

    for claim_dir in sorted(CLAIMS.iterdir(), key=lambda p: p.name):
        if not claim_dir.is_dir():
            continue
        for path in sorted(claim_dir.iterdir(), key=lambda p: p.name):
            if not path.is_file():
                continue
            digest = sha256(path)
            relative = path.relative_to(PACK).as_posix()
            record: dict = {
                "claim_id": claim_dir.name,
                "filename": path.name,
                "relative_path": relative,
                "extension": path.suffix.lower(),
                "size_bytes": path.stat().st_size,
                "sha256": digest,
            }
            hash_groups[digest].append(relative)

            if path.suffix.lower() == ".pdf":
                record.update(pdf_info(path))
            elif path.suffix.lower() in {".jpg", ".jpeg", ".png"}:
                record.update(image_info(path))
                try:
                    image_hashes[relative] = (dhash(path), claim_dir.name)
                except Exception:
                    record["image_hash_error"] = True

            files.append(record)

    exact_duplicates = [paths for paths in hash_groups.values() if len(paths) > 1]

    near_duplicates = []
    image_items = list(image_hashes.items())
    for i, (left_path, (left_hash, left_claim)) in enumerate(image_items):
        for right_path, (right_hash, right_claim) in image_items[i + 1:]:
            distance = hamming(left_hash, right_hash)
            if distance <= 3:
                near_duplicates.append({
                    "left": left_path,
                    "right": right_path,
                    "left_claim_id": left_claim,
                    "right_claim_id": right_claim,
                    "dhash_distance": distance,
                })

    claim_ids_indexed = {item["claim_id"] for item in claims_index}
    claim_dirs = {p.name for p in CLAIMS.iterdir() if p.is_dir()}
    gold_ids = {item["claim_id"] for item in gold}

    summary = {
        "claim_count_index": len(claims_index),
        "claim_count_directories": len(claim_dirs),
        "claim_count_missing_directory": sorted(claim_ids_indexed - claim_dirs),
        "claim_count_missing_index": sorted(claim_dirs - claim_ids_indexed),
        "file_count": len(files),
        "pdf_count": sum(f["extension"] == ".pdf" for f in files),
        "jpg_count": sum(f["extension"] == ".jpg" for f in files),
        "native_text_pdf_count": sum(f.get("classification") == "native_text" for f in files),
        "scanned_or_text_sparse_pdf_count": sum(f.get("classification") == "scanned_or_text_sparse" for f in files),
        "pdf_page_count": sum(f.get("page_count", 0) for f in files),
        "gold_claim_count": len(gold),
        "gold_claim_missing_from_pack": sorted(gold_ids - claim_dirs),
        "exact_duplicate_groups": len(exact_duplicates),
        "near_duplicate_image_pairs_distance_le_3": len(near_duplicates),
    }

    report = {
        "summary": summary,
        "claims_index": claims_index,
        "gold_set": gold,
        "files": files,
        "exact_duplicates": exact_duplicates,
        "near_duplicate_image_candidates": near_duplicates,
    }

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "dataset_inventory.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

    lines = [
        "# Dataset Inventory",
        "",
        "Generated from the supplied Starr claims pack.",
        "",
        "## Summary",
        "",
    ]
    for key, value in summary.items():
        lines.append(f"- **{key}:** {value}")
    lines.extend(["", "## Duplicate Candidates", ""])
    lines.append(f"Exact duplicate groups: {len(exact_duplicates)}")
    lines.append(f"Near-duplicate image pairs (dHash distance <= 3): {len(near_duplicates)}")
    (OUT / "dataset_inventory.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
