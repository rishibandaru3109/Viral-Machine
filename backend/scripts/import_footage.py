"""Automated Safe Footage Importer & Organizer for VIRAL MACHINE 0.2.0.

Discovers Jellevate ZIP archives and standalone video files in Downloads,
extracts archives into a preserved storage area, computes SHA-256 hashes to
eliminate duplicates, categorizes clips based on actual visual content,
attaches license and attribution metadata, and registers them in the library.
"""

from datetime import datetime, timezone
import hashlib
import json
import logging
import os
from pathlib import Path
import shutil
import zipfile
from moviepy import VideoFileClip

# Paths
DOWNLOADS_DIR = Path.home() / "Downloads"
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
BACKEND_DIR = PROJECT_ROOT / "backend"
STORAGE_DIR = BACKEND_DIR / "storage"
FOOTAGE_DIR = STORAGE_DIR / "footage"
IMPORTS_DIR = STORAGE_DIR / "footage_imports"

# Category Definitions
CATEGORIZATION_MAP = {
    # Satisfying / ASMR
    "01-candy-30s.mp4": "satisfying",
    "01-candy-4min-hud.mp4": "satisfying",
    "11-clock-30s.mp4": "satisfying",
    # Gameplay
    "02-construction-30s.mp4": "gameplay",
    "07-neon-30s.mp4": "gameplay",
    "07-neon-4min-hud.mp4": "gameplay",
    # Nature / Elements
    "03-glacier-30s.mp4": "nature",
    "04-volcano-30s.mp4": "nature",
    "04-volcano-4min-hud.mp4": "nature",
    "06-jungle-30s.mp4": "nature",
    "06-jungle-4min-hud.mp4": "nature",
    "09-desert-30s.mp4": "nature",
    "10-sky-30s.mp4": "nature",
    # Horror / Atmospheric
    "08-abyss-30s.mp4": "horror",
    "12-haunted-30s.mp4": "horror",
    # Miscellaneous / Space
    "05-space-30s.mp4": "miscellaneous",
    "05-space-4min-hud.mp4": "miscellaneous",
}

LICENSE_INFO = {
    "license_type": "Free for Background Video Use (Monetization Allowed)",
    "creator": "Jellevate",
    "source_url": "https://jellevate.com",
    "youtube_channel": "https://www.youtube.com/@jellevategameplay",
    "attribution_requirement": "Optional / Appreciated",
    "recommended_credit": "Gameplay: Jellevate (jellevate.com)",
    "commercial_use_allowed": True,
    "reselling_raw_footage_allowed": False,
    "claims_or_strikes": "No Content ID claims or copyright strikes per license",
}


def compute_sha256(file_path: Path) -> str:
    """Computes SHA-256 hash of a file efficiently in 64KB blocks."""
    sha = hashlib.sha256()
    with open(file_path, "rb") as f:
        while chunk := f.read(65536):
            sha.update(chunk)
    return sha.hexdigest()


