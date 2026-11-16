"""Visual Generation Engine for VIRAL MACHINE 0.2.0.

Cloud-first vertical 9:16 (1080x1920) visual synthesis with procedural local fallback.
Converts script scenes into matched visual assets.
"""

import asyncio
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

from providers.base import Capability
from providers.manager import get_provider_manager
from providers.pollinations_provider import PollinationsProvider
from providers.local_providers import LocalVisualsProvider

logger = logging.getLogger("viral_machine.visuals")


class VisualsEngine:
    """Orchestrates scene-by-scene visual asset creation."""

    def __init__(self, storage_dir: Optional[Path] = None):
        self.storage_dir = storage_dir or (Path(__file__).parent.parent / "storage" / "images")
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        self.manager = get_provider_manager()

    async def generate_scene_visual(
        self,
        script_id: str,
        scene_num: int,
        scene_type: str,
        narration: str,
        niche: str,
        width: int = 1080,
        height: int = 1920,
    ) -> Dict[str, Any]:
        """Generates a single 1080x1920 visual asset for a scene."""
        scene_dir = self.storage_dir / script_id
        scene_dir.mkdir(parents=True, exist_ok=True)
        output_path = scene_dir / f"scene_{scene_num}_{scene_type}.png"

        active_provider = self.manager.get_active_provider(Capability.IMAGE_GENERATION)

        # 1. Try Cloud-First AI Visual Generator (Pollinations)
        if isinstance(active_provider, PollinationsProvider):
            try:
                prompt = active_provider.build_scene_prompt(niche, narration)
                res = await active_provider.generate_image(
                    prompt=prompt,
                    output_image_path=output_path,
                    width=width,
                    height=height,
                )
                res["scene"] = scene_num
                res["type"] = scene_type
                res["provider"] = active_provider.provider_id
                return res
            except Exception as exc:
                logger.warning(
                    f"Cloud image generation failed ({exc}). Putting cloud provider on 60s cooldown and falling back to local procedural generator."
                )
                active_provider.trigger_cooldown(60)

        # 2. Local Fallback Generator (Pillow Procedural)
        local_provider: LocalVisualsProvider = self.manager.get_provider("local_pillow") # type: ignore
        res = local_provider.render_scene_card(
            scene_num=scene_num,
            narration=narration,
            niche=niche,
            output_image_path=output_path,
            width=width,
            height=height,
        )
        res["scene"] = scene_num
        res["type"] = scene_type
        return res

    async def generate_script_visuals(
        self,
        script_data: Dict[str, Any],
        width: int = 1080,
        height: int = 1920,
    ) -> List[Dict[str, Any]]:
        """Generates visual assets for all scenes (Hook + Scenes + CTA) in parallel/sequence."""
        script_id = script_data.get("id", "draft")
        niche = script_data.get("niche", "horror")
        scenes = script_data.get("scenes", [])
        hook_text = script_data.get("hook", "")
        cta_text = script_data.get("cta", "")

        tasks = []

        # Hook scene (Scene 0)
        tasks.append(
            self.generate_scene_visual(
                script_id=script_id,
                scene_num=0,
                scene_type="hook",
                narration=hook_text,
                niche=niche,
                width=width,
                height=height,
            )
        )

        # Main narrative scenes
        for sc in scenes:
            scene_idx = sc.get("scene", 1)
            narration = sc.get("narration", "")
            tasks.append(
                self.generate_scene_visual(
                    script_id=script_id,
                    scene_num=scene_idx,
                    scene_type="scene",
                    narration=narration,
                    niche=niche,
                    width=width,
                    height=height,
                )
            )

        # CTA scene
        cta_idx = len(scenes) + 1
        tasks.append(
            self.generate_scene_visual(
                script_id=script_id,
                scene_num=cta_idx,
                scene_type="cta",
                narration=cta_text,
                niche=niche,
                width=width,
                height=height,
            )
        )

        results = await asyncio.gather(*tasks, return_exceptions=True)

        final_visuals: List[Dict[str, Any]] = []
        for idx, res in enumerate(results):
            if isinstance(res, Exception):
                logger.error(f"Visual generation failed for index {idx}: {res}")
                # Emergency fallback to local procedural card
                local_provider: LocalVisualsProvider = self.manager.get_provider("local_pillow") # type: ignore
                fallback_path = self.storage_dir / script_id / f"scene_{idx}_fallback.png"
                fallback_res = local_provider.render_scene_card(
                    scene_num=idx,
                    narration="Scene visual asset loading...",
                    niche=niche,
                    output_image_path=fallback_path,
                )
                final_visuals.append(fallback_res)
            else:
                final_visuals.append(res)

        return final_visuals


# Global engine instance
_GLOBAL_VISUALS_ENGINE: Optional[VisualsEngine] = None


def get_visuals_engine() -> VisualsEngine:
    global _GLOBAL_VISUALS_ENGINE
    if _GLOBAL_VISUALS_ENGINE is None:
        _GLOBAL_VISUALS_ENGINE = VisualsEngine()
    return _GLOBAL_VISUALS_ENGINE
