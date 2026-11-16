"""Thumbnail and Content Packaging Engine for VIRAL MACHINE 2.0.

Provides programmatic thumbnail creation, A/B variant generation,
and optimized titles/descriptions/hashtags without paid graphic design tools:
- High-contrast 1080x1920 vertical thumbnail rasterization via Pillow
- Dramatic typography with heavy drop-shadows and neon accent highlights
- Multi-variant packaging generation (Variant A: Suspense Question, Variant B: High-Stakes Taboo)
"""

import json
from pathlib import Path
from typing import Any, Dict, List, Optional
from PIL import Image, ImageDraw, ImageFont

STORAGE_DIR = Path(__file__).parent.parent / "storage"
IMAGES_DIR = STORAGE_DIR / "images"


class ContentPackagingService:
    """Generates optimized metadata and programmatic thumbnail graphics."""

    def __init__(self):
        IMAGES_DIR.mkdir(parents=True, exist_ok=True)

    def generate_packaging_metadata(
        self,
        title: str,
        concept: str,
        genre: str = "Mystery",
        channel_handle: str = "@hitverse001"
    ) -> Dict[str, Any]:
        """Generates SEO-optimized titles, descriptions, and hashtags."""
        clean_title = title.replace("[", "").replace("]", "").strip()

        # Generate 2 Title Variants
        title_variant_a = f"{clean_title} (Don't Look Behind You)"[:95]
        title_variant_b = f"The Secret Nobody Told You About {clean_title}"[:95]

        # Generate Hashtags
        tags = ["#shorts", "#mystery", "#storytime", "#hitverse", "#creepypasta", "#unsolved"]
        if "ai" in clean_title.lower() or "tech" in clean_title.lower():
            tags.extend(["#technology", "#engineering", "#programming"])
        elif "space" in clean_title.lower() or "quantum" in clean_title.lower():
            tags.extend(["#science", "#quantum", "#physics"])

        desc = (
            f"{clean_title} — An original Hit-Verse production.\n\n"
            f"{concept}\n\n"
            f"Watch complete series on {channel_handle}.\n\n"
            f"{' '.join(tags)}"
        )

        return {
            "title_variants": [title_variant_a, title_variant_b],
            "description": desc,
            "tags": tags,
            "recommended_title": title_variant_a
        }

    def render_programmatic_thumbnail(
        self,
        thumbnail_id: str,
        headline_text: str,
        subtext: str = "HIT-VERSE EXCLUSIVE",
        bg_color_top: str = "#0f172a",
        bg_color_bottom: str = "#020617",
        accent_color: str = "#38bdf8"
    ) -> str:
        """
        Renders a high-retention 1080x1920 vertical thumbnail with dramatic lighting,
        embossed typography, and high-visibility contrast.
        """
        w, h = 1080, 1920
        img = Image.new("RGB", (w, h), (10, 12, 18))
        draw = ImageDraw.ImageDraw(img)

        # 1. Background Gradient
        r1, g1, b1 = int(bg_color_top[1:3], 16), int(bg_color_top[3:5], 16), int(bg_color_top[5:7], 16)
        r2, g2, b2 = int(bg_color_bottom[1:3], 16), int(bg_color_bottom[3:5], 16), int(bg_color_bottom[5:7], 16)

        for y in range(0, h, 6):
            factor = y / h
            r = int(r1 + (r2 - r1) * factor)
            g = int(g1 + (g2 - g1) * factor)
            b = int(b1 + (b2 - b1) * factor)
            draw.rectangle([0, y, w, y + 6], fill=(r, g, b))

        # 2. Dramatic Center Glow / Anomaly Silhouette
        cx, cy = w // 2, int(h * 0.45)
        for rad in range(380, 40, -30):
            glow_alpha = int(255 * (1.0 - rad / 380))
            draw.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], outline=(20, 50, 90), width=6)

        # Mysterious Center Doorway / Portal Silhouette
        portal_w = 320
        portal_h = 560
        draw.rectangle([cx - portal_w // 2, cy - portal_h // 2, cx + portal_w // 2, cy + portal_h // 2], fill=(4, 5, 8))
        draw.rectangle([cx - portal_w // 2 - 12, cy - portal_h // 2 - 12, cx + portal_w // 2 + 12, cy + portal_h // 2 + 12], outline=(56, 189, 248), width=8)

        # Reaching Silhouette Shadow
        draw.ellipse([cx - 40, cy - portal_h // 2 + 80, cx + 40, cy - portal_h // 2 + 160], fill=(2, 3, 5))
        draw.rectangle([cx - 30, cy - portal_h // 2 + 160, cx + 30, cy + 120], fill=(2, 3, 5))

        # 3. Badges and Framing Top Bar
        draw.rectangle([60, 100, w - 60, 180], fill=(15, 23, 42))
        draw.rectangle([60, 100, w - 60, 180], outline=(56, 189, 248), width=3)

        # 4. Large Dramatic Text Blocks
        # Top Badge Text
        draw.text((w // 2 - 180, 122), subtext, fill=(56, 189, 248))

        # Main Impact Headline (Split into 2-3 words per line)
        words = headline_text.upper().split()
        lines = []
        for i in range(0, len(words), 3):
            lines.append(" ".join(words[i : i + 3]))

        start_y = int(h * 0.68)
        for l_idx, line in enumerate(lines[:3]):
            line_y = start_y + l_idx * 110
            # Black Drop Shadow
            for dx, dy in [(-4, -4), (4, -4), (-4, 4), (4, 4), (0, 6), (6, 0)]:
                draw.text((80 + dx, line_y + dy), line, fill=(0, 0, 0))
            # Primary Yellow/Cyan Text
            text_color = (255, 255, 0) if l_idx == 1 else (255, 255, 255)
            draw.text((80, line_y), line, fill=text_color)

        # Bottom Call to Action Banner
        draw.rectangle([0, h - 140, w, h], fill=(2, 6, 23))
        draw.line([0, h - 140, w, h - 140], fill=(56, 189, 248), width=4)
        draw.text((w // 2 - 160, h - 95), "TAP TO WATCH PART 1", fill=(255, 255, 255))

        out_path = IMAGES_DIR / f"{thumbnail_id}.png"
        img.save(out_path, format="PNG")
        return str(out_path.resolve())


_packaging_service_instance: Optional[ContentPackagingService] = None


def get_content_packaging_service() -> ContentPackagingService:
    global _packaging_service_instance
    if _packaging_service_instance is None:
        _packaging_service_instance = ContentPackagingService()
    return _packaging_service_instance
