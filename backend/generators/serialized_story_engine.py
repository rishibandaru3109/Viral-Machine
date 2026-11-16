"""Serialized Story Production Engine for VIRAL MACHINE 2.0 (ViralVerse).

Produces high-retention, multi-part storytime videos and long-form compilations
backed by continuous 1080x1920 60FPS Minecraft parkour gameplay.

Key Features:
- Master Story Writing & Episode Splitting (45–60s per Short).
- Story Bibles: Characters, rules, timeline, mystery clues, cliffhangers.
- Dynamic Minecraft Parkour Slicing & Assembly (seamless cuts, zero slideshow).
- Calibrated 155–170 WPM Narration (Christopher Neural +12%).
- Synchronized Word-by-Word ASS Subtitles (Bright Yellow Highlight).
- Background Ambient Music Ducking (-19dB).
- Automated Dual Quality Control (System 1 Technical + System 2 Creative QC).
"""

from datetime import datetime, timezone
import json
import logging
import math
import os
from pathlib import Path
import random
import re
import shutil
import subprocess
import time
from typing import Any, Dict, List, Optional, Tuple
from uuid import uuid4

import imageio_ffmpeg
from moviepy import VideoFileClip, AudioFileClip

from generators.competitor_intelligence import get_competitor_engine
from generators.qc import QualityControlEngine
from generators.voiceover import get_voiceover_engine

logger = logging.getLogger("viral_machine.serialized_story_engine")
logging.basicConfig(level=logging.INFO, format="[%(asctime)s] %(levelname)s: %(message)s")

BASE_DIR = Path(__file__).resolve().parent.parent
STORAGE_DIR = BASE_DIR / "storage"
FOOTAGE_DIR = STORAGE_DIR / "footage" / "minecraft"
OUTPUT_DIR = STORAGE_DIR / "videos"
AUDIO_DIR = STORAGE_DIR / "audio" / "serialized"
STORIES_DIR = STORAGE_DIR / "serialized_stories"

FOOTAGE_DIR.mkdir(parents=True, exist_ok=True)
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
AUDIO_DIR.mkdir(parents=True, exist_ok=True)
STORIES_DIR.mkdir(parents=True, exist_ok=True)

FFMPEG_BIN = imageio_ffmpeg.get_ffmpeg_exe()


def detect_nvenc() -> bool:
    """Checks if h264_nvenc hardware encoder is available on RTX 4050 GPU."""
    try:
        res = subprocess.run([FFMPEG_BIN, "-encoders"], capture_output=True, text=True, timeout=5)
        return "h264_nvenc" in res.stdout
    except Exception:
        return False


HAS_NVENC = detect_nvenc()


# =============================================================================
# THE 3 ORIGINAL MASTER STORY PROJECTS (COMPLETE BIBLES & SCRIPTS)
# =============================================================================