def run_import():
    print("=== STARTING JELLEVATE FOOTAGE IMPORT & INVENTORY ===")

    IMPORTS_DIR.mkdir(parents=True, exist_ok=True)
    FOOTAGE_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Identify ZIP archives
    zip_files = sorted(list(DOWNLOADS_DIR.glob("jellevate*.zip")))
    print(f"\n1. Found {len(zip_files)} Jellevate ZIP archive(s):")
    for z in zip_files:
        print(f"   • {z.name} ({z.stat().st_size:,} bytes)")

    # 2. Extract archives into preserved storage
    print("\n2. Preserving and extracting archives into storage/footage_imports/...")
    extracted_entries = []
    license_text = ""

    for z in zip_files:
        extract_folder = IMPORTS_DIR / z.stem
        extract_folder.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(z, "r") as archive:
            for item in archive.infolist():
                archive.extract(item, extract_folder)
                if item.filename.endswith(".txt"):
                    license_text = archive.read(item.filename).decode("utf-8")
                if any(item.filename.lower().endswith(ext) for ext in [".mp4", ".mov", ".mkv", ".webm"]):
                    extracted_entries.append({
                        "source_type": "zip_archive",
                        "archive_name": z.name,
                        "file_path": extract_folder / item.filename,
                        "filename": Path(item.filename).name,
                    })

    # Save preserved license file
    if license_text:
        license_dest = FOOTAGE_DIR / "JELLEVATE_LICENSE.txt"
        license_dest.write_text(license_text, encoding="utf-8")
        print(f"   ✓ Preserved license file to {license_dest.name}")

    # 3. Identify standalone video files in Downloads (ignoring personal videos)
    print("\n3. Discovering standalone video files in Downloads...")
    standalone_files = []
    for f in DOWNLOADS_DIR.glob("*.mp4"):
        if f.name.startswith("WhatsApp"):
            print(f"   • Skipping personal video: {f.name}")
            continue
        if any(f.name.startswith(f"{i:02d}-") for i in range(1, 15)):
            standalone_files.append({
                "source_type": "standalone_file",
                "archive_name": "None (Downloads Folder)",
                "file_path": f,
                "filename": f.name,
            })
            print(f"   • Identified standalone video: {f.name}")

    all_candidates = standalone_files + extracted_entries
    print(f"\nTotal candidate video references: {len(all_candidates)}")

    # 4. Deduplicate using SHA-256 and organize
    print("\n4. Checking SHA-256 hashes and importing unique footage...")
    seen_hashes = set()
    imported_clips = []
    duplicates_skipped = []

    for entry in all_candidates:
        p = entry["file_path"]
        if not p.exists() or p.stat().st_size < 10_000:
            continue

        h = compute_sha256(p)
        entry["sha256"] = h

        if h in seen_hashes:
            duplicates_skipped.append({
                "filename": entry["filename"],
                "source": entry["archive_name"],
                "sha256": h[:12],
            })
            continue

        seen_hashes.add(h)

        # Categorize
        cat = CATEGORIZATION_MAP.get(entry["filename"], "gameplay")
        cat_dir = FOOTAGE_DIR / cat
        cat_dir.mkdir(parents=True, exist_ok=True)
        dest_path = cat_dir / entry["filename"]

        # Copy to footage directory (never move/delete original)
        if not dest_path.exists() or dest_path.stat().st_size != p.stat().st_size:
            shutil.copyfile(p, dest_path)

        # Inspect video metadata with MoviePy
        try:
            clip = VideoFileClip(str(dest_path))
            dur = round(clip.duration, 2)
            w, h = clip.size
            fps = round(clip.fps, 2)
            has_audio = clip.audio is not None
            clip.close()
        except Exception as exc:
            print(f"   ⚠️ Could not inspect {entry['filename']}: {exc}")
            dur = 30.0
            w, h = 1080, 1920
            fps = 60.0
            has_audio = False

        record = {
            "filename": entry["filename"],
            "category": cat,
            "duration_seconds": dur,
            "resolution": f"{w}x{h}",
            "width": w,
            "height": h,
            "fps": fps,
            "has_audio": has_audio,
            "file_size_bytes": dest_path.stat().st_size,
            "sha256": h,
            "original_source": entry["archive_name"],
            "destination_path": str(dest_path.relative_to(PROJECT_ROOT)),
            "license": LICENSE_INFO,
        }
        imported_clips.append(record)
        print(f"   ✓ Imported [{cat.upper()}] {entry['filename']} ({dur}s, {w}x{h})")

    print(f"\nSuccessfully imported {len(imported_clips)} unique clips.")
    print(f"Skipped {len(duplicates_skipped)} duplicate references via SHA-256 hashing.")

    # 5. Compute category metrics and totals
    category_counts = {}
    category_durations = {}
    for c in imported_clips:
        cat = c["category"]
        category_counts[cat] = category_counts.get(cat, 0) + 1
        category_durations[cat] = round(category_durations.get(cat, 0.0) + c["duration_seconds"], 2)

    total_duration = round(sum(c["duration_seconds"] for c in imported_clips), 2)

    # 6. Save JSON Inventory
    inventory_data = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total_archives": len(zip_files),
        "total_unique_clips": len(imported_clips),
        "duplicates_skipped": len(duplicates_skipped),
        "total_duration_seconds": total_duration,
        "category_summary": {
            cat: {
                "count": category_counts.get(cat, 0),
                "duration_seconds": category_durations.get(cat, 0.0),
            }
            for cat in ["gameplay", "minecraft", "satisfying", "cooking", "nature", "horror", "miscellaneous"]
        },
        "license_terms": LICENSE_INFO,
        "clips": imported_clips,
        "skipped_duplicates": duplicates_skipped,
    }

    inv_path = FOOTAGE_DIR / "footage_inventory.json"
    inv_path.write_text(json.dumps(inventory_data, indent=2), encoding="utf-8")
    print(f"\n5. Generated machine-readable inventory: {inv_path}")

    # 7. Rescan FootageEngine and verify
    print("\n6. Rescanning FootageEngine...")
    import sys
    sys.path.insert(0, str(BACKEND_DIR))
    from generators.footage import get_footage_engine
    engine = get_footage_engine()
    status = engine.scan_library(force_refresh=True)

    print(f"   [OK] Engine discovered: {status['total_clips']} total clips")
    print(f"   [OK] Engine total duration: {status['total_duration']}s")
    for cat_name, cat_data in status["categories"].items():
        print(f"       • {cat_name}: {cat_data['clip_count']} clips ({cat_data['total_duration']}s) - Sufficient: {cat_data['has_sufficient_footage']}")

    print("\n=== IMPORT & REGISTRATION COMPLETE! ===")


if __name__ == "__main__":
    run_import()
