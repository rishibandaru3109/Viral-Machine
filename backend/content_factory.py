import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
from uuid import uuid4

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from providers.base import Capability
from providers.manager import get_provider_manager
from generators.queue_manager import get_queue_manager

router = APIRouter(prefix="/api/content", tags=["Content Factory"])

STORAGE_DIR = Path(__file__).parent / "storage"
LIBRARY_FILE = STORAGE_DIR / "content_library.json"

NICHES = {
    "horror": "Horror / Creepy Stories",
    "drama": "Drama / Confessions",
    "brainrot": "Brainrot / Absurd Comedy",
    "facts": "Facts / Mysteries",
    "urban_legends": "Urban Legends & Conspiracies",
    "paradoxes": "Mind-Bending Science & Paradoxes",
}

# Production presets for automated workflows
PRODUCTION_PRESETS = {
    "horror_story": {
        "niche": "horror",
        "style": "suspense",
        "pacing_profile": "suspense",
        "voice_id": "andrew",
        "music_volume": 0.14,
        "title": "Unexplained Midnight Phenomena",
    },
    "reddit_drama": {
        "niche": "drama",
        "style": "storytelling",
        "pacing_profile": "storytelling",
        "voice_id": "andrew",
        "music_volume": 0.12,
        "title": "A Secret That Ruined Everything",
    },
    "brainrot_speedrun": {
        "niche": "brainrot",
        "style": "high_energy",
        "pacing_profile": "high_energy",
        "voice_id": "guy",
        "music_volume": 0.15,
        "title": "The Most Chaotic Glitch Ever",
    },
    "fact_bomb": {
        "niche": "facts",
        "style": "high_energy",
        "pacing_profile": "high_energy",
        "voice_id": "brian",
        "music_volume": 0.12,
        "title": "Unsettling Reality Truths",
    },
}


class GenerateRequest(BaseModel):
    niche: str
    idea: str = Field(min_length=5, max_length=500)
    duration: int = Field(default=45, ge=15, le=90)
    style: str = "storytelling"
    pacing_profile: Optional[str] = None


class BatchGenerateRequest(BaseModel):
    niche: str = "horror"
    count: int = Field(default=3, ge=1, le=5)
    auto_enqueue: bool = False
    style: Optional[str] = None
    voice_id: Optional[str] = None
    visual_mode: str = "background_footage"
    footage_category: Optional[str] = None


class SaveRequest(BaseModel):
    content: dict