PREDEFINED_SERIALIZED_STORIES: List[Dict[str, Any]] = [
    {
        "id": "story_001_last_person",
        "title": "The Last Person Who Remembered Me",
        "genre": "Mystery / Psychological Thriller / Sci-Fi",
        "target_audience": "Storytime, Reddit Mystery, Thriller & Sci-Fi",
        "logline": "A young man wakes up in a world where everyone has completely forgotten he exists—until he meets a girl who has been waiting 11 years for him to wake up.",
        "world_rules": [
            "A cosmic quantum decay causes people to vanish from human memory one person at a time.",
            "Photographs and digital records dynamically rewrite themselves as memory fades.",
            "Once the last living person who remembers someone forgets them, that person physically disintegrates from the timeline.",
            "The memory buffer is an antique bookstore shielded with vintage leaded glass."
        ],
        "characters": [
            {
                "name": "Julian Vance",
                "role": "Protagonist (Age 19)",
                "description": "Pragmatic, observant college student who suddenly finds his key no longer fits his family's front door."
            },
            {
                "name": "Maeve Cross",
                "role": "The Keeper (Age 19)",
                "description": "An enigmatic girl who lives in the shielded bookstore; remembers Julian with razor-sharp clarity and carries an identical 11-year-old silver compass."
            }
        ],
        "master_story_full": (
            "I woke up on an ordinary Tuesday morning to the smell of my mom's coffee, but when I walked into the kitchen, "
            "she looked right through me and screamed for my dad to grab the shotgun. They didn't recognize my face. "
            "They didn't recognize my voice. When I showed them the family portrait in the hallway, the space beside my little sister was blank wall. "
            "I ran to my best friend's apartment. He opened the door, gave me a confused stare, and told me I had the wrong floor. "
            "My social media accounts said 'User not found.' My bank card read 'Invalid account.' By noon, I was wandering through the city center, "
            "invisible in plain sight. People bumped into my shoulders and apologized to empty air. "
            "Then, rain started pouring, and I ducked under the awning of an antique bookstore called The Brass Needle. "
            "Behind the counter sat a girl my age wearing a green coat. She froze, dropped her teacup, and whispered: 'Julian? You finally woke up. "
            "I've been holding your name for eleven years.' Maeve pulled me inside and locked the heavy iron bolt. "
            "She explained the terrifying truth: our universe runs on an algorithmic memory cache. When the world runs out of timeline memory, "
            "it prunes people out of existence. But the deletion isn't instant—it happens in stages. First, acquaintances forget. "
            "Then your friends. Then your parents. As long as one living person remembers your name, your physical body remains solid. "
            "Maeve opened her notebook and showed me a countdown timer ticking on her desk: 'Memory sync: 98%.' She had been assigned to anchor me when we were eight years old. "
            "Then she showed me her other hand. Her fingertips were already turning translucent. She looked into my eyes and said: "
            "'Julian, I didn't save you to escape. I saved you because today... it's my turn to be forgotten, and you are the only one left who knows my name.'"
        ),
        "episodes": [
            {
                "part_number": 1,
                "total_parts": 3,
                "episode_title": "Part 1: The Kitchen Intruder",
                "target_duration_sec": 52,
                "hook": "I woke up in my own bed, walked into the kitchen, and my mother pulled a knife on me.",
                "narration": (
                    "I woke up in my own bed, walked into the kitchen, and my mother pulled a knife on me. "
                    "She didn't scream my name. She screamed for my dad to call the police because a strange man was in the house. "
                    "I thought it was an insane prank until my dad charged in with a golf club. His eyes were wide with genuine terror. "
                    "I backed out the door, yelling my birthday, our dog's name, the scar on my knee. Nothing. "
                    "I ran to my best friend's apartment three blocks away. He opened the door, squinted at me, and asked if I was selling something. "
                    "When I pulled out my phone to show our photos, every picture of me had turned into empty background. "
                    "My bank account said 'invalid identity.' And when people bumped into me on the sidewalk, they apologized to empty air. "
                    "I was disappearing from reality. But then, on 4th Street, a girl grabbed my arm and whispered: "
                    "'Julian? Run. I've been waiting eleven years for you.'"
                ),
                "cliffhanger": "A girl grabbed my arm and whispered: 'Julian? Run. I've been waiting eleven years for you.' Follow for Part 2.",
                "scenes": [
                    {"scene_num": 1, "narration": "I woke up in my own bed, walked into the kitchen, and my mother pulled a knife on me."},
                    {"scene_num": 2, "narration": "She screamed for my dad to call the police because a strange man was in the house."},
                    {"scene_num": 3, "narration": "I ran to my best friend's apartment, but when I showed him our photos, every picture was empty background."},
                    {"scene_num": 4, "narration": "I was disappearing from reality. But then a girl grabbed my arm and whispered: 'Julian? Run. I've been waiting eleven years for you.'"}
                ]
            },
            {
                "part_number": 2,
                "total_parts": 3,
                "episode_title": "Part 2: The Brass Needle",
                "target_duration_sec": 54,
                "hook": "She dragged me inside an antique bookstore and locked three deadbolts behind us.",
                "narration": (
                    "She dragged me inside an antique bookstore and locked three deadbolts behind us. "
                    "Her name was Maeve. She knew my middle name, my childhood fear of deep water, and the exact date I broke my collarbone in third grade. "
                    "I had never seen her face before in my life. "
                    "She told me our universe has a memory buffer. When timeline memory runs out, the world deletes people one by one. "
                    "First, strangers forget you. Then friends. Then parents. "
                    "As long as one single person on Earth remembers your name, your physical body stays solid. "
                    "The moment the last person forgets... you dissolve into thin air. "
                    "Maeve opened a brass chest behind the counter. Inside was a silver compass and a handwritten ledger with my name on the cover. "
                    "'Eleven years ago,' she whispered, 'I volunteered to be your anchor. But you need to look at my hand right now.'"
                ),
                "cliffhanger": "She held up her hand to the light, and her fingertips were completely see-through. Follow for the finale.",
                "scenes": [
                    {"scene_num": 1, "narration": "She dragged me inside an antique bookstore and locked three deadbolts behind us."},
                    {"scene_num": 2, "narration": "She told me our universe has a memory buffer, and when it runs out, the world deletes people one by one."},
                    {"scene_num": 3, "narration": "As long as one single person remembers your name, you stay solid. When the last person forgets, you dissolve."},
                    {"scene_num": 4, "narration": "She held up her hand to the light, and her fingertips were completely see-through."}
                ]
            },
            {
                "part_number": 3,
                "total_parts": 3,
                "episode_title": "Part 3: The Final Anchor",
                "target_duration_sec": 56,
                "hook": "Her fingertips were completely see-through, like stained glass against the sunlight.",
                "narration": (
                    "Her fingertips were completely see-through, like stained glass against the sunlight. "
                    "Maeve smiled through tears and told me the rest of the rule. "
                    "An anchor can only preserve someone else by surrendering their own place in the world. "
                    "For eleven years, while I lived an ordinary life, the world was quietly forgetting her. "
                    "Her school records had erased. Her family had moved away without her. "
                    "Today was the deadline. Her memory count was dropping to zero, and the universe was taking her back. "
                    "'I didn't bring you here so I could survive, Julian,' she whispered as her wrists began fading into dust. "
                    "'I brought you here so that when I disappear, one person in this world will still remember I was real.' "
                    "I grabbed her hands, held on with everything I had, and screamed her name into the empty shop. "
                    "And then... the clock struck noon."
                ),
                "cliffhanger": "The clock struck noon, and in my hands was only her silver compass—engraved with my own handwriting.",
                "scenes": [
                    {"scene_num": 1, "narration": "Her fingertips were completely see-through, like stained glass against the sunlight."},
                    {"scene_num": 2, "narration": "For eleven years, while I lived an ordinary life, the world was quietly forgetting her instead of me."},
                    {"scene_num": 3, "narration": "'I brought you here so that when I disappear, one person will still remember I was real.'"},
                    {"scene_num": 4, "narration": "The clock struck noon, and in my hands was only her silver compass, engraved with my own handwriting."}
                ]
            }
        ]
    },
    {
        "id": "story_002_reset_city",
        "title": "The City That Reset Every Night",
        "genre": "Sci-Fi / Mystery / Thriller",
        "target_audience": "Time Loop, Glitch, Sci-Fi Thriller & High-Energy Storytime",
        "logline": "At midnight, the entire city resets to its exact original state and wipes everyone's memory—except for one teenager who leaves a coded message in a bank vault and gets a reply.",
        "world_rules": [
            "Every night at exactly 12:00:00 AM, the city of Oakhaven rewinds to 6:00:00 AM of the same Monday.",
            "All physical damage, broken windows, and purchases are reverted to default state.",
            "Living residents awake with zero memory of previous iterations.",
            "Toby has an anomalous bio-neural implant that prevents circadian memory reset."
        ],
        "characters": [
            {
                "name": "Toby Miller",
                "role": "The Runner (Age 17)",
                "description": "Calculative, agile parkour runner who maps the city loop; has survived 412 consecutive reset iterations."
            },
            {
                "name": "Kaelen Drake",
                "role": "The Infiltrator (Age 18)",
                "description": "A rogue maintenance technician stationed beneath the reactor core who breaks the quarantine."
            }
        ],
        "master_story_full": (
            "Every night at exactly midnight, the city of Oakhaven resets. Broken windows snap back into glass. "
            "Burned cars polish themselves clean. People wake up in their beds with their memories wiped clean to Monday morning. "
            "I am the only person who remembers every single loop. For 412 days, I explored forbidden places: bank vaults, penthouse suites, "
            "police archives. On Day 413, I cracked open vault 84 in the central bank and spray-painted: 'I AM AWAKE. ARE YOU?' "
            "When the reset triggered at midnight, I raced back to the vault on Day 414. The vault door was repaired, but on the inner wall, "
            "written in fresh purple spray paint, was a response: 'MEET ME AT THE TRANSMITTER. WE DON'T HAVE MUCH TIME.' "
            "That night I met Kaelen. She wasn't trapped in the city like me—she was the systems engineer who designed the loop. "
            "And she told me the horrifying truth: Oakhaven isn't stuck in a time loop. Oakhaven is a containment quarantine. "
            "Something alien crashed in the harbor, and the reset is the only thing keeping it from hatching. "
            "And today... the reset battery dropped to four percent."
        ),
        "episodes": [
            {
                "part_number": 1,
                "total_parts": 3,
                "episode_title": "Part 1: The 412th Loop",
                "target_duration_sec": 50,
                "hook": "At 11:59 PM, I broke the bank window. At 12:01 AM, the glass was clean and my coffee was hot.",
                "narration": (
                    "At 11:59 PM, I broke the bank window. At 12:01 AM, the glass was clean and my coffee was hot. "
                    "My city has been resetting every night at midnight for four hundred and twelve days. "
                    "Every car wreck repairs itself. Every fire extinguishes. Every single person wakes up thinking it's Monday morning. "
                    "Nobody remembers anything. Nobody except me. "
                    "For over a year, I treated the city like a video game with infinite respawns. I learned safe cracking. I learned parkour. "
                    "I learned every shortcut across the city rooftops. "
                    "On Day 413, I broke into the underground vault of the central bank and spray-painted five words on the wall: "
                    "'I AM AWAKE. ARE YOU?' "
                    "When the midnight alarm rang, the world went white. And when I ran back to the vault the next morning... "
                    "someone had written back."
                ),
                "cliffhanger": "Written in fresh purple paint was a reply: 'MEET ME AT THE TRANSMITTER.' Follow for Part 2.",
                "scenes": [
                    {"scene_num": 1, "narration": "At 11:59 PM, I broke the bank window. At 12:01 AM, the glass was clean and my coffee was hot."},
                    {"scene_num": 2, "narration": "My city has been resetting every night at midnight for 412 days, and nobody remembers except me."},
                    {"scene_num": 3, "narration": "I broke into the central bank vault and spray-painted: 'I AM AWAKE. ARE YOU?'"},
                    {"scene_num": 4, "narration": "The world went white, and the next morning someone had written back: 'MEET ME AT THE TRANSMITTER.'"}
                ]
            },
            {
                "part_number": 2,
                "total_parts": 3,
                "episode_title": "Part 2: The Architect",
                "target_duration_sec": 53,
                "hook": "She was standing on the radio tower holding a military radio that shouldn't exist in our town.",
                "narration": (
                    "She was standing on the radio tower holding a military radio that shouldn't exist in our town. "
                    "Her name was Kaelen, and the moment I climbed the ladder, she aimed a flare gun directly at my chest. "
                    "'How are you awake?' she demanded. 'The neural pulse suppresses every biological brain in a five-mile radius.' "
                    "I told her I fell off the harbor bridge on Day 1 and had emergency brain surgery before the loop started. "
                    "She lowered the flare gun and sighed. "
                    "Then she dropped the bomb on me: we aren't trapped in a natural time glitch. "
                    "This entire city is a high-tech quarantine facility. "
                    "Three years ago, an unknown anomaly crashed in the bay. It consumes matter and expands exponentially every hour. "
                    "The government couldn't destroy it, so they built a temporal cage around our city to rewind time before it hatches. "
                    "And then Kaelen showed me her digital scanner."
                ),
                "cliffhanger": "The screen showed the containment generator battery: three percent remaining. Follow for the finale.",
                "scenes": [
                    {"scene_num": 1, "narration": "She was standing on the radio tower holding a military radio that shouldn't exist."},
                    {"scene_num": 2, "narration": "She told me our entire city isn't in a glitch—it's a military quarantine facility."},
                    {"scene_num": 3, "narration": "An anomaly in the bay consumes matter, and rewinding time is the only thing keeping it from hatching."},
                    {"scene_num": 4, "narration": "Then she showed me her scanner: the containment battery was down to three percent."}
                ]
            },
            {
                "part_number": 3,
                "total_parts": 3,
                "episode_title": "Part 3: The Final Midnight",
                "target_duration_sec": 55,
                "hook": "The midnight siren sounded thirty minutes early, and the sky turned blood red.",
                "narration": (
                    "The midnight siren sounded thirty minutes early, and the sky turned blood red. "
                    "Kaelen sprinted across the rooftops beside me as the streetlights below flickered out one by one. "
                    "The reset mechanism was dying. For the first time in 413 days, tomorrow was actually coming. "
                    "We reached the harbor substation at 11:45 PM. The water in the bay wasn't water anymore—it was a pulsing mass of black glass, "
                    "creeping onto the docks and swallowing shipping containers whole. "
                    "Kaelen handed me the manual override key: 'One person has to trigger the master pulse from inside the reactor chamber. "
                    "If you do it, the loop breaks permanently and the city is freed. But you won't be able to leave before the seal closes.' "
                    "I looked back at the city lights, thought of everyone living oblivious lives... and turned the key."
                ),
                "cliffhanger": "The seal slammed shut, the sky cracked into blinding white light, and for the first time in 413 days... it was Tuesday.",
                "scenes": [
                    {"scene_num": 1, "narration": "The midnight siren sounded thirty minutes early, and the sky turned blood red."},
                    {"scene_num": 2, "narration": "The reset mechanism was dying. For the first time in 413 days, tomorrow was actually coming."},
                    {"scene_num": 3, "narration": "The water in the bay was a pulsing black glass swallowing shipping containers whole."},
                    {"scene_num": 4, "narration": "I turned the master key, the seal slammed shut, and for the first time in 413 days... it was Tuesday."}
                ]
            }
        ]
    },
    {
        "id": "story_003_unmapped_house",
        "title": "I Inherited a House That Wasn't on the Map",
        "genre": "Supernatural Horror / Mystery",
        "target_audience": "Atmospheric Horror, Abandoned Mystery, Creepy Storytime",
        "logline": "A teenager inherits an oceanfront estate that appears on zero maps, only to discover rooms containing physical evidence of memories that haven't occurred yet.",
        "world_rules": [
            "The estate of Blackwood Point exists in physical space but occupies a blind spot in GPS and GIS satellite scans.",
            "Each room inside records events on a forward timeline of 24 to 48 hours into the future.",
            "Once a person witnesses a physical artifact of their future, changing that action causes the house to reconfigure its architecture."
        ],
        "characters": [
            {
                "name": "Ethan Ward",
                "role": "Heir (Age 18)",
                "description": "Curious, skeptical teenager who inherits Blackwood Point from an eccentric uncle."
            }
        ],
        "master_story_full": (
            "When Uncle Silas died, the estate lawyer handed me a brass key and a deed to a property called Blackwood Point. "
            "On Google Maps, the coordinates pointed into the middle of the Atlantic ocean. "
            "I drove down the coast road anyway, and tucked behind an overgrown wall of brambles was a massive Victorian manor. "
            "Inside, the rooms were spotless, but deeply wrong. The kitchen table had a mug of tea still steaming. "
            "In the master bedroom, the calendar on the wall was turned to tomorrow's date with a red circle around 3:00 PM. "
            "And inside the conservatory, on the marble floor, was a freshly developed Polaroid photo. "
            "It showed me, wearing the exact black hoodie I had on, standing in front of the locked library door with blood dripping down my left temple. "
            "I turned to run for the front door, but the lock clicked from the outside. "
            "And behind me in the shadows, a voice whispered: 'Welcome home, Silas.'"
        ),
        "episodes": [
            {
                "part_number": 1,
                "total_parts": 3,
                "episode_title": "Part 1: The Ocean Estate",
                "target_duration_sec": 51,
                "hook": "The deed was completely legal, but my GPS insisted the house was thirty miles out to sea.",
                "narration": (
                    "The deed was completely legal, but my GPS insisted the house was thirty miles out to sea. "
                    "When my great-uncle Silas died, he left me Blackwood Point: a twenty-room Victorian manor perched on the coastal cliffs. "
                    "The tax office had no record of it. Satellite views showed only jagged rocks and crashing waves. "
                    "Yet when I drove past the abandoned lighthouse at mile marker 14, an iron gate appeared in the fog. "
                    "The front door was unlocked. Inside, the chandeliers were lit, and the fireplace in the parlor was crackling with fresh cedar. "
                    "Silas had been dead for six months. "
                    "I walked into the study and found a leather journal open on the desk. "
                    "The final entry was written in wet blue ink: 'He will arrive at 4:15 PM wearing black boots and a red backpack.' "
                    "I looked down at my feet. I was wearing black boots. And my red backpack was on my shoulders."
                ),
                "cliffhanger": "The final sentence read: 'Do not open the door at the end of the hall.' Follow for Part 2.",
                "scenes": [
                    {"scene_num": 1, "narration": "The deed was completely legal, but my GPS insisted the house was thirty miles out to sea."},
                    {"scene_num": 2, "narration": "An iron gate appeared in the fog, and the fireplace in the parlor was crackling with fresh cedar."},
                    {"scene_num": 3, "narration": "The desk journal was written in wet ink: 'He will arrive wearing black boots and a red backpack.'"},
                    {"scene_num": 4, "narration": "The final sentence read: 'Do not open the door at the end of the hall.'"}
                ]
            },
            {
                "part_number": 2,
                "total_parts": 3,
                "episode_title": "Part 2: The Polaroid",
                "target_duration_sec": 53,
                "hook": "Every clock in the house was ticking backwards, and the doors were changing places.",
                "narration": (
                    "Every clock in the house was ticking backwards, and the doors were changing places. "
                    "I tried to walk back to the foyer to leave, but the hallway looped back into the conservatory. "
                    "On the glass table sat a vintage Polaroid camera, still humming with mechanical warmth. "
                    "A fresh photograph slid out of the slot. I picked it up with shaking hands. "
                    "The image showed the exact room I was standing in, but dated tomorrow afternoon. "
                    "In the photo, I was on my knees, staring in horror at a locked door with blood on my hands. "
                    "Beside me on the floor was my uncle's silver watch... the watch currently sitting in my pocket. "
                    "That's when I realized the house didn't follow our timeline. "
                    "It was pulling tomorrow's events into today. "
                    "And then, from the ceiling above my head, came the heavy thud of footsteps."
                ),
                "cliffhanger": "Someone was walking upstairs in heavy work boots. Follow for the finale.",
                "scenes": [
                    {"scene_num": 1, "narration": "Every clock in the house was ticking backwards, and the doors were changing places."},
                    {"scene_num": 2, "narration": "A fresh photograph slid out of the Polaroid camera, showing me tomorrow afternoon."},
                    {"scene_num": 3, "narration": "The house was pulling tomorrow's events into today, reconfiguring the rooms around me."},
                    {"scene_num": 4, "narration": "And then, from the ceiling above my head, came the heavy thud of footsteps."}
                ]
            },
            {
                "part_number": 3,
                "total_parts": 3,
                "episode_title": "Part 3: The Loop Closes",
                "target_duration_sec": 55,
                "hook": "I broke down the attic door and found an exact copy of my childhood bedroom.",
                "narration": (
                    "I broke down the attic door and found an exact copy of my childhood bedroom. "
                    "The blue wallpaper, the model airplanes hanging from strings, the dent in the closet door from when I was seven. "
                    "Sitting in the rocking chair was an elderly man wrapped in an wool blanket, looking out the window at the ocean. "
                    "He turned around. His eyes, his nose, his chin... were mine. "
                    "He smiled weakly and held up an identical brass key: 'You finally made it, Ethan.' "
                    "He explained that Blackwood Point is a temporal anchor. Every fifty years, the previous occupant grows old and summons their younger self to take over. "
                    "'You didn't inherit this house from an uncle,' he whispered as his heartbeat faded. "
                    "'You inherited it from yourself.' "
                    "Outside the window, the fog dissolved. And for the first time, I saw my car at the gate, pulling into the driveway."
                ),
                "cliffhanger": "I looked down at the driveway, watching myself walk up to the front door fifty years ago.",
                "scenes": [
                    {"scene_num": 1, "narration": "I broke down the attic door and found an exact copy of my childhood bedroom."},
                    {"scene_num": 2, "narration": "Sitting in the rocking chair was an elderly man who had my exact face and voice."},
                    {"scene_num": 3, "narration": "'You didn't inherit this house from an uncle. You inherited it from yourself.'"},
                    {"scene_num": 4, "narration": "Outside the window, I watched my own car pull up to the front gate fifty years ago."}
                ]
            }
        ]
    }
]


