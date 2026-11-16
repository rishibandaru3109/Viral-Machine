# Viral Machine / ViralVerse (V1.0)

> **Autonomous AI Short-Form Video Production, 2D Cinematic Animation & Self-Recovering Cloud Publishing Engine**

Viral Machine (also branded as **ViralVerse**) is a production-grade, local-first content generation engine designed to transform trending topics, news feeds, and serialized scripts into high-retention 1080x1920 60 FPS vertical videos. It incorporates real-time trend intelligence, procedural 2D skeletal animation, neural text-to-speech synchronization, automated dual technical/creative quality control, persistent Google Drive cloud vaulting, and YouTube upload limit monitoring with circuit breakers.

---

## 1. Architecture Overview

Viral Machine is architected as a decoupled system featuring a high-performance **FastAPI (Python 3.10+)** backend and a reactive **Next.js 15 (React 19 / TypeScript / Tailwind CSS)** operations command center.

```
                    ┌───────────────────────────────────────────────┐
                    │          Next.js Frontend Dashboard           │
                    │   (Operations Command, Studio, Intelligence)  │
                    └───────────────────────┬───────────────────────┘
                                            │ REST / WebSocket
                    ┌───────────────────────▼───────────────────────┐
                    │          FastAPI Application Server           │
                    │  Lifespan Daemon Workers & Endpoint Routers   │
                    └───────┬───────────────────────────────┬───────┘
                            │                               │
            ┌───────────────▼──────────────┐ ┌──────────────▼──────────────┐
            │   Content Generation Core    │ │   Autonomous Cloud Vault    │
            │ • Trend Intelligence Scraper │ │ • Google Drive Cloud Vault  │
            │ • 2D Skeletal Animation (IK) │ │ • Autonomous Backlog Worker │
            │ • 210 WPM Speech Synthesizer │ │ • SHA-256 Checksum Verifier │
            │ • Dual QC Engine (Tech/Eval) │ │ • Local Disk Reclaimer      │
            └───────────────┬──────────────┘ └──────────────┬──────────────┘
                            │                               │
                            └───────────────┬───────────────┘
                                            │
                    ┌───────────────────────▼───────────────────────┐
                    │  YouTube Publishing & Safety Architecture     │
                    │ • Global Dry-Run Safety Override              │
                    │ • 6-Domain Persistent Circuit Breakers        │
                    │ • Centralized Non-Retryable Error Classifier  │
                    │ • Read-Only Background Limit & Quota Monitor  │
                    │ • Single-Worker Sequential Execution Queue    │
                    └───────────────────────────────────────────────┘
```

### Core Subsystems

1. **Trend Intelligence & Ingestion:**
   - Multi-source scraper supporting Hacker News Top, Google Daily Trends (US & India), Ars Technica, and ScienceDaily.
   - 8-dimensional viral ranking algorithm evaluating velocity, volume, sentiment, novelty, and relevance.
   - SHA-256 headline hashing for deduplication.

2. **Procedural 2D Skeletal Animation Engine (`backend/engine_2d`):**
   - Pure NumPy and Pillow skeletal rigging with analytical 2-bone Inverse Kinematics (IK).
   - Zero-foot-slip stance-locking locomotion, emotional facial expressions, and procedural props.
   - Deterministic 1080x1920 60 FPS rendering pipeline.

3. **Narrative Pacing & Neural TTS:**
   - Word-level pacing engine calibrated to 210 words per minute (~170 words across 50-second narrative blocks).
   - Integration with open-source local Kokoro ONNX neural speech synthesis (13 voice profiles) and Edge TTS fallback.

4. **Dual Quality Control (QC) Gate:**
   - **Technical QC:** Bitrate verification, vertical aspect ratio enforcement, non-black frame validation, and audio clipping detection.
   - **Creative QC:** Hook evaluation, narrative tension scoring, dialogue distribution, and visual scene transition pacing.

5. **Autonomous Cloud Vault & Backlog Migration (`backend/services/backlog_migration_service.py`):**
   - Background daemon thread automatically syncing completed and legacy renders to Google Drive.
   - Cryptographic bit-for-bit SHA-256 download verification prior to local disk cleanup.
   - Isolated failure handling (single file errors do not abort batch progression).

6. **Publishing Safety & Circuit Breakers (`backend/services/publishing_circuit_breaker.py`):**
   - 6 independent circuit breakers protecting against quota exhaustion (`API_UPLOAD_QUOTA_EXHAUSTED`), channel limits (`CHANNEL_UPLOAD_LIMIT`), authentication drops, cooldown intervals, account status, and uncertain states (`UNKNOWN_UPLOAD_STATE`).
   - Centralized error classifier immediately terminating retries on non-retryable YouTube API responses (HTTP 429 and HTTP 400 `uploadLimitExceeded`).

---

## 2. Directory Structure

```
viral-machine/
├── backend/
│   ├── engine_2d/           # 2D skeletal animation engine (IK, rigs, scenes)
│   ├── generators/          # Video assembly, subtitles, audio, visuals
│   ├── providers/           # TTS & AI providers (Kokoro, Edge TTS, Gemini)
│   ├── publishers/          # YouTube & social media publishing managers
│   ├── scripts/             # Operational scripts (Drive auth, YouTube auth)
│   ├── services/            # Core services (Migration, Vault, Breakers, Scrapers)
│   ├── storage/             # Rig specs, benchmark templates & seed topics
│   ├── tests/               # Pytest automated test suites (47+ tests)
│   ├── main.py              # FastAPI server entry point & lifespan management
│   ├── requirements.txt     # Python dependencies
│   └── .env.example         # Backend environment template
├── frontend/
│   ├── public/              # Static frontend assets
│   ├── src/
│   │   ├── app/             # Next.js App router and layout
│   │   ├── components/      # UI components (Operations, Studio, Intelligence)
│   │   └── types/           # TypeScript interfaces & API models
│   ├── package.json         # Node.js dependencies
│   ├── tsconfig.json        # TypeScript configuration
│   └── next.config.ts       # Next.js build configuration
├── n8n_viralverse_workflow.json # n8n workflow integration template
├── AG_PROGRESS.md           # Engineering log & progress history
├── README.md                # Project documentation
└── .gitignore               # Comprehensive exclusion rules
```

