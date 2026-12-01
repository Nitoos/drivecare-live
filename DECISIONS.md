# DriveCare Live — Architecture Decisions

## D1 — Gemini Model: gemini-3.8-live (preview)

**Decision:** Use `gemini-3.8-live` on Vertex AI via `BidiGenerateContent`.  
**Why:** Preview access confirmed; this model handles Hinglish and Tanglish natively. Using Gemini Live API on Google Cloud is a hard requirement for the Builder Cup submission.  
**Trade-off:** Preview APIs can change; we pin to the specific endpoint and monitor for breaking changes.

## D2 — Auth: Firebase phone OTP + demo bypass

**Decision:** Firebase phone OTP for real users. A one-click demo bypass (hardcoded test UID, dev-mode ENV flag only) for hackathon judges.  
**Why:** OTP is production-safe and free. The bypass prevents judges from needing an Indian phone number.  
**Trade-off:** Demo bypass must never reach production; guarded by `DEMO_MODE=true` env flag not set in Cloud Run.

## D3 — Languages: Hinglish + Tanglish

**Decision:** System prompt instructs `gemini-3.8-live` to respond in the same language the user speaks, handling Hinglish (Hindi+English) and Tanglish (Tamil+English).  
**Why:** `gemini-3.8-live` supports both natively. No separate models or translators needed.  
**Trade-off:** Code-switched accuracy is model-dependent; eval set includes 8+ Hinglish and 4+ Tanglish cases.

## D4 — Camera: photo stub in prototype

**Decision:** Camera input is a file-picker stub ("photo uploaded" mock) for the prototype. Real JPEG frame streaming to Gemini is deferred.  
**Why:** Multimodal Live API (`realtimeInput.mediaChunks`) is in Public Preview and adds complexity. The 5 tool calls are demonstrable without it.  
**Trade-off:** `file_claim` and inspection flows use static photos, not live video. Will upgrade in a later iteration.

## D5 — Agent framework: ADK InMemoryRunner (preferred), direct BidiGenerateContent (fallback)

**Decision:** Use ADK `InMemoryRunner` with `LiveRequestQueue` as the agent session manager. Fall back to a direct `BidiGenerateContent` async loop if ADK adds blocking friction in Phase 3.  
**Why:** ADK handles turn detection, tool dispatch, and session cleanup out of the box. The hard rule is Gemini Live API on Google Cloud, not ADK itself.  
**Trade-off:** ADK's Live API integration is relatively new; Phase 3 may surface issues that require the fallback.

## D6 — Hosting: Cloud Run (min-instances=0)

**Decision:** Single Cloud Run service (`drivecare-relay`) in `us-central1` serving both the FastAPI backend and the static PWA frontend.  
**Why:** Scales to zero (fits $5 budget); single container simplifies the demo deploy; `us-central1` is required because Gemini Live API is GA only there.  
**Trade-off:** Cold-start latency (~1–2 s) on first request; acceptable for a demo where the judge triggers it manually.

## D7 — All tools are mocked stubs

**Decision:** All 5 ADK tools (`dispatch_roadside`, `find_charger`, `manual_lookup`, `book_service`, `file_claim`) return realistic-looking fake data from in-process Python functions.  
**Why:** No OEM, insurer, or roadside integration exists in the prototype timeline. The agent reasoning and tool execution loop is demonstrable with stubs.  
**Trade-off:** Real-world latency, error handling, and retry logic not tested in Phase 4. Noted as a commercial viability gap in the submission.