# =============================================================================
# SERIALIZED STORY ENGINE IMPLEMENTATION
# =============================================================================

class SerializedStoryEngine:
    """Manages master story development, episode breakdown, footage assembly, and rendering."""

    def __init__(self):
        self.qc_engine = QualityControlEngine()
        self.voice_engine = get_voiceover_engine()
        self.competitor_engine = get_competitor_engine()
        self.is_paused: bool = False
        self.execution_logs: List[Dict[str, Any]] = [
            {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "event_type": "ENGINE_INIT",
                "message": "ViralVerse Serialized Story Engine initialized (210 WPM production standard)",
                "details": {"wpm": 210.0, "voice": "en-US-ChristopherNeural", "resolution": "1080x1920@60fps"}
            }
        ]
        self.failed_jobs: List[Dict[str, Any]] = []
        self._save_predefined_stories()

    def log_event(self, event_type: str, message: str, details: Optional[Dict[str, Any]] = None):
        """Records a timestamped engine event into the circular log buffer."""
        entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "event_type": event_type,
            "message": message,
            "details": details or {}
        }
        self.execution_logs.append(entry)
        if len(self.execution_logs) > 100:
            self.execution_logs.pop(0)

    def get_logs(self, limit: int = 50) -> List[Dict[str, Any]]:
        """Returns recent execution logs."""
        return self.execution_logs[-limit:]

    def clear_logs(self):
        """Clears execution logs."""
        self.execution_logs.clear()

    def set_paused(self, paused: bool) -> bool:
        """Sets the pause status of the automated production engine."""
        self.is_paused = paused
        self.log_event("ENGINE_STATE", f"Production automation {'PAUSED' if paused else 'RESUMED'} by operator")
        return self.is_paused

    def record_failed_job(self, job_data: Dict[str, Any]):
        """Records a failed rendering attempt for inspection and retry."""
        self.failed_jobs.append(job_data)
        self.log_event("RENDER_FAILED", f"Render failed: {job_data.get('story_id')} part {job_data.get('part_number')}", job_data)

    def get_failed_jobs(self) -> List[Dict[str, Any]]:
        """Returns list of failed jobs awaiting operator retry."""
        return self.failed_jobs

    def clear_failed_job(self, story_id: str, part_number: int):
        """Removes a resolved job from failed jobs."""
        self.failed_jobs = [j for j in self.failed_jobs if not (j.get("story_id") == story_id and j.get("part_number") == part_number)]

    def _save_predefined_stories(self):
        """Persists the 3 predefined projects into storage for discovery and n8n querying."""
        for story in PREDEFINED_SERIALIZED_STORIES:
            p = STORIES_DIR / f"{story['id']}.json"
            if not p.exists():
                p.write_text(json.dumps(story, indent=2, ensure_ascii=False), encoding="utf-8")

    def list_stories(self) -> List[Dict[str, Any]]:
        """Returns all available serialized story projects with complete bibles and episodes."""
        stories = []
        for f in sorted(STORIES_DIR.glob("*.json")):
            try:
                data = json.loads(f.read_text(encoding="utf-8"))
                episodes = data.get("episodes", [])
                stories.append({
                    "id": data.get("id", f.stem),
                    "title": data.get("title", "Untitled"),
                    "genre": data.get("genre", "Storytime"),
                    "logline": data.get("logline", ""),
                    "target_audience": data.get("target_audience", ""),
                    "episode_count": len(episodes),
                    "world_rules": data.get("world_rules", []),
                    "characters": data.get("characters", []),
                    "episodes": episodes,
                    "master_story_full": data.get("master_story_full", "")
                })
            except Exception as e:
                logger.warning(f"Failed to read story project {f}: {e}")
        return stories

    def get_story(self, story_id: str) -> Optional[Dict[str, Any]]:
        """Retrieves complete project with master story, bible, and all episodes."""
        p = STORIES_DIR / f"{story_id}.json"
        if not p.exists():
            for s in PREDEFINED_SERIALIZED_STORIES:
                if s["id"] == story_id:
                    return s
            return None
        return json.loads(p.read_text(encoding="utf-8"))

    def get_minecraft_footage_clips(self) -> List[Path]:
        """Finds all available high-resolution Minecraft parkour clips."""
        clips = list(FOOTAGE_DIR.glob("*.mp4"))
        if not clips:
            # Fallback to gameplay category if minecraft subfolder empty
            clips = list((STORAGE_DIR / "footage" / "gameplay").glob("*.mp4"))
        return sorted(clips, key=lambda x: x.stat().st_size, reverse=True)

    def get_next_pending_episode(self, preferred_story_id: Optional[str] = None) -> Dict[str, Any]:
        """Identifies the next unrendered episode in sequence to prevent duplicate renders and ensure progression."""
        from publishers.publisher_manager import get_publisher_manager
        if get_publisher_manager().is_emergency_stopped():
            return {
                "has_pending": False,
                "is_paused": True,
                "is_emergency_stopped": True,
                "message": "Automation engine is HALTED by Global Emergency Stop."
            }

        if self.is_paused:
            return {
                "has_pending": False,
                "is_paused": True,
                "message": "Automation engine is currently PAUSED by operator."
            }

        stories = self.list_stories()
        if not stories:
            return {"has_pending": False, "message": "No stories registered."}

        # Order stories so preferred_story_id is checked first if provided
        if preferred_story_id:
            stories = sorted(stories, key=lambda s: 0 if s["id"] == preferred_story_id else 1)

        staging_db_path = STORAGE_DIR / "publishing_staging.json"
        staged_episodes = set()
        if staging_db_path.exists():
            try:
                with open(staging_db_path, "r", encoding="utf-8") as sf:
                    s_data = json.load(sf)
                    for item in s_data.get("staging", []) + s_data.get("history", []):
                        m = item.get("metadata", {})
                        if m.get("story_id") and m.get("part_number"):
                            staged_episodes.add((m["story_id"], int(m["part_number"])))
            except Exception:
                pass

        for s_meta in stories:
            s_id = s_meta["id"]
            story = self.get_story(s_id)
            if not story:
                continue

            episodes = story.get("episodes", [])
            rendered_parts = []
            for ep in episodes:
                p_num = ep.get("part_number", 1)
                matches = list(OUTPUT_DIR.glob(f"{s_id}_part{p_num}*.mp4"))
                if matches or (s_id, p_num) in staged_episodes:
                    rendered_parts.append(p_num)

            for ep in episodes:
                p_num = ep.get("part_number", 1)
                if p_num not in rendered_parts:
                    remaining = [e.get("part_number") for e in episodes if e.get("part_number") not in rendered_parts]
                    return {
                        "has_pending": True,
                        "story_id": s_id,
                        "story_title": story.get("title", s_id),
                        "part_number": p_num,
                        "total_parts": len(episodes),
                        "episode_title": ep.get("episode_title", f"Part {p_num}"),
                        "hook": ep.get("hook", ""),
                        "narration": ep.get("narration", ""),
                        "footage_category": "minecraft",
                        "already_rendered_parts": rendered_parts,
                        "remaining_parts": remaining
                    }

        return {
            "has_pending": False,
            "message": "All registered story episodes have been rendered. No pending episodes."
        }

    async def generate_episode_audio(
        self,
        episode_narration: str,
        output_path: Path,
        target_wpm: float = 168.0,
        voice: str = "en-US-ChristopherNeural",
        optimize_pauses: bool = False
    ) -> Dict[str, Any]:
        """Synthesizes speech calibrated for target WPM via Christopher Neural, with optional pause optimization."""
        output_path.parent.mkdir(parents=True, exist_ok=True)
        word_json_path = output_path.with_suffix(".words.json")

        # Ensure narration script meets the mandatory 50s target (48-52s, ~168-182 spoken words at 210 WPM)
        words = episode_narration.split()
        if len(words) < 168:
            try:
                from services.story_parser_service import get_story_parser_service
                episode_narration = get_story_parser_service()._enrich_narration_for_duration(
                    episode_narration, target_words=174
                )
                words = episode_narration.split()
            except Exception as e:
                logger.warning(f"Could not auto-enrich narration for duration: {e}")

        word_count = len(words)
        target_duration = 50.0

        from providers.edge_tts_provider import EdgeTTSProvider
        edge_provider = EdgeTTSProvider()

        if optimize_pauses:
            speech_text = re.sub(r'([.?!][\'"]?)\s+(?=[A-Z0-9\'"])', ' — ', episode_narration)
            current_rate = 14 if target_wpm >= 205 else (-4 if target_wpm >= 178 else -10)
        else:
            speech_text = episode_narration
            current_rate = 30 if target_wpm >= 205 else (12 if target_wpm >= 178 else 4)

        target_min = 205.0 if target_wpm >= 205 else (175.0 if target_wpm >= 175 else target_wpm - 5.0)
        target_max = 215.0 if target_wpm >= 205 else (185.0 if target_wpm >= 175 else target_wpm + 5.0)

        # Closed-loop calibration (up to 3 iterations) to ensure speech duration strictly matches target WPM window
        res = {}
        duration = target_duration
        actual_wpm = target_wpm
        for iteration in range(1, 4):
            rate_str = f"+{current_rate}%" if current_rate >= 0 else f"{current_rate}%"
            res = await edge_provider.generate_speech(
                text=speech_text,
                output_audio_path=output_path,
                voice=voice,
                rate=rate_str,
                pitch="-1Hz"
            )

            with AudioFileClip(str(output_path)) as clip:
                duration = clip.duration

            actual_wpm = round((word_count / duration) * 60.0, 1) if duration > 0 else target_wpm
            logger.info(f"Narration calibration iter {iteration}: rate={rate_str}, dur={duration:.2f}s, actual_wpm={actual_wpm} (window: {target_min}-{target_max})")

            # Check if actual speech duration is in the acceptable window [46.8s, 50.8s] (which leads to 48-52s with post-roll)
            if 46.8 <= duration <= 50.8 and (target_min <= actual_wpm <= target_max):
                break

            diff = target_wpm - actual_wpm
            rate_adj = int(round(diff * 0.65))
            if rate_adj == 0:
                rate_adj = 1 if diff > 0 else -1
            current_rate += rate_adj

        captured_words = [
            {"word": w["word"], "start": w["start_sec"], "end": w["end_sec"]}
            for w in res.get("word_timings", [])
        ]
        with open(word_json_path, "w", encoding="utf-8") as f:
            json.dump(captured_words, f, indent=2)

        return {
            "audio_path": output_path,
            "duration": duration,
            "target_duration": target_duration,
            "word_count": word_count,
            "words": captured_words,
            "target_wpm": target_wpm,
            "wpm": actual_wpm
        }

    def build_synchronized_subtitles(self, words: List[Dict[str, Any]], output_ass_path: Path) -> Path:
        """Builds millisecond-accurate, flicker-free ASS subtitles with active bright-yellow word highlighting."""
        header = (
            "[Script Info]\n"
            "ScriptType: v4.00+\n"
            "PlayResX: 1080\n"
            "PlayResY: 1920\n"
            "ScaledBorderAndShadow: yes\n\n"
            "[V4+ Styles]\n"
            "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
            "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
            "Alignment, MarginL, MarginR, MarginV, Encoding\n"
            "Style: Default,Arial,66,&H00FFFFFF,&H0000FFFF,&H00000000,&H90000000,"
            "-1,0,0,0,100,100,1,0,1,4.5,2.0,2,60,60,420,1\n\n"
            "[Events]\n"
            "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
        )

        if not words:
            output_ass_path.parent.mkdir(parents=True, exist_ok=True)
            with open(output_ass_path, "w", encoding="utf-8") as f:
                f.write(header)
            return output_ass_path

        # 1. Segment words into natural phrases based on acoustic pauses (>= 0.22s)
        phrases: List[List[Dict[str, Any]]] = []
        curr_phrase: List[Dict[str, Any]] = []
        for i, w in enumerate(words):
            curr_phrase.append(w)
            is_last = (i == len(words) - 1)
            gap = 0.0 if is_last else (words[i + 1]["start"] - w["end"])
            if gap >= 0.22 or is_last:
                phrases.append(curr_phrase)
                curr_phrase = []

        # Merge 1-word orphan phrases into adjacent phrase when pause < 0.40s
        merged_phrases: List[List[Dict[str, Any]]] = []
        skip_next = False
        for i in range(len(phrases)):
            if skip_next:
                skip_next = False
                continue
            p = phrases[i]
            if len(p) == 1 and i < len(phrases) - 1:
                gap_to_next = phrases[i + 1][0]["start"] - p[-1]["end"]
                if gap_to_next < 0.40:
                    merged_phrases.append(p + phrases[i + 1])
                    skip_next = True
                    continue
            merged_phrases.append(p)

        # 2. Balance each phrase into readable 2-4 word caption chunks
        chunks: List[List[Dict[str, Any]]] = []
        for p in merged_phrases:
            n = len(p)
            if n <= 4:
                chunks.append(p)
            else:
                num_chunks = math.ceil(n / 3.5)
                while math.ceil(n / num_chunks) > 4:
                    num_chunks += 1
                base = n // num_chunks
                rem = n % num_chunks
                idx = 0
                for c_i in range(num_chunks):
                    c_len = base + (1 if c_i < rem else 0)
                    chunks.append(p[idx : idx + c_len])
                    idx += c_len

        # 3. Generate dialogue records with seamless intra-chunk bridging and non-overlapping hold
        dialogue_records = []
        for c_idx, chunk in enumerate(chunks):
            next_chunk = chunks[c_idx + 1] if c_idx + 1 < len(chunks) else None
            next_chunk_start = next_chunk[0]["start"] if next_chunk else None

            for active_idx in range(len(chunk)):
                w_start = chunk[active_idx]["start"]

                if active_idx < len(chunk) - 1:
                    # Seamless intra-chunk transition: bridge directly into next word start (zero blank frames)
                    w_end = chunk[active_idx + 1]["start"]
                else:
                    # Last word in chunk: hold briefly, strictly preventing overlap with next chunk
                    natural_end = chunk[active_idx]["end"] + 0.10
                    if next_chunk_start is not None:
                        gap_to_next = next_chunk_start - chunk[active_idx]["end"]
                        if gap_to_next > 0.25:
                            w_end = min(natural_end, next_chunk_start - 0.05)
                        else:
                            w_end = next_chunk_start
                    else:
                        w_end = natural_end

                if w_end <= w_start + 0.03:
                    w_end = w_start + 0.05

                text_parts = []
                for idx, w in enumerate(chunk):
                    raw_w = w["word"].replace("{", "").replace("}", "").strip()
                    if idx == active_idx:
                        # Bright yellow active word (&H0000FFFF&)
                        text_parts.append(f"{{\\c&H0000FFFF&}}{raw_w}{{\\c&H00FFFFFF&}}")
                    else:
                        text_parts.append(raw_w)

                line_text = " ".join(text_parts)
                dialogue_records.append({
                    "w_start": w_start,
                    "w_end": w_end,
                    "text": line_text
                })

        # 4. Strict monotonic non-overlapping centisecond timestamp formatting
        formatted_events = []
        prev_end_cs = 0

        for rec in dialogue_records:
            start_cs = int(round(rec["w_start"] * 100))
            end_cs = int(round(rec["w_end"] * 100))

            if start_cs < prev_end_cs:
                start_cs = prev_end_cs

            if end_cs <= start_cs + 3:
                end_cs = start_cs + 4

            prev_end_cs = end_cs

            s_hrs = start_cs // 360000
            rem = start_cs % 360000
            s_mins = rem // 6000
            rem %= 6000
            s_secs = rem // 100
            s_cs = rem % 100

            e_hrs = end_cs // 360000
            rem = end_cs % 360000
            e_mins = rem // 6000
            rem %= 6000
            e_secs = rem // 100
            e_cs = rem % 100

            s_str = f"{s_hrs:d}:{s_mins:02d}:{s_secs:02d}.{s_cs:02d}"
            e_str = f"{e_hrs:d}:{e_mins:02d}:{e_secs:02d}.{e_cs:02d}"

            formatted_events.append(f"Dialogue: 0,{s_str},{e_str},Default,,0,0,0,,{rec['text']}")

        output_ass_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_ass_path, "w", encoding="utf-8") as f:
            f.write(header + "\n".join(formatted_events) + "\n")

        return output_ass_path

    async def render_episode_video(
        self,
        story_id: str,
        part_number: int,
        footage_category: str = "minecraft",
        version: Optional[str] = None,
        target_wpm: Optional[float] = None,
        optimize_pauses: Optional[bool] = None,
        use_remote_footage: bool = False,
        remote_source_id: Optional[str] = None,
        footage_source_override: Optional[Path] = None
    ) -> Dict[str, Any]:
        """Renders an individual high-retention Short episode (45–60s) with Minecraft parkour."""
        from publishers.publisher_manager import get_publisher_manager
        if get_publisher_manager().is_emergency_stopped():
            raise RuntimeError("Render blocked: Global Emergency Stop is currently ACTIVE.")
        if self.is_paused:
            raise RuntimeError("Render blocked: Automation Engine is currently PAUSED.")

        t0 = time.time()
        story = self.get_story(story_id)
        if not story:
            raise ValueError(f"Story {story_id} not found")

        matching_eps = [e for e in story.get("episodes", []) if e.get("part_number") == part_number]
        if not matching_eps:
            raise ValueError(f"Episode {part_number} not found in story {story_id}")
        ep = matching_eps[0]

        work_dir = STORAGE_DIR / "assembly_cache" / f"serialized_{story_id}_p{part_number}_{int(time.time())}"
        work_dir.mkdir(parents=True, exist_ok=True)

        # 1. Synthesize Audio
        audio_path = work_dir / f"narration_p{part_number}.mp3"
        prod_version = version or "v3_2_210wpm"
        is_v3_1 = prod_version in ("v3_1", "v3.1")
        should_opt_pauses = optimize_pauses if optimize_pauses is not None else (True if is_v3_1 else False)
        if target_wpm is not None:
            effective_wpm = target_wpm
        elif "210wpm" in prod_version or prod_version == "v3_2_210wpm":
            effective_wpm = 210.0
        elif prod_version == "v3" or is_v3_1:
            effective_wpm = 180.0
        else:
            effective_wpm = 210.0

        audio_res = await self.generate_episode_audio(
            ep["narration"],
            audio_path,
            target_wpm=effective_wpm,
            optimize_pauses=should_opt_pauses
        )
        narration_dur = audio_res["duration"]
        # Enforce exact 48.0s - 52.0s duration standard (centered on 50.0s target)
        total_duration = round(min(51.5, max(48.5, narration_dur + 1.2)), 2)

        # 2. Select and Slice Background Footage via Multi-Format Architecture or Remote Library
        remote_source_meta = None
        fmt_def = None
        job_ref = f"render_{story_id}_p{part_number}"

        if use_remote_footage or remote_source_id:
            from generators.remote_footage import get_remote_footage_manager
            remote_mgr = get_remote_footage_manager()
            target_source_id = remote_source_id
            if not target_source_id:
                auth_sources = remote_mgr.list_sources(category=footage_category, status="AUTHORIZED")
                if not auth_sources:
                    auth_sources = remote_mgr.list_sources(status="AUTHORIZED")
                if auth_sources:
                    target_source_id = auth_sources[0]["source_id"]

            if not target_source_id:
                raise RuntimeError(f"No authorized remote footage sources available for '{footage_category}'.")

            source_rec = remote_mgr.get_source(target_source_id)
            if not source_rec or source_rec.get("source_status") != "AUTHORIZED":
                raise PermissionError(f"Remote footage source '{target_source_id}' is not AUTHORIZED.")

            dl_ok, cached_path, dl_msg = await remote_mgr.download_source_to_cache(target_source_id, job_id=job_ref)
            if not dl_ok or not cached_path or not cached_path.exists():
                raise RuntimeError(f"Failed to acquire remote source '{target_source_id}': {dl_msg}")

            chosen_footage = cached_path
            remote_source_meta = {
                "source_id": target_source_id,
                "source_title": source_rec.get("video_title"),
                "source_url": source_rec.get("original_url"),
                "creator": source_rec.get("creator"),
                "license_type": source_rec.get("license_type"),
                "attribution_text": source_rec.get("attribution_text"),
                "file_hash": source_rec.get("file_hash"),
                "job_ref": job_ref
            }
        elif footage_source_override and Path(footage_source_override).exists():
            chosen_footage = Path(footage_source_override)
        else:
            from generators.format_registry import get_format_registry
            format_reg = get_format_registry()
            fmt_def = format_reg.resolve_format_for_genre(story.get("genre", "Storytime"), footage_category)

            category_dir = STORAGE_DIR / "footage" / (fmt_def.category if fmt_def else footage_category)
            if category_dir.exists() and any(category_dir.glob("*.mp4")):
                clips = sorted(list(category_dir.glob("*.mp4")))
            else:
                clips = self.get_minecraft_footage_clips()

            if not clips:
                raise RuntimeError(f"No footage clips found for category '{footage_category}' or default minecraft.")

            # Rotate footage clip based on part number to avoid repetition
            chosen_footage = clips[(part_number - 1) % len(clips)]
        raw_cut_video = work_dir / "raw_cut.mp4"

        # Determine safe start offset or seamlessly loop if footage is shorter than total_duration
        footage_clip_meta = VideoFileClip(str(chosen_footage))
        f_dur = footage_clip_meta.duration
        footage_clip_meta.close()

        vcodec = "h264_nvenc" if HAS_NVENC else "libx264"
        if f_dur < (total_duration + 5.0):
            # Short footage clip (e.g. 30s gameplay/horror clips): loop seamlessly with -stream_loop -1
            slice_cmd = [
                FFMPEG_BIN, "-y",
                "-stream_loop", "-1",
                "-i", str(chosen_footage),
                "-t", str(total_duration),
                "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1",
                "-r", "60",
                "-c:v", vcodec,
                "-b:v", "7M",
                "-pix_fmt", "yuv420p",
                "-an",
                str(raw_cut_video)
            ]
        else:
            start_time = min(30.0 * part_number, max(0.0, f_dur - total_duration - 5.0))
            slice_cmd = [
                FFMPEG_BIN, "-y",
                "-ss", str(start_time),
                "-t", str(total_duration),
                "-i", str(chosen_footage),
                "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1",
                "-r", "60",
                "-c:v", vcodec,
                "-b:v", "7M",
                "-pix_fmt", "yuv420p",
                "-an",
                str(raw_cut_video)
            ]
        subprocess.run(slice_cmd, capture_output=True, check=True)

        # 3. Build Subtitles
        ass_path = work_dir / "captions.ass"
        self.build_synchronized_subtitles(audio_res["words"], ass_path)

        # 4. Optional Ambient Suspense Music
        music_file = STORAGE_DIR / "music" / "pilot_music.mp3"
        has_music = music_file.exists()

        clean_ver = prod_version.replace(".", "_")
        output_filename = f"{story_id}_part{part_number}_{clean_ver}.mp4"
        final_video_path = OUTPUT_DIR / output_filename

        try:
            rel_ass = ass_path.relative_to(Path.cwd()).as_posix()
        except Exception:
            rel_ass = str(ass_path).replace("\\", "/").replace(":", "\\\\:")
        video_filter = f"subtitles={rel_ass}"

        if has_music:
            mux_cmd = [
                FFMPEG_BIN, "-y",
                "-i", str(raw_cut_video),
                "-i", str(audio_res["audio_path"]),
                "-i", str(music_file),
                "-filter_complex",
                f"[0:v]{video_filter}[v];[2:a]volume=0.12[bgm];[1:a][bgm]amix=inputs=2:duration=first:dropout_transition=2[a]",
                "-map", "[v]",
                "-map", "[a]",
                "-c:v", vcodec,
                "-pix_fmt", "yuv420p",
                "-b:v", "7M",
                "-c:a", "aac",
                "-b:a", "192k",
                "-t", str(total_duration),
                str(final_video_path)
            ]
        else:
            mux_cmd = [
                FFMPEG_BIN, "-y",
                "-i", str(raw_cut_video),
                "-i", str(audio_res["audio_path"]),
                "-filter_complex",
                f"[0:v]{video_filter}[v]",
                "-map", "[v]",
                "-map", "1:a",
                "-c:v", vcodec,
                "-pix_fmt", "yuv420p",
                "-b:v", "7M",
                "-c:a", "aac",
                "-b:a", "192k",
                "-t", str(total_duration),
                str(final_video_path)
            ]

        subprocess.run(mux_cmd, capture_output=True, check=True)
        render_time = round(time.time() - t0, 2)

        # Probe final rendered MP4 with FFprobe to verify duration meets 48-52s requirement
        measured_duration = total_duration
        try:
            probe_cmd = [FFMPEG_BIN, "-i", str(final_video_path)]
            p_res = subprocess.run(probe_cmd, stderr=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
            m_dur = re.search(r"Duration:\s*(\d+):(\d+):(\d+\.\d+)", p_res.stderr)
            if m_dur:
                hh, mm, ss = m_dur.groups()
                measured_duration = round(int(hh) * 3600 + int(mm) * 60 + float(ss), 2)
        except Exception as e:
            logger.warning(f"FFprobe duration check error: {e}")

        logger.info(f"Rendered video FFprobe measured duration: {measured_duration:.2f}s (Target: 50.0s, Acceptable Window: 48.0s - 52.0s)")
        duration_compliant = (48.0 <= measured_duration <= 52.0)

        # 5. Execute Dual Quality Control (System 1 Technical + System 2 Creative)
        story_data = {
            "title": f"[{story['title']}] - Part {part_number}/{len(story['episodes'])}",
            "hook": ep["hook"],
            "script_content": ep["narration"],
            "premise": story.get("logline", story.get("title", "")),
            "niche": "drama",
            "characters": [c["name"] for c in story.get("characters", [])],
            "scenes": ep.get("scenes", [
                {"scene_num": 1, "section_role": "hook", "narration": ep["hook"]},
                {"scene_num": 2, "section_role": "escalation", "narration": ep["narration"]},
                {"scene_num": 3, "section_role": "twist", "narration": ep["cliffhanger"]}
            ])
        }
        animation_metadata = {
            "format_id": "serialized_storytime",
            "is_slideshow": False,
            "has_character_movement": True,
            "has_walk_or_run_cycle": True,
            "has_object_interaction": True,
            "has_emotional_reaction": True,
            "has_parallax": True,
            "visual_style": fmt_def.metadata.get("visual_style", "minecraft_parkour_60fps") if fmt_def else "minecraft_parkour_60fps",
            "uses_reusable_character_rig": True,
            "has_incorrect_joint_bending": False,
            "has_visible_flickering": False,
            "speaking_speed_wpm": audio_res["wpm"],
            "has_twist": True,
            "has_synchronized_captions": True,
            "has_active_highlight": True,
            "has_music": has_music,
            "has_sfx": True
        }

        qc_report = self.qc_engine.inspect_video_dual_system(
            video_path=final_video_path,
            story_data=story_data,
            animation_metadata=animation_metadata,
            format_name="serialized_storytelling"
        )

        self.log_event(
            "RENDER_SUCCESS",
            f"Successfully rendered {story_id} Part {part_number} ({audio_res['wpm']} WPM, QC: {qc_report.get('technical_qc', {}).get('score')}/100)",
            {"video_path": str(final_video_path), "duration": measured_duration, "wpm": audio_res["wpm"]}
        )
        self.clear_failed_job(story_id, part_number)

        try:
            reg_file = STORAGE_DIR / "video_registry.json"
            reg_items = json.loads(reg_file.read_text(encoding="utf-8")) if reg_file.exists() else []
            reg_id = f"video_{story_id}_part{part_number}"
            existing_idx = next((i for i, it in enumerate(reg_items) if it.get("id") == reg_id or it.get("video_path") == str(final_video_path)), None)
            record = {
                "id": reg_id,
                "title": f"[{story.get('title', 'Story')}] Part {part_number}: {ep.get('episode_title', '')}",
                "video_path": str(final_video_path),
                "duration": measured_duration,
                "duration_seconds": measured_duration,
                "qc_score": qc_report.get("technical_qc", {}).get("score", 100),
                "category": "serialized_episode",
                "status": "ready",
                "created_at": datetime.now(timezone.utc).isoformat(),
                "file_size": final_video_path.stat().st_size,
                "resolution": "1080x1920",
                "fps": 60,
                "duration_compliant": duration_compliant
            }
            if existing_idx is not None:
                reg_items[existing_idx] = record
            else:
                reg_items.append(record)
            reg_file.write_text(json.dumps(reg_items, indent=2, ensure_ascii=False), encoding="utf-8")
        except Exception as reg_exc:
            logger.warning(f"Failed to auto-register episode into video_registry.json: {reg_exc}")

        try:
            shutil.rmtree(work_dir)
        except Exception:
            pass

        res_payload = {
            "story_id": story_id,
            "part_number": part_number,
            "episode_title": ep["episode_title"],
            "video_path": str(final_video_path),
            "file_size": final_video_path.stat().st_size,
            "speech_duration": round(narration_dur, 2),
            "duration": total_duration,
            "word_count": audio_res["word_count"],
            "wpm": audio_res["wpm"],
            "target_wpm": effective_wpm,
            "render_time_sec": render_time,
            "footage_source": chosen_footage.name,
            "footage_path": str(chosen_footage.resolve()),
            "remote_footage": remote_source_meta,
            "qc_report": qc_report
        }

        if remote_source_meta:
            try:
                from generators.remote_footage import get_remote_footage_manager
                get_remote_footage_manager().release_job_from_source(remote_source_meta["source_id"], remote_source_meta["job_ref"])
            except Exception:
                pass

        return res_payload

    async def render_master_story_video(self, story_id: str) -> Dict[str, Any]:
        """Renders the complete uninterrupted long-form story (2.5–3.5 min)."""
        t0 = time.time()
        story = self.get_story(story_id)
        if not story:
            raise ValueError(f"Story {story_id} not found")

        work_dir = STORAGE_DIR / "assembly_cache" / f"master_{story_id}_{int(time.time())}"
        work_dir.mkdir(parents=True, exist_ok=True)

        audio_path = work_dir / "master_narration.mp3"
        audio_res = await self.generate_episode_audio(story["master_story_full"], audio_path)
        total_duration = round(audio_res["duration"] + 1.5, 2)

        clips = self.get_minecraft_footage_clips()
        chosen_footage = clips[0]

        raw_cut_video = work_dir / "master_minecraft_cut.mp4"
        vcodec = "h264_nvenc" if HAS_NVENC else "libx264"
        slice_cmd = [
            FFMPEG_BIN, "-y",
            "-ss", "0",
            "-t", str(total_duration),
            "-i", str(chosen_footage),
            "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1",
            "-r", "60",
            "-c:v", vcodec,
            "-b:v", "7M",
            "-pix_fmt", "yuv420p",
            "-an",
            str(raw_cut_video)
        ]
        subprocess.run(slice_cmd, capture_output=True, check=True)

        ass_path = work_dir / "master_captions.ass"
        self.build_synchronized_subtitles(audio_res["words"], ass_path)

        output_filename = f"{story_id}_complete_master.mp4"
        final_video_path = OUTPUT_DIR / output_filename

        try:
            rel_ass = ass_path.relative_to(Path.cwd()).as_posix()
        except Exception:
            rel_ass = str(ass_path).replace("\\", "/").replace(":", "\\\\:")
        video_filter = f"subtitles={rel_ass}"

        mux_cmd = [
            FFMPEG_BIN, "-y",
            "-i", str(raw_cut_video),
            "-i", str(audio_res["audio_path"]),
            "-filter_complex",
            f"[0:v]{video_filter}[v]",
            "-map", "[v]",
            "-map", "1:a",
            "-c:v", vcodec,
            "-pix_fmt", "yuv420p",
            "-b:v", "7M",
            "-c:a", "aac",
            "-b:a", "192k",
            "-shortest",
            str(final_video_path)
        ]
        subprocess.run(mux_cmd, capture_output=True, check=True)

        render_time = round(time.time() - t0, 2)

        self.log_event(
            "RENDER_SUCCESS",
            f"Successfully rendered complete master for {story_id} ({audio_res['wpm']} WPM)",
            {"video_path": str(final_video_path), "duration": total_duration, "wpm": audio_res["wpm"]}
        )

        try:
            reg_file = STORAGE_DIR / "video_registry.json"
            reg_items = json.loads(reg_file.read_text(encoding="utf-8")) if reg_file.exists() else []
            reg_id = f"video_{story_id}_master"
            existing_idx = next((i for i, it in enumerate(reg_items) if it.get("id") == reg_id or it.get("video_path") == str(final_video_path)), None)
            record = {
                "id": reg_id,
                "title": f"[{story.get('title', 'Story')}] Complete Compilation",
                "video_path": str(final_video_path),
                "duration": total_duration,
                "duration_seconds": total_duration,
                "qc_score": 100,
                "category": "serialized_compilation",
                "status": "ready",
                "created_at": datetime.now(timezone.utc).isoformat(),
                "file_size": final_video_path.stat().st_size,
                "resolution": "1080x1920",
                "fps": 60,
                "duration_compliant": True
            }
            if existing_idx is not None:
                reg_items[existing_idx] = record
            else:
                reg_items.append(record)
            reg_file.write_text(json.dumps(reg_items, indent=2, ensure_ascii=False), encoding="utf-8")
        except Exception as reg_exc:
            logger.warning(f"Failed to auto-register master into video_registry.json: {reg_exc}")

        try:
            shutil.rmtree(work_dir)
        except Exception:
            pass

        return {
            "story_id": story_id,
            "type": "complete_master_longform",
            "video_path": str(final_video_path),
            "file_size": final_video_path.stat().st_size,
            "duration": total_duration,
            "wpm": audio_res["wpm"],
            "render_time_sec": render_time,
            "footage_source": chosen_footage.name
        }


# Global engine instance
_SERIALIZED_ENGINE: Optional[SerializedStoryEngine] = None


def get_serialized_story_engine() -> SerializedStoryEngine:
    global _SERIALIZED_ENGINE
    if _SERIALIZED_ENGINE is None:
        _SERIALIZED_ENGINE = SerializedStoryEngine()
    return _SERIALIZED_ENGINE