---

## 3. Installation & Setup

### Prerequisites
- **Python:** 3.10 or higher
- **Node.js:** 18.0 or higher (with npm)
- **FFmpeg:** Installed and added to system `PATH` (NVIDIA NVENC hardware acceleration recommended)
- **Git**

### Backend Setup

1. **Navigate to the backend directory and create a virtual environment:**
   ```bash
   cd backend
   python -m venv .venv
   ```

2. **Activate the virtual environment:**
   - **Windows:**
     ```powershell
     .venv\Scripts\activate
     ```
   - **Linux / macOS:**
     ```bash
     source .venv/bin/activate
     ```

3. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure environment variables:**
   ```bash
   cp .env.example .env
   ```
   *Edit `.env` to configure ports or optional API keys.*

### Frontend Setup

1. **Navigate to the frontend directory:**
   ```bash
   cd ../frontend
   ```

2. **Install Node.js packages:**
   ```bash
   npm install
   ```

---

## 4. Running the Application

### 1. Start the Backend API Server
From the `backend` directory (with virtual environment active):
```bash
python -m uvicorn main:app --host 0.0.0.0 --port 8000
```
- API Documentation: `http://localhost:8000/docs`
- Health Check: `http://localhost:8000/`
- *Note:* On startup, FastAPI lifespan automatically initializes the autonomous migration worker and the background YouTube limit monitor.

### 2. Start the Frontend Command Center
From the `frontend` directory:
```bash
# Development mode:
npm run dev

# Or Production build:
npm run build
npm start
```
- Web Application: `http://localhost:3000`

---

## 5. Google Drive Cloud Vault Integration

Viral Machine uses Google Drive as an autonomous cloud video vault with strict zero-cost optimization:

- **Restricted OAuth Scope:** Operates exclusively under `https://www.googleapis.com/auth/drive.file`. The application only has access to files it creates, ensuring strict security.
- **Isolated Credentials:** Drive tokens are stored separately from YouTube credentials in `backend/.credentials/google_drive_token.json` to prevent token collision.
- **Initial Authorization:**
  To authorize Google Drive:
  ```bash
  python backend/scripts/authorize_google_drive.py
  ```
- **Automated Verification & Space Reclamation:**
  When videos are produced or migrated from the backlog, the backend:
  1. Streams the file to Google Drive under the designated folder hierarchy.
  2. Downloads the uploaded file to a temporary verification buffer.
  3. Computes the SHA-256 checksum and compares it against the local original.
  4. Deletes the local MP4 **only** after an exact hash match is confirmed.

---

## 6. Publishing Safety & YouTube Enforcement

To prevent accidental public uploads, channel strikes, and quota burns, Viral Machine employs multiple safety layers:

1. **Global Dry-Run Enforcement:**
   - By default, `PublisherManager` enforces `dry_run=True`. Real uploads to YouTube are blocked at the code level unless explicitly authorized in production configuration.
2. **Persistent Circuit Breakers:**
   - Stored in `backend/storage/circuit_breakers.json`.
   - If YouTube returns `429 (Rate Limit)` or `400 (uploadLimitExceeded)`, the respective breaker trips to `OPEN`.
   - The queue halts immediately without spamming retries.
3. **Read-Only Limit Monitor:**
   - Runs periodically in the background to inspect account health, check cooldowns, and safely transition breakers from `OPEN` to `HALF_OPEN`.
   - Never uploads dummy test videos to check quotas.
4. **Mandatory Human Approval Gate:**
   - Newly rendered videos enter the `awaiting_approval` state.
   - Operators review video quality, title, description, and tags before clicking "Approve" in the Operations Command dashboard.

---

## 7. Testing Suite

Viral Machine includes comprehensive test coverage for backend services, cloud policy, error classification, and migration logic.

Run the test suite with:
```bash
cd backend
python -m pytest tests/ -v
```

### Test Coverage Highlights:
- `tests/test_backend_migration_service.py`: Verifies process locking, batching, SHA-256 verification, and error isolation.
- `tests/test_autonomous_cloud_policy.py`: Verifies zero-cost budget constraints, Drive quota limits, and circuit breaker tripping thresholds.
- `tests/test_autonomous_publishing_and_cloud_vault.py`: Verifies YouTube error classification, read-only limit monitoring, and queue crash recovery.

---

## 8. Known Limitations & Notes

- **YouTube API Daily Quota:** Default YouTube Data API v3 projects have a daily quota of 10,000 units. A standard video upload costs ~1,600 units, allowing approximately 6 uploads per day per Google project.
- **Hardware Acceleration:** 60 FPS video rendering performs best with NVIDIA NVENC (`h264_nvenc`). Systems without an NVIDIA GPU automatically fall back to software encoding (`libx264`), which increases render time.
- **Local Storage Requirements:** Ensure at least 5 GB of free disk space is available for active rendering buffers before files are migrated to cloud storage.

---

## 9. License

This repository is maintained as private proprietary software. Unauthorized reproduction, distribution, or public publishing is strictly prohibited.
