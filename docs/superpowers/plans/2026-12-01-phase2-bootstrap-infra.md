# DriveCare Live — Phase 2: Bootstrap Infra

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:executing-plans` to implement this plan task-by-task. Steps use checkbox syntax for tracking.

**Goal:** Stand up all GCP infrastructure for DriveCare Live with one idempotent shell script (`infra/setup.sh`).

**Architecture:** One Cloud Run service account with least-privilege IAM bindings; one Firestore Native database; one Cloud Storage bucket for media uploads; one Artifact Registry docker repo; two Secret Manager secrets (placeholders — real values added manually after setup); a $5/month budget alert with thresholds at 50%, 90%, 100%.

**Tech Stack:** bash, gcloud CLI, GCP project `drivecare-v2`, region `us-central1`

**Spec:** Phase 1 design artifact (https://claude.ai/artifact/2wfzFDcmtfJ2NCc4Uuid1k)

## Global Constraints
- Project: `drivecare-v2` · Region: `us-central1`
- Budget hard cap: $5/month; alerts at 50 / 90 / 100 %
- Every script must be idempotent — safe to re-run with no side effects
- Service account uses least-privilege IAM — no `Owner`, `Editor`, or project-wide wildcards
- No secrets in code, env files, or git — all credentials go into Secret Manager as named secrets
- No Cloud Run min-instances > 0, no Cloud SQL, no always-on compute

## Review Focus
1. **Idempotency** — `gcloud services enable` is idempotent; all resource-create steps must check existence first with `describe` before calling `create`.
2. **Least-privilege** — SA gets exactly the 6 roles listed; `roles/storage.objectAdmin` is project-scoped here but bucket-scoped binding is added separately for clarity.
3. **Public bucket** — Bucket must have `--uniform-bucket-level-access` and no `allUsers` binding; verify with `gcloud storage buckets get-iam-policy`.
4. **Secret placeholders** — `gemini-api-key` and `firebase-admin-sdk` are created with `PLACEHOLDER_REPLACE_ME`; the README must clearly tell the operator to overwrite them before Phase 3 starts.
5. **Budget API ordering** — `billingbudgets.googleapis.com` must be enabled *before* `gcloud billing budgets create` runs; the enable block must list it first.

---

### Task 1: Project skeleton

**Files:**
- Create: `README.md`
- Create: `DECISIONS.md`
- Create: `.gitignore`
- Create: `docs/superpowers/plans/2026-12-01-phase2-bootstrap-infra.md` (this file)

**Interfaces:**
- Produces: `git` repo root with scaffolding committed

- [ ] Write `README.md`, `DECISIONS.md`, `.gitignore`
- [ ] `git init && git add -A && git commit -m "chore: initial project skeleton"`

---

### Task 2: infra/setup.sh — enable APIs

**Files:**
- Create: `infra/setup.sh` (partial — APIs section)

**Interfaces:**
- Produces: All required GCP APIs enabled in `drivecare-v2`

- [ ] Write shebang + variable block at top of `infra/setup.sh`
- [ ] `gcloud services enable` block listing all 11 APIs
- [ ] Verify: `gcloud services list --enabled --project=drivecare-v2 | grep -E "run|firestore|aiplatform|secretmanager|artifactregistry|cloudbuild"`
  - Expected: all 6 names appear

---

### Task 3: infra/setup.sh — service account + IAM

**Files:**
- Modify: `infra/setup.sh` (SA + IAM section)

**Interfaces:**
- Consumes: SA_EMAIL from variable block
- Produces: `drivecare-relay@drivecare-v2.iam.gserviceaccount.com` with 6 project-level roles

- [ ] Idempotent SA create block (`describe || create` pattern)
- [ ] Loop over 6 roles calling `add-iam-policy-binding` (idempotent)
- [ ] Verify: `gcloud iam service-accounts describe drivecare-relay@drivecare-v2.iam.gserviceaccount.com`
  - Expected: service account listed

---

### Task 4: infra/setup.sh — Firestore + Cloud Storage + Artifact Registry

**Files:**
- Modify: `infra/setup.sh` (datastores section)

**Interfaces:**
- Produces: Firestore database (native, us-central1), bucket `gs://drivecare-v2-media`, registry `drivecare`

- [ ] Firestore: `describe || create` for the default database
- [ ] Storage: `describe || create` with `--uniform-bucket-level-access`; add bucket-scoped IAM binding for SA
- [ ] Artifact Registry: `describe || create` with `--repository-format=docker`; grant SA `roles/artifactregistry.reader`
- [ ] Verify: `gcloud storage buckets describe gs://drivecare-v2-media`
  - Expected: bucket listed with uniform access = enabled

---

### Task 5: infra/setup.sh — Secret Manager + budget alert

**Files:**
- Modify: `infra/setup.sh` (secrets + budget section)
- Create: `infra/teardown.sh`

**Interfaces:**
- Produces: Secrets `gemini-api-key` and `firebase-admin-sdk` with placeholder values; budget alert at $5

- [ ] Secrets: `describe || create` for each; grant SA `secretAccessor` on each individual secret
- [ ] Budget: get billing account from `gcloud billing projects describe`; check for existing budget by display-name; `create` if absent
- [ ] Write `infra/teardown.sh` (interactive confirm gate before any destructive step)
- [ ] `chmod +x infra/setup.sh infra/teardown.sh`
- [ ] Verify: `gcloud secrets list --project=drivecare-v2`
  - Expected: `gemini-api-key` and `firebase-admin-sdk` listed

---

### Task 6: Run + verify + commit

- [ ] `bash infra/setup.sh` — full run
- [ ] Check exit code = 0
- [ ] Run idempotency check: `bash infra/setup.sh` a second time — must succeed with "already exists" messages, no errors
- [ ] `git add -A && git commit -m "feat: bootstrap GCP infra (setup.sh + teardown.sh)"`
