# VIRAL MACHINE — MASTER ARCHITECTURE SPECIFICATION

**System:** Viral Machine / ViralVerse Autonomous AI Content Platform
**Target Channel:** Hit-Verse (@hitverse001) — Channel ID `UCHhRxmRU8Dgkzn0NzY9bpVA`
**Execution Environment:** Windows 11, FastAPI (Python 3.12), Next.js 14, FFmpeg 9.0.2 NVENC
**Budget Standard:** Strict ₹0.00 — Zero Paid Infrastructure

---

## 1. System Overview & End-to-End Flow

The platform transforms raw trend signals into published, high-retention vertical videos through an autonomous closed-loop intelligence cycle:

```mermaid
flowchart LR
    subgraph S1 [1. Intelligence]
        TR[Trend Watcher] --> SC[Opportunity Scoring]
        SC --> ID[Idea Generator]
    end

    subgraph S2 [2. Creative & Scripting]
        ID --> SG[Script Generator]
        SG --> QR[Multi-Pass Review]
        QR --> SB[Storyboard Generator]
    end

    subgraph S3 [3. Production & Animation]
        SB --> AN[Hybrid Animation Engine]
        SB --> FT[Footage Engine / Remote]
        AN & FT --> VO[Edge-TTS Voiceover 210 WPM]
        VO --> CAP[Synchronized Subtitles]
        CAP --> ASM[FFmpeg NVENC Assembly]
    end

    subgraph S4 [4. Quality & Compliance]
        ASM --> DQC[Dual QC System 1 + 2]
        DQC --> RG[Rights & Compliance Check]
    end

    subgraph S5 [5. Staging & Approval]
        RG --> STG[Publishing Staging]
        STG --> HMN[Mandatory Human Approval Gate]
    end

    subgraph S6 [6. Distribution & Learning]
        HMN --> PUB[YouTube API Uploader]
        PUB --> ANL[YouTube Analytics Ingestion]
        ANL --> LRN[Performance Learning Loop]
        LRN --> TR
    end
```

---

## 2. Core Subsystem Architectures

### 2.1 Hybrid Programmatic Animation Engine
The animation engine operates across three distinct, decoupled layers:

1. **AI Creative Layer**:
   - Parses the script and decomposes it into narrative beats.
   - Generates structured scene manifests (characters, expressions, camera motions, background environments, lighting, pacing).
   - Enforces visual continuity across scenes and episodes.

2. **Deterministic Animation Layer**:
   - Generates frames programmatically without cloud rendering costs.
   - Computes 2-bone Inverse Kinematics (IK) for limbs and joints.
   - Animates facial features: eye tracking, pupil dilation, blinking cycles, brow tension, and mouth phoneme shapes.
   - Renders multi-plane parallax backgrounds (sky, distant horizon, midground structures, foreground elements) with depth fog.
   - Applies smooth camera transformations: easing pan, dramatic zoom-in, hand-held camera micro-shake, and vignette shading.
   - Compiles frames into a 60 FPS video stream piped directly to FFmpeg.

3. **Asset Layer**:
   - Manages reusable character rigs, color schemes, facial expression libraries, and environment palettes.
   - Stored in persistent structured JSON formats in `backend/storage/animation/`.

### 2.2 Autonomous Trend Intelligence Engine
- **Multi-Source Ingestion**:
  - Google Trends daily search RSS and breakout queries.
  - YouTube Data API trending searches and tag velocity.
  - Multi-niche RSS feed monitors (Gaming, Tech, Mystery, Lore, World).
  - Public web content extractor respecting robots.txt and site terms.
- **Persistent Database**:
  - Deduplicated trend records with historical observation tracking.
  - Growth velocity and momentum calculation.
- **8-Dimension Opportunity Scoring**:
  - Momentum (20%), Audience Interest (15%), Competition Opportunity (15%), Channel Relevance (15%), Originality Potential (15%), Retention Potential (10%), Feasibility (5%), Series Potential (5%).
- **Trend-to-Content Converter**:
  - Automatically translates high-scoring trends into original narrative hooks, explainer outlines, and episodic universes.

### 2.3 Production & Visual Format Architecture
The visual engine is decoupled through `format_registry.py`:
- `minecraft`: Authentic vertical gameplay / parkour (6 permanent verified clips).
- `remote_footage`: Controlled `yt-dlp` download from 99 authorized CC BY 4.0 sources with active-job locks.
- `cinematic_2d`: Procedural 2D cinematic animation with rigs, expressions, and dynamic camera.
- `blocky_3d`: Procedural 3D isometric voxel characters with skeletal kinematics.
- `stickman`: High-contrast silhouette characters with particle effects and living shadows.
- `atmospheric`: Procedural dark tension visuals with fog, lighting shifts, and vignette.

### 2.4 Voiceover & Subtitles Standard
- **Voice**: Christopher Neural (+12% rate, -1Hz pitch) via Edge-TTS (free, zero-cost).
- **Speed**: Calibrated 210 WPM (168–182 words per 50-second episode).
- **Duration**: Strict 50.0-second standard (acceptable window: 48.0s – 52.0s).
- **Subtitles**: Active word-highlight ASS subtitles rendered with readable margins and mobile-safe boundaries.

### 2.5 Multi-Channel & Publishing Safety Gates
- **Primary Destination**: Hit-Verse (`UCHhRxmRU8Dgkzn0NzY9bpVA`, `@hitverse001`).
- **OAuth Multi-Account Isolation**: Account 1 and Account 2 credentials separated in `backend/.credentials/`.
- **Mandatory Approval Workflow**: Public uploads are physically impossible without explicit human confirmation in the dashboard.
- **Emergency Stop**: Instantly halts all active publishing jobs upon operator trigger.

### 2.6 Storage & Cleanup Safety
- **Permanent Assets**: Minecraft footage, user-imported clips, and final production videos are strictly protected.
- **Temporary Cache**: Remote footage cache is reference-counted and deleted only when no active jobs or retries reference it.
- **Post-Publishing Deletion**: Local video deletion occurs only after verified successful upload and operator-configured settings.
