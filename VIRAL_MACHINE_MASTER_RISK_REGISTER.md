# VIRAL MACHINE — MASTER RISK REGISTER

**Project:** Viral Machine / ViralVerse Autonomous AI Content Platform
**Target Channel:** Hit-Verse (@hitverse001)
**Budget Standard:** Strict ₹0.00 — Zero Paid Infrastructure
**Last Audit Date:** 2026-11-15T22:05:00+05:30

---

## Risk Assessment & Mitigation Matrix

| Risk ID | Category | Description | Likelihood | Impact | Severity | Mitigation Strategy |
| :---: | :--- | :--- | :---: | :---: | :---: | :--- |
| **RSK-001** | **Financial** | Accidental introduction of paid APIs, cloud services, or trial credit expirations. | Low | Critical | **HIGH** | Strict ₹0 enforcement policy in code. Use exclusively local Python/FFmpeg and genuinely free open-source endpoints. Block any paid dependencies. |
| **RSK-002** | **Publishing Safety** | Accidental public publishing of unapproved videos to YouTube or Instagram. | Low | Critical | **HIGH** | Mandatory human approval gate in `publish_router.py`. Dry-run defaults. Public publishing physically requires explicit UI confirmation. Emergency stop kill-switch. |
| **RSK-003** | **Channel Safety** | Uploading content to wrong channel destination or corrupting Hit-Verse identity. | Low | High | **MEDIUM** | Hardcoded destination verification against `UCHhRxmRU8Dgkzn0NzY9bpVA` (@hitverse001). Isolated credentials for Account 1 vs Account 2. |
| **RSK-004** | **Data Loss** | Accidental deletion of permanent footage, Minecraft clips, or user-staged production assets. | Low | Critical | **HIGH** | Explicit safety locks in `media_cleanup_service.py`. Minecraft parkour path whitelisting. Active-job and retry reference counting. |
| **RSK-005** | **Hardware / Compute** | Rendering concurrency overloading CPU/GPU VRAM or crashing system. | Medium | High | **MEDIUM** | Hard concurrency limit of 1 heavy render job at a time. NVENC hardware checks with CPU libx264 graceful fallback. VRAM monitoring. |
| **RSK-006** | **Platform Quota** | YouTube Data API daily 10,000 unit quota exhaustion during high-volume operations. | Medium | Medium | **MEDIUM** | Local caching of channel metadata. Rate limiting. Resumable upload chunking. Quota error handling with graceful offline simulation fallback. |
| **RSK-007** | **Process Resilience** | IDE Language Server daemon crashes interrupting long-running background tasks. | High | Medium | **HIGH** | Persistent state checkpointing in `AG_PROGRESS.md`. Decoupled Uvicorn and Next.js servers. Bounded command execution. Crash recovery logic on restart. |
| **RSK-008** | **Copyright / Rights** | Use of unauthorized background footage or copyrighted music. | Low | High | **MEDIUM** | Rights registry in `asset_rights.json`. Strict CC BY 4.0 commercial validation for remote sources. Block unverified sources. Documented attribution. |
| **RSK-009** | **Duration Compliance** | Videos drifting outside the mandatory 48.0s – 52.0s vertical short retention window. | Low | Medium | **LOW** | Automated 174-word script enrichment and dynamic TTS rate calibration in `serialized_story_engine.py` and `story_parser_service.py`. |