def read_library():
    STORAGE_DIR.mkdir(parents=True, exist_ok=True)
    if not LIBRARY_FILE.exists():
        return []
    try:
        data = json.loads(LIBRARY_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except (json.JSONDecodeError, OSError):
        return []


def write_library(items):
    STORAGE_DIR.mkdir(parents=True, exist_ok=True)
    LIBRARY_FILE.write_text(
        json.dumps(items, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


def build_script(request: GenerateRequest) -> Dict[str, Any]:
    niche = request.niche.lower().strip()
    if niche not in NICHES:
        niche = "horror"

    idea = request.idea.strip()
    short_idea = idea.rstrip(".!?")

    hooks = {
        "horror": f"Whatever you do, don't ignore this warning about {short_idea.lower()}.",
        "drama": f"Nobody was ever supposed to discover this about {short_idea.lower()}.",
        "brainrot": f"This is what happens when {short_idea.lower()} goes completely off the rails.",
        "facts": f"Here is an unsettling truth about {short_idea.lower()} you won't forget.",
        "urban_legends": f"The government covered up what happened with {short_idea.lower()}.",
        "paradoxes": f"Physicists cannot explain this paradox about {short_idea.lower()}.",
    }

    structures = {
        "horror": [
            (
                f"It began with one chilling discovery: {short_idea}.",
                "Dark ominous shadows creeping through an abandoned gothic hallway, 8k cinematic photography, vertical 9:16",
            ),
            (
                "At first, there seemed to be a logical explanation. Then the noises started again.",
                "Eerie silhouette standing by a misty foggy window at midnight, cinematic atmospheric lighting",
            ),
            (
                "When they inspected the security cameras, the timestamps were missing entirely.",
                "Glitching static surveillance camera screen glowing in a pitch black room, ultra-detailed",
            ),
            (
                "And that's when they realized: whatever was inside wasn't trying to leave. It was waiting.",
                "Ancient heavy wooden door slowly creaking open into bottomless abyss, volumetric moonlight rays",
            ),
        ],
        "drama": [
            (
                f"This story began the day {short_idea}.",
                "A tense emotional confrontation inside a rain-streaked modern apartment, moody neo-noir cinema",
            ),
            (
                "Everyone assumed the situation was simple, until one hidden message was found.",
                "Glowing smartphone screen showing a shocking secret text message on dark wooden table",
            ),
            (
                "The argument exploded, and family ties completely shattered within minutes.",
                "Dramatic broken glass reflecting shattered reflections under dramatic amber streetlights",
            ),
            (
                "Now the question is: would you have walked away, or demanded the truth?",
                "Pensive solitary figure walking down an empty city boulevard at dusk, cinematic framing",
            ),
        ],
        "brainrot": [
            (
                f"Imagine waking up and {short_idea} is literally taking over the universe.",
                "Surreal neon cyberpunk city with floating holographic meme symbols, colorful chaos",
            ),
            (
                "Level 100 Ohio energy immediately invaded the mainframe at three in the morning.",
                "Explosion of retro neon lasers, dynamic pixel particles and glitch vortex in vertical format",
            ),
            (
                "The simulation tried to reboot itself, but the bandwidth was already cooked.",
                "Digital matrix wireframe dissolving into liquid chrome rainbow waves, ultra-detailed 8k",
            ),
            (
                "If you made it this far without crying, you officially have infinite aura.",
                "Golden glowing trophy crowned with neon lightning bolts floating in space, vertical 9:16",
            ),
        ],
        "facts": [
            (
                f"Did you know that {short_idea} defies our understanding of reality?",
                "Macro extreme close-up of a glowing quantum subatomic crystal, national geographic scientific photography",
            ),
            (
                "Beneath the surface lies a mechanism that scientists only mapped recently.",
                "Intricate clockwork gears interwoven with luminous bio-luminescent tendrils, 8k vertical render",
            ),
            (
                "Every single calculation made about this phenomenon turned out to be completely backwards.",
                "Cosmic star cluster nebula expanding in deep dark galaxy space, vibrant purple and gold hues",
            ),
            (
                "The next time you see this, remember that nothing around you is as stable as it seems.",
                "Earth viewed from low orbit with mesmerizing glowing aurora borealis dancing across atmosphere",
            ),
        ],
        "urban_legends": [
            (
                f"In 1984, an expedition vanished while investigating {short_idea}.",
                "Sepia vintage classified document folder stamped top secret with faded vintage photograph",
            ),
            (
                "Locals warned researchers never to set foot near the coordinates after sundown.",
                "Misty dense pine forest shrouded in dense supernatural fog with mysterious distant lights",
            ),
            (
                "When the search party arrived, only a single audio recorder remained running.",
                "Vintage reel-to-reel magnetic tape spinning in dimly lit bunker, cinematic suspense",
            ),
            (
                "To this day, the area is sealed with electric barbed fencing.",
                "Ominous restricted area hazard warning sign on rusty chain link fence in storm",
            ),
        ],
        "paradoxes": [
            (
                f"If {short_idea}, then time travel creates a paradox that destroys logic.",
                "Endless recursive spiral staircase twisting through cosmic space, M.C. Escher aesthetic",
            ),
            (
                "Consider the consequence: the effect happens before the cause can even occur.",
                "Glass hourglass where sands of time are falling upwards into infinity, glowing quantum particles",
            ),
            (
                "Theoretical physics states this should collapse spacetime into a singularity.",
                "Mesmerizing gravitational lensing warping starlight around an event horizon black hole",
            ),
            (
                "Which means either our laws of nature are wrong, or reality isn't real.",
                "Mirrored geometric kaleidoscope splitting light into infinite multidimensional prisms",
            ),
        ],
    }

    niche_structure = structures.get(niche, structures["horror"])

    scenes_output = []
    for index, (narration, prompt) in enumerate(niche_structure):
        scenes_output.append({
            "scene": index + 1,
            "scene_number": index + 1,
            "narration": narration,
            "visual_description": prompt,
            "duration_seconds": 4,
        })

    # Recommended voice
    voice_map = {
        "horror": "andrew",
        "drama": "andrew",
        "brainrot": "guy",
        "facts": "brian",
        "urban_legends": "andrew",
        "paradoxes": "brian",
    }

    pacing = request.pacing_profile or request.style or "storytelling"

    return {
        "id": str(uuid4()),
        "niche": niche,
        "niche_label": NICHES.get(niche, "Special"),
        "idea": idea,
        "duration": request.duration,
        "style": pacing,
        "pacing_profile": pacing,
        "title": short_idea[:75].title(),
        "hook": hooks.get(niche, hooks["horror"]),
        "scenes": scenes_output,
        "cta": "Double-tap if this gave you chills. Follow for part 2.",
        "caption": f"{short_idea} — What would you have done?",
        "hashtags": [
            f"#{niche}",
            "#shorts",
            "#storytime",
            "#viral",
            "#mystery",
        ],
        "voice_id": voice_map.get(niche, "christopher"),
        "created_at": datetime.now(timezone.utc).isoformat(),
        "engine": "viral-procedural-v2",
    }


@router.post("/generate")
def generate_content(request: GenerateRequest):
    return build_script(request)


@router.post("/batch-generate")
def batch_generate(request: BatchGenerateRequest):
    """Generates multiple unique viral scripts and optionally pushes them to queue."""
    niche = request.niche.lower().strip()
    if niche not in NICHES:
        niche = "horror"

    sample_ideas = {
        "horror": [
            "A knock on the basement door from the inside",
            "The mirror reflection that smiled 2 seconds late",
            "An old radio picking up future emergency broadcasts",
            "A shadow in the family photo that wasn't there when taken",
            "The secret basement hidden beneath the wooden stairs",
        ],
        "drama": [
            "Finding out my best friend was secretly my competitor",
            "The inheritance letter that excluded the favorite sibling",
            "Overhearing the wedding planner confess to the groom",
            "A forgotten diary revealing why our neighbors moved away",
            "The anonymous gift sent to our address every December",
        ],
        "brainrot": [
            "Ohio rizz wizard teleports into subway surfers gameplay",
            "Skibidi toilet accidentally gains sentient artificial intelligence",
            "Banning grimace shake in 47 countries simultaneously",
            "Infinite aura glitch unlocked by drinking three energy drinks",
            "The speedrun world record for getting kicked out of Walmart",
        ],
        "facts": [
            "Why the deep ocean is colder than outer space",
            "The ancient underground city carved for 20,000 people",
            "How trees communicate with each other through fungal networks",
            "The sound that caused an entire town to lose sleep for months",
            "What happens if Earth stops spinning for just one second",
        ],
        "urban_legends": [
            "The vanishing island that was on maps for 200 years",
            "The radio station in Russia broadcasting a buzzing sound since 1982",
            "The phantom hitchhiker seen along route 66 every thunderstorm",
            "The classified subway line underneath the Kremlin",
            "The lighthouse where all three keepers disappeared without a struggle",
        ],
        "paradoxes": [
            "The grandfather paradox and the multiverse split",
            "Bootstrap paradox: creating an object with no origin",
            "Schrodinger's cat observed from the quantum perspective",
            "The Fermi Paradox: why the cosmos is deafeningly silent",
            "Zeno's paradox: how motion might be an optical illusion",
        ],
    }

    ideas = sample_ideas.get(niche, sample_ideas["horror"])
    count = min(request.count, len(ideas))

    scripts = []
    for i in range(count):
        req = GenerateRequest(
            niche=niche,
            idea=ideas[i],
            duration=45,
            style=request.style or "storytelling",
        )
        script = build_script(req)
        scripts.append(script)

    enqueued_jobs = []
    if request.auto_enqueue:
        queue = get_queue_manager()
        for s in scripts:
            job = queue.enqueue(
                script_data=s,
                voice_id=request.voice_id or s.get("voice_id"),
                style=request.style or s.get("style"),
                resolution_preset="fast_preview",
                visual_mode=request.visual_mode,
                footage_category=request.footage_category,
            )
            enqueued_jobs.append(job)

    return {
        "status": "success",
        "niche": niche,
        "count": len(scripts),
        "scripts": scripts,
        "auto_enqueued": request.auto_enqueue,
        "queued_jobs": enqueued_jobs,
    }


@router.get("/library")
def get_library():
    items = read_library()
    return {"items": items, "total": len(items)}


@router.post("/save")
def save_content(request: SaveRequest):
    content = request.content
    if not isinstance(content, dict) or not content.get("id"):
        raise HTTPException(status_code=400, detail="Invalid content draft")

    items = read_library()
    if any(item.get("id") == content["id"] for item in items):
        raise HTTPException(status_code=409, detail="This draft is already saved")

    items.insert(0, content)
    write_library(items)
    return {"saved": True, "item": content}


@router.delete("/{content_id}")
def delete_content(content_id: str):
    items = read_library()
    updated = [item for item in items if item.get("id") != content_id]

    if len(updated) == len(items):
        raise HTTPException(status_code=404, detail="Draft not found")

    write_library(updated)
    return {"deleted": True, "id": content_id}
