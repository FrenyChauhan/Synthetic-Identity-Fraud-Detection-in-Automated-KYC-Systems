# Production Readiness Audit

## 1. Executive Assessment

### 1.1 Current Maturity Rating: **Prototype / Portfolio-Ready**
The DeepKYC repository is currently at **Prototype / Portfolio-Ready** maturity. It is **NOT** ready for staging or production deployment.

### 1.2 Justification Based on Verified Repository Evidence
While the platform exhibits sophisticated multi-modal algorithmic components (MobileNetV3 ONNX transfer learning, PaddleOCR/EasyOCR dual-pass engine, ArcFace embeddings, XGBoost telemetry classification, and MediaPipe liveness tracking), the operational foundation contains critical vulnerabilities and architectural blockers:
1. **Security Vulnerabilities (P0)**: Live production credentials (MongoDB Atlas cluster credentials with root user/password, Cloudinary API keys, weak default JWT secrets) are committed in plaintext directly inside [`server/.env`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/server/.env).
2. **Broken Route Authentication (P0)**: Core biometric verification and bot analysis routes have authentication middleware commented out, and [`GET /api/kyc/analysis`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/server/routes/kycRoutes.js#L13) is completely unprotected, throwing server runtime 500 errors when accessed.
3. **Broken Operational Paths & Missing Assets (P1)**:
   - Startup launcher [`start-all.ps1`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/start-all.ps1#L48) and CI/CD workflow [`.github/workflows/deploy-hf.yml`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/.github/workflows/deploy-hf.yml#L41) point to `services/biometric/python-microservice`, a directory that does not exist in the repository.
   - Root [`package.json`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/package.json#L5) starts `src/orchestrator.js`, which does not exist.
   - MediaPipe model asset `biometric_cv/face_landmarker.task` is missing, causing biometric face liveness detection to fail automatically.
   - Port conflicts exist where multiple microservices default to port 8000.
4. **Mock Fallback Logic Bypassing Verification (P1)**:
   - If document OCR yields missing values, Document AI and legacy OCR routes return hardcoded dummy identities (`"Rahul Sharma"`, `"4521 8932 7120"`).
   - If `GET /api/kyc/analysis` fails, the frontend catches the error and injects a fabricated `TRUSTED` verdict.
   - In [`useBotDetection.js`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/client/src/hooks/useBotDetection.js#L90), any mouse movement over 2000px unconditionally overrides bot predictions to `human`.
5. **Zero Automated Testing (P2)**: 0% unit, integration, or end-to-end test coverage exists across all backend services, Python microservices, and web frontend.

---

## 2. Critical Findings

### Summary Table

| ID | Severity | Category | Component | Description | Effort | Fix Before Deploy? |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **SEC-01** | **P0** | Security | Server Configuration | Plaintext MongoDB Atlas, Cloudinary, and JWT secrets committed in `server/.env` | S | **YES** |
| **SEC-02** | **P0** | Security | Auth Middleware | Authentication middleware disabled/missing on critical API routes | S | **YES** |
| **SEC-03** | **P0** | Privacy / Compliance | Logging & Storage | Unmasked PII logged to stdout and stored unencrypted in database | M | **YES** |
| **REL-01** | **P1** | Reliability | Launch & CI/CD | Broken directory paths (`services/biometric/python-microservice`, `src/orchestrator.js`) | S | **YES** |
| **REL-02** | **P1** | Correctness | Biometric CV | Missing MediaPipe `face_landmarker.task` breaks video liveness | S | **YES** |
| **REL-03** | **P1** | Operational | Microservices | Port collision: Document AI, Biometric CV, and Legacy OCR all default to port 8000 | S | **YES** |
| **REL-04** | **P1** | Correctness | Anti-Fraud Logic | Client-side overrides and mock fallback data circumvent fraud detection | M | **YES** |
| **REL-05** | **P1** | Resilience | Architecture | Synchronous HTTP chaining without retries, timeouts, or circuit breakers | L | **YES** |
| **MAINT-01**| **P2** | Quality / Testing | All Repositories | Complete absence of automated unit, integration, and E2E test suites (0% coverage) | L | **YES** |
| **MAINT-02**| **P2** | Maintainability | Scaffolding | Dead code, duplicate OCR services, and empty 0-byte stub files | M | No |
| **MAINT-03**| **P2** | Containerization | DevOps | Missing Dockerfiles for Gateway/Frontend/Biometrics and no root `docker-compose.yml` | M | **YES** |
| **PERF-01** | **P2** | Performance | Biometrics / Logging | Synchronous file append logging in HTTP request path (`fs.appendFileSync`) | S | No |
| **DX-01**   | **P3** | Developer Exp | Scripts & Repo | Hardcoded absolute developer paths in test scripts (`D:\KYC\...`) | S | No |

---

### Detailed Findings

#### [SEC-01] Plaintext Production Secrets Committed to Version Control
- **Severity**: **P0 (Critical)**
- **Evidence**: [`server/.env`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/server/.env#L2-L9) contains active MongoDB Atlas connection URI with plaintext credentials (`kBAoFANMcpQFAUHS`), Cloudinary API secret (`ercN9ngLscsahjKq...`), and weak JWT secret (`supersecretjwttokencode_change_in_prod`).
- **Risk**: Full database takeover, arbitrary data exfiltration or deletion, unauthorized Cloudinary quota abuse, and forged identity tokens.
- **Recommended Fix**:
  1. Immediately rotate all compromised credentials in MongoDB Atlas and Cloudinary.
  2. Add `server/.env` and all `.env*` files to `.gitignore`.
  3. Provide `server/.env.example` with blank placeholder values.
  4. Purge git history using `git-filter-repo` or BFG Repo-Cleaner if public.
- **Estimated Effort**: S (Small)
- **Fix Before Deployment**: **Mandatory**

#### [SEC-02] Disabled and Missing Authentication Guards on Sensitive Endpoints
- **Evidence**:
  1. [`server/routes/kycRoutes.js`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/server/routes/kycRoutes.js#L13): `router.get('/analysis', getKycAnalysis)` lacks `protect`. In [`kycController.js`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/server/controllers/kycController.js#L435), `req.user._id` is accessed directly, triggering an unhandled `TypeError` (500 Internal Server Error) for unauthenticated requests.
  2. [`server/routes/botRoutes.js`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/server/routes/botRoutes.js#L8): `router.post('/analyze', analyzeBehavior)` has authentication commented out (`// router.post('/analyze', protect, analyzeBehavior)`).
  3. [`server/routes/biometricRoutes.js`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/server/routes/biometricRoutes.js#L18): Global router guard `// router.use(protect)` is commented out.
  4. [`server/middleware/authMiddleware.js`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/server/middleware/authMiddleware.js#L7): Token is read exclusively from `req.cookies.jwt`. No support for `Authorization: Bearer <token>` headers exists.
- **Risk**: Unauthorized users can trigger expensive ML inference, spoof biometric sessions, access another user's verification data, or crash the server.
- **Recommended Fix**:
  1. Enable `protect` middleware across all private routes.
  2. Support both `req.cookies.jwt` and `Authorization: Bearer <token>` in `authMiddleware.js`.
  3. Validate `req.user` existence before querying MongoDB.
- **Estimated Effort**: S (Small)
- **Fix Before Deployment**: **Mandatory**

#### [SEC-03] Unmasked PII Logged to Console and Unencrypted in Database
- **Evidence**:
  1. [`server/controllers/kycController.js`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/server/controllers/kycController.js#L129): `console.log('[KYC] Aadhaar OCR Complete:', JSON.stringify(data.data))` prints full 12-digit Aadhaar numbers, full names, dates of birth, and home addresses to stdout.
  2. Lines 225-228: `console.log("Aadhaar Name: ... PAN Name: ...")` dumps raw customer names and dates of birth.
  3. PII is stored unencrypted in MongoDB [`Kyc.js`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/server/models/Kyc.js#L11-L28).
- **Risk**: Violation of data protection regulations (GDPR, India DPDP Act 2023, UIDAI Aadhaar Regulations); exposure of sensitive PII in centralized log aggregators.
- **Recommended Fix**:
  1. Implement a masking utility (e.g., mask all but the last 4 digits of Aadhaar UIDs and PAN numbers).
  2. Strip sensitive fields from production logging.
  3. Implement field-level encryption for document numbers and personal details in MongoDB.
- **Estimated Effort**: M (Medium)
- **Fix Before Deployment**: **Mandatory**

#### [REL-01] Broken Path References in Scripts, Workflows, and Root Package
- **Evidence**:
  1. [`start-all.ps1`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/start-all.ps1#L48): Service 5 path configured as `services\biometric\python-microservice` (does not exist; code is in `biometric_cv/`).
  2. [`.github/workflows/deploy-hf.yml`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/.github/workflows/deploy-hf.yml#L41): CI/CD step attempts to rsync `services/biometric/python-microservice/` to Hugging Face Spaces, failing the build.
  3. Root [`package.json`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/package.json#L5): Specifies `"main": "src/orchestrator.js"` and `"start": "node src/orchestrator.js"`, but `src/orchestrator.js` does not exist.
- **Risk**: Platform automated startup scripts fail; CI/CD deployment fails immediately; developers cannot run standard `npm start`.
- **Recommended Fix**:
  1. Update `start-all.ps1` to reference `biometric_cv` on port 8080.
  2. Fix or archive `deploy-hf.yml` with correct service directory.
  3. Update root `package.json` scripts to reference valid entry points or workspaces.
- **Estimated Effort**: S (Small)
- **Fix Before Deployment**: **Mandatory**

#### [REL-02] Missing Model Asset Breaks MediaPipe Biometric Video Liveness
- **Evidence**: [`biometric_cv/app.py`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/biometric_cv/app.py#L23) expects `face_landmarker.task` in the local directory. The file is missing from the repository.
- **Risk**: MediaPipe FaceLandmarker initialization fails at startup; `FACE_MESH_AVAILABLE` is set to `False`; all video verification calls return `is_spoof: True` and `status: "NO_FACE_DETECTED"`, blocking legitimate applicant verification.
- **Recommended Fix**:
  1. Download Google MediaPipe `face_landmarker.task` during Docker build or via a setup download script.
  2. Add validation during health checks (`/health`) to report model readiness.
- **Estimated Effort**: S (Small)
- **Fix Before Deployment**: **Mandatory**

#### [REL-03] Port Collisions Across Python Microservices
- **Evidence**:
  1. [`services/document-ai/app/main.py`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/services/document-ai/app/main.py#L100) binds to port 8000.
  2. [`biometric_cv/app.py`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/biometric_cv/app.py#L228) hardcodes `uvicorn.run(app, host="0.0.0.0", port=8000)`.
  3. [`services/ocr/app/main.py`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/services/ocr/app/main.py#L193) binds to port 8000.
- **Risk**: Services crash with `EADDRINUSE` / `OSError: [Errno 98] Address already in use` when launched on the same host or VM.
- **Recommended Fix**:
  1. Standardize port allocation: Document AI (`8000`), Biometric CV (`8080`), Bot Detection (`5001`), Express Gateway (`5000`), Client (`5173`).
  2. Read ports from environment variables with consistent defaults.
- **Estimated Effort**: S (Small)
- **Fix Before Deployment**: **Mandatory**

#### [REL-04] Mock Fallback Data and Client-Side Decision Overrides Bypass Security Controls
- **Evidence**:
  1. [`services/document-ai/app/routers/document.py`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/services/document-ai/app/routers/document.py#L413-L448): Legacy OCR routes fall back to hardcoded mock identity fields (`"Rahul Sharma"`, `"4521 8932 7120"`, `"ABCDE1234F"`, `"12-05-1995"`) if OCR extraction fails.
  2. [`client/src/pages/KYCPage.jsx`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/client/src/pages/KYCPage.jsx#L107-L130): When `GET /api/kyc/analysis` returns an error, the frontend catches the exception and injects a fabricated consensus object with `isTrusted: 'TRUSTED'`.
  3. [`client/src/hooks/useBotDetection.js`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/client/src/hooks/useBotDetection.js#L90-L94): Overrides ML predictions to `human` if mouse movement distance exceeds 2000px.
  4. [`services/document-ai/face/pipeline.py`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/services/document-ai/face/pipeline.py#L128-L131): Generates random 512-D vectors if DeepFace is not installed.
- **Risk**: Forged or unreadable documents pass verification; bot attackers can trivially bypass detection by simulating simple cursor jitter; system produces false `TRUSTED` decisions.
- **Recommended Fix**:
  1. Remove all hardcoded identity fallback defaults in API responses; return explicit `422 Unprocessable Entity` or empty field objects with `validation: "missing"`.
  2. Remove client-side synthetic overrides in `KYCPage.jsx` and `useBotDetection.js`.
  3. Fail closed when ML dependencies are absent.
- **Estimated Effort**: M (Medium)
- **Fix Before Deployment**: **Mandatory**

#### [REL-05] Synchronous HTTP Microservice Chaining Lacks Fault Tolerance
- **Evidence**: In [`server/controllers/kycController.js`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/server/controllers/kycController.js#L187-L193), Document AI, Cloudinary, and Face Matching calls are executed synchronously in `Promise.all()`. Downstream HTTP timeouts or temporary 502/504 errors fail the entire submission. No retry mechanisms or dead-letter queues exist.
- **Risk**: Network hiccups or high CPU load during OCR cause permanent onboarding abandonment. Gateway server threads remain blocked during slow ML operations (10-15s).
- **Recommended Fix**:
  1. Add configurable timeouts and exponential backoff retries via `axios-retry`.
  2. For production, transition document intake to an asynchronous job queue (e.g., Redis + BullMQ or Celery) where client polls or receives WebSocket updates.
- **Estimated Effort**: L (Large)
- **Fix Before Deployment**: Recommended (Timeouts & Retries Mandatory)

#### [MAINT-01] 0% Automated Test Coverage Across Entire Codebase
- **Evidence**: No automated test suites exist. `npm test` across packages returns `"Error: no test specified"`. No pytest tests exist in `services/document-ai`, `services/bot-detection`, or `biometric_cv`.
- **Risk**: High risk of silent regressions during refactoring; no verification of OCR accuracy, fraud edge cases, or schema validation.
- **Recommended Fix**:
  1. Configure Jest / Supertest for Express gateway endpoints.
  2. Configure Pytest for Document AI, Bot Detection, and Biometric CV.
  3. Integrate automated test execution into GitHub Actions CI pipeline.
- **Estimated Effort**: L (Large)
- **Fix Before Deployment**: **Mandatory**

#### [MAINT-02] Dead Code, Redundant Services, and 0-Byte Stub Files
- **Evidence**:
  1. [`services/ocr/`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/services/ocr/) is an obsolete duplicate of [`services/document-ai/`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/services/document-ai/).
  2. Empty 0-byte stub files: [`orchestration/retry_logic.py`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/orchestration/retry_logic.py), [`orchestration/service_router.py`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/orchestration/service_router.py), [`orchestration/timeout_control.py`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/orchestration/timeout_control.py), [`shared/audit.py`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/shared/audit.py), [`shared/timers.py`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/shared/timers.py).
  3. Unused root script [`src/context.js`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/src/context.js).
- **Risk**: Confuses contributors, bloats repository maintenance, and causes misconfiguration during deployment.
- **Recommended Fix**: Consolidate OCR into `services/document-ai/`, delete or implement stub files, and document clean service boundaries.
- **Estimated Effort**: M (Medium)
- **Fix Before Deployment**: Optional for staging, Recommended for clean codebase

#### [MAINT-03] Incomplete Containerization and DevOps Strategy
- **Evidence**: Dockerfiles exist only for `services/document-ai`, `services/bot-detection/backend`, and `services/ocr`. No Dockerfiles exist for `server/`, `client/`, or `biometric_cv/`. There is no `docker-compose.yml` to orchestrate multi-container local execution.
- **Risk**: High environment drift between development and production; difficult deployment and scaling on Kubernetes or ECS.
- **Recommended Fix**: Create standardized Dockerfiles for all microservices and provide a root `docker-compose.yml` with health checks.
- **Estimated Effort**: M (Medium)
- **Fix Before Deployment**: **Mandatory**

#### [PERF-01] Synchronous File I/O in HTTP Request Path
- **Evidence**: [`server/controllers/biometricController.js`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/server/controllers/biometricController.js#L27) and [`server/routes/biometricRoutes.js`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/server/routes/biometricRoutes.js#L11) use `fs.appendFileSync()` to write debug logs on every incoming request.
- **Risk**: Blocks the Node.js single-threaded event loop under concurrent load, degrading API throughput.
- **Recommended Fix**: Replace with asynchronous structured logging via Pino or Winston streaming to stdout.
- **Estimated Effort**: S (Small)
- **Fix Before Deployment**: Recommended

---

## 3. Recommended Target Architecture

### 3.1 Architectural Principles
To transition DeepKYC into a reliable, enterprise-grade e-KYC platform:
1. **API Gateway / Ingress**: A reverse proxy (Nginx or Cloudflare / AWS ALB) terminating TLS, enforcing rate limiting, handling CORS, and routing traffic.
2. **Decoupled Asynchronous Queue**: Introduce a message broker (Redis + BullMQ) for heavy AI workloads (OCR, Forgery Detection, Video Analysis). The API Gateway immediately returns a job ticket (`202 Accepted`) and reports status via WebSockets or polling.
3. **Stateless Scalable Workers**: Python microservices deployed as stateless containers behind internal load balancers, autoscaling based on queue depth and CPU utilization.
4. **Secret Management**: External secret management (AWS Secrets Manager, HashiCorp Vault, or Doppler) injecting credentials as runtime environment variables.
5. **Zero-Trust Security**: Unified JWT validation with Bearer token header support, strict PII masking, and encrypted storage.

### 3.2 Target Architecture Diagram

```mermaid
graph TD
    User["Applicant Browser / Mobile App"] -->|HTTPS / WSS| Ingress["Ingress / Reverse Proxy (Nginx / ALB)<br/>Rate Limiting | TLS Termination | CORS"]
    
    subgraph DMZ ["Public Ingress Layer"]
        Ingress -->|Static Assets| CDN["Frontend CDN / S3 Bucket"]
        Ingress -->|API Traffic| Gateway["Node.js API Gateway (Cluster)<br/>- JWT Auth (Cookies & Bearer)<br/>- Input Validation & Sanitization<br/>- PII Masking & Audit Logger"]
    end
    
    subgraph Message_Queue ["Asynchronous Processing Layer"]
        Gateway -->|Enqueue KYC Job| Redis[("Redis Cluster<br/>BullMQ Job Queues & State Cache")]
        Redis -->|Dispatch Job| WorkerDoc["DocAI Worker Pool<br/>(FastAPI / Celery)"]
        Redis -->|Dispatch Job| WorkerBio["Biometric Worker Pool<br/>(FastAPI / Celery)"]
        Gateway -->|Sync Lightweight Score| BotSvc["Bot Detection Service<br/>(Flask / Gunicorn)"]
    end

    subgraph AI_Workers ["Stateless AI Worker Layer"]
        WorkerDoc -->|Image Preproc & Crop| OpenCV["OpenCV / PyMuPDF Engine"]
        OpenCV -->|Inference| ONNX["MobileNetV3 ONNX (Authenticity)"]
        OpenCV -->|Dual-Pass Text| OCR["PaddleOCR / EasyOCR Engine"]
        OpenCV -->|Face Crop & Vector| ArcFace["ArcFace Embeddings Engine"]
        
        WorkerBio -->|Video Frames| MP["MediaPipe FaceMesh (Task Asset)"]
        WorkerBio -->|Audio DSP & ASR| Audio["Librosa DSP + Local Whisper / ASR"]
    end
    
    subgraph Data_Storage ["Secure Data Persistence Layer"]
        Gateway -->|Encrypted Read/Write| MongoDB[("MongoDB Cluster (TLS)<br/>Field-Level Encrypted PII")]
        WorkerDoc -->|Private Upload| S3[("Secure Object Storage (S3 / Cloudinary)<br/>Encrypted at Rest / Short-Lived Signed URLs")]
        WorkerBio -->|Private Frames| S3
    end
    
    subgraph Observability ["Observability & Governance"]
        Gateway -.->|Structured JSON Logs| Prom["Prometheus & Grafana"]
        WorkerDoc -.->|Metrics & Traces| Prom
        WorkerBio -.->|Metrics & Traces| Prom
        Vault["Secrets Manager (Vault / Doppler)"] -.->|Inject Secrets| Gateway
        Vault -.->|Inject Secrets| WorkerDoc
    end
```

---

## 4. Refactoring Plan

A safe, phased, non-destructive improvement roadmap:

### Phase 0: Baseline & Branch Strategy
- **Scope**: Establish git hygiene and safe release branching.
- **Affected**: Repository root, `.gitignore`, documentation.
- **Proposed Changes**:
  1. Create a `refactor/production-hardening` branch.
  2. Verify existing code builds and runs in isolation without modifications.
  3. Create an automated test runner script to benchmark baseline performance.
- **Acceptance Criteria**: Baseline branch created; `.gitignore` updated to prevent committing `.env`.
- **Validation**: `git status` verifies clean tracking.

### Phase 1: Security & Configuration (P0 Fixes)
- **Scope**: Credential rotation, secrets isolation, authentication fixes.
- **Affected Files**:
  - [`server/.env`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/server/.env) -> Replace with `server/.env.example`
  - [`server/routes/kycRoutes.js`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/server/routes/kycRoutes.js)
  - [`server/routes/botRoutes.js`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/server/routes/botRoutes.js)
  - [`server/routes/biometricRoutes.js`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/server/routes/biometricRoutes.js)
  - [`server/middleware/authMiddleware.js`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/server/middleware/authMiddleware.js)
  - [`client/src/hooks/useBotDetection.js`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/client/src/hooks/useBotDetection.js)
  - [`client/src/pages/KYCPage.jsx`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/client/src/pages/KYCPage.jsx)
- **Proposed Changes**:
  1. Add `protect` to `GET /api/kyc/analysis`, `POST /api/bot-detection/analyze`, and `POST /api/biometric/*`.
  2. Update `authMiddleware.js` to parse both `Authorization: Bearer <token>` and `req.cookies.jwt`.
  3. Remove client-side prediction overrides and mock fallback data injection in frontend.
  4. Implement PII log redaction helper (`maskAadhaar`, `maskPan`).
- **Acceptance Criteria**: Unauthenticated requests to `/analysis`, `/bot-detection/analyze`, and `/biometric/*` return `401 Unauthorized`. Real credentials are removed from git tracking.
- **Regression Risks**: Frontend requests without credentials will receive 401 until properly authenticated.
- **Validation**:
  ```powershell
  curl -i http://localhost:5000/api/kyc/analysis
  # Expected: 401 Unauthorized
  ```

### Phase 2: Operational Reliability & Path Fixes (P1 Fixes)
- **Scope**: Fix broken launch scripts, port conflicts, and missing assets.
- **Affected Files**:
  - [`start-all.ps1`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/start-all.ps1)
  - [`stop-all.ps1`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/stop-all.ps1)
  - [`package.json`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/package.json) (Root)
  - [`services/biometric-cv/app.py`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/services/biometric-cv/app.py)
  - [`server/services/biometricService.js`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/server/services/biometricService.js)
  - [`.github/workflows/deploy-hf.yml`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/.github/workflows/deploy-hf.yml)
- **Proposed Changes**:
  1. Relocate biometric service to `services/biometric-cv` and configure `start-all.ps1` for port 8080.
  2. Change `app.py` default listen port to `8080` (resolving port 8000 collision).
  3. Provide automated download fallback for `services/biometric-cv/face_landmarker.task`.
  4. Add HTTP request timeouts (e.g., 30s) and error handling in `server/services/fastapiService.js` and `biometricService.js`.
  5. Fix root `package.json` scripts to avoid invoking missing `src/orchestrator.js`.
- **Acceptance Criteria**: `start-all.ps1` successfully launches all 5 services with no port collisions. MediaPipe FaceLandmarker initializes without warning.
- **Regression Risks**: Existing scripts expecting port 8000 for biometrics will need configuration update.
- **Validation**:
  ```powershell
  .\start-all.ps1
  # Verify ports 5000, 5173, 8000, 5001, 8080 are listening
  ```

### Phase 3: Code Structure & Technical Debt Consolidation
- **Scope**: Remove dead code, eliminate redundant services, standardize logging.
- **Affected Files**:
  - [`services/ocr/`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/services/ocr/) (Deprecate / Archive)
  - [`orchestration/`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/orchestration/) (Implement or clean 0-byte stubs)
  - [`shared/`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/shared/) (Clean unused stubs)
  - [`server/controllers/biometricController.js`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/server/controllers/biometricController.js) (Remove synchronous file logging)
- **Proposed Changes**:
  1. Archive redundant `services/ocr` folder; redirect any legacy references to `services/document-ai`.
  2. Implement proper logging library (Winston/Pino) replacing `fs.appendFileSync()`.
  3. Clean up empty files (`retry_logic.py`, `service_router.py`, `timeout_control.py`, `audit.py`, `timers.py`).
- **Acceptance Criteria**: No 0-byte files remain in tree; synchronous file logging eliminated.
- **Regression Risks**: Low.

### Phase 4: Automated Testing & Quality Gates
- **Scope**: Introduce automated testing infrastructure.
- **Affected Files**:
  - `server/tests/` (New test directory)
  - `services/document-ai/tests/` (New test directory)
  - `services/bot-detection/tests/` (New test directory)
  - `package.json` (Server & Client)
- **Proposed Changes**:
  1. Setup Jest and Supertest in `server/` testing `/api/users`, `/api/kyc`, and `/api/bot-detection`.
  2. Setup Pytest in `services/document-ai/` with fixture images for Aadhaar and PAN validation.
  3. Setup Pytest in `services/bot-detection/backend/` testing feature reconstruction and XGBoost inference.
  4. Configure GitHub Actions CI workflow to run test suites on pull requests.
- **Acceptance Criteria**: `npm test` and `pytest` run cleanly in CI/CD pipeline with >70% line coverage on core handlers.
- **Validation**:
  ```bash
  cd server && npm test
  cd services/document-ai && pytest
  ```

### Phase 5: Containerization & Deployment Orchestration
- **Scope**: Production Docker configuration and local multi-service orchestration.
- **Affected Files**:
  - `server/Dockerfile` (New)
  - `client/Dockerfile` (New)
  - `biometric_cv/Dockerfile` (New)
  - `docker-compose.yml` (New root file)
  - `docker-compose.override.yml.example` (New)
- **Proposed Changes**:
  1. Write multi-stage Dockerfile for React client (Node build + Nginx alpine).
  2. Write production Dockerfile for Express gateway.
  3. Write Dockerfile for `biometric_cv` including system dependencies and model downloads.
  4. Build unified `docker-compose.yml` defining networks, ports, volume mounts, health checks, and restart policies.
- **Acceptance Criteria**: Running `docker compose up --build` launches all 5 services with healthy status checks.
- **Validation**:
  ```bash
  docker compose up -d
  docker compose ps
  ```

### Phase 6: Monitoring & Operational Observability
- **Scope**: Production metrics, health checks, and audit logging.
- **Affected Files**:
  - `server/server.js` (Add `/health` and Prometheus metrics)
  - `services/document-ai/app/main.py`
  - `services/bot-detection/backend/app.py`
  - `biometric_cv/app.py`
- **Proposed Changes**:
  1. Add standardized `/health` and `/ready` endpoints across all services returning JSON with dependency statuses (MongoDB, downstream services, models).
  2. Integrate Prometheus metrics (`prom-client` in Node.js, `prometheus-fastapi-instrumentator` in Python) tracking request durations, error rates, and inference latencies.
- **Acceptance Criteria**: Metrics endpoints exposed at `/metrics`; health endpoints accurately report degraded states.

---

## 5. Production Checklist

### Secrets & Configuration
- [ ] Remove `server/.env` from git tracking and add to `.gitignore`.
- [ ] Rotate compromised MongoDB Atlas connection string credentials.
- [ ] Rotate compromised Cloudinary API key and secret.
- [ ] Generate cryptographically strong `JWT_SECRET` (minimum 256 bits).
- [ ] Provide comprehensive `.env.example` files across all components.
- [ ] Implement central secret injection via environment variables or secret manager.

### Authentication & Authorization
- [ ] Enable `protect` middleware on `GET /api/kyc/analysis`.
- [ ] Enable `protect` middleware on `POST /api/bot-detection/analyze`.
- [ ] Enable `protect` middleware on `POST /api/biometric/*`.
- [ ] Update `authMiddleware.js` to support `Authorization: Bearer <token>` header.
- [ ] Implement RBAC (Admin vs Compliance Auditor vs Standard User).
- [ ] Implement rate limiting on `/api/users/auth` and `/api/users` (brute-force defense).

### API Validation & Error Handling
- [ ] Add request body validation schemas (Joi / Zod) in Express controllers.
- [ ] Standardize error responses to RFC 7807 problem details JSON format.
- [ ] Implement global unhandled rejection and exception handlers that exit cleanly.
- [ ] Remove hardcoded mock identity fallbacks in `services/document-ai/app/routers/document.py`.
- [ ] Remove hardcoded consensus overrides in `client/src/pages/KYCPage.jsx`.
- [ ] Remove client-side bot detection override in `client/src/hooks/useBotDetection.js`.

### Database, Indexes & Data Integrity
- [ ] Add unique compound index on `Kyc` (`{ user: 1 }`).
- [ ] Add TTL index on `BiometricSession` (`{ 'challenge.expires_at': 1 }`).
- [ ] Add indexes on `BiometricAttempt` (`{ session_id: 1 }`).
- [ ] Implement Mongoose transaction sessions for multi-document operations.
- [ ] Configure automated daily MongoDB Atlas backup snapshots and point-in-time recovery.

### File Uploads & PII Protection
- [ ] Validate uploaded file magic numbers (file-type header detection, not just mime-type string).
- [ ] Enforce strict file size limits (e.g., maximum 5MB per document).
- [ ] Implement Aadhaar UID masking (masking first 8 digits) in database and API responses.
- [ ] Strip raw PII (names, dates of birth, UIDs) from application stdout logging.
- [ ] Enable encryption-at-rest for uploaded documents in Cloudinary / S3.
- [ ] Implement automated data retention and document deletion policy after verification.

### Queue & Microservice Resilience
- [ ] Implement HTTP request timeouts (e.g., 15s) on all microservice Axios calls.
- [ ] Add exponential backoff retry policies for transient network failures.
- [ ] Decouple synchronous document processing into an asynchronous job queue (Redis + BullMQ).
- [ ] Implement circuit breaker pattern (e.g., Opossum) to prevent cascading failures when an AI service is down.

### ML Inference Reliability & Model Management
- [ ] Download and verify `biometric_cv/face_landmarker.task` during image build.
- [ ] Version and pin model weights (`best_model.onnx`, `xgb_model.pkl`) with SHA256 checksums.
- [ ] Pin exact library versions in `requirements.txt` for all Python services.
- [ ] Fail closed with actionable errors if DeepFace or MediaPipe dependencies fail to load.
- [ ] Set thread concurrency limits in Uvicorn / PyTorch to prevent CPU thrashing.

### Testing & Quality Assurance
- [ ] Implement unit test suite for Express controllers and middleware (>70% coverage).
- [ ] Implement unit test suite for Document AI quality checks, OCR parsing, and validation.
- [ ] Implement unit test suite for Bot Detection feature engineering and inference.
- [ ] Implement end-to-end integration test covering complete onboarding flow with synthetic test fixtures.
- [ ] Configure linting and static analysis (ESLint, Flake8, Black) in pre-commit hooks.

### Containerization & Deployment
- [ ] Build production multi-stage Dockerfiles for Gateway, Client, Document AI, Bot Detection, and Biometric CV.
- [ ] Provide production-ready `docker-compose.yml` with health checks, resource limits, and internal bridge network.
- [ ] Eliminate port collisions across microservices (Document AI: 8000, Bot Detection: 5001, Biometric CV: 8080).
- [ ] Configure Nginx / Reverse Proxy with HTTP/2 and gzip compression.

### Observability & Logging
- [ ] Replace `console.log()` and `print()` with structured JSON loggers (Pino, Winston, Python structlog).
- [ ] Remove synchronous file logging (`fs.appendFileSync`) from `biometricController.js`.
- [ ] Expose standardized `/health` and `/ready` endpoints on all services.
- [ ] Expose Prometheus metrics on all services.
- [ ] Implement correlation ID (`X-Request-ID`) propagation across Gateway and Python microservices.

### Documentation & Developer Experience
- [ ] Update `README.md` to reflect true repository file paths and microservice ports.
- [ ] Correct service paths in `start-all.ps1` and `start-all.bat`.
- [ ] Remove hardcoded local paths (`D:\KYC\...`) from test scripts.
- [ ] Archive obsolete `services/ocr` service and document migration to `services/document-ai`.
