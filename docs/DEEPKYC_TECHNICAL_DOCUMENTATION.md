# DeepKYC — Technical Documentation

## 1. Project Overview

### 1.1 Problem Statement
In automated Know Your Customer (KYC) and electronic identity verification (e-KYC) systems, traditional validation mechanisms struggle against modern adversarial fraud vectors:
- **Synthetic Identity Fraud**: Fabricated personal details blended with real identity numbers (Aadhaar, PAN).
- **Document Tampering & Digital Forgery**: Pixel manipulation, font inconsistency, metadata splicing, and digitally rendered cards.
- **Biometric Spoofing**: Presentation attacks (printed photos, high-resolution screens, 3D masks) and synthetic deepfake video injections.
- **Automated Bot Attacks**: Headless browsers, scripts (Selenium, Puppeteer), and credential replay engines attempting bulk onboarding.

DeepKYC is designed as an AI-assisted multi-layered verification and anti-fraud platform targeting automated onboarding pipelines for financial institutions, fintech applications, and government-regulated registries.

### 1.2 Target Users and Primary Use Cases
- **End Users (Applicants)**: Undergo a guided web-based onboarding workflow consisting of profile details, document uploads, interactive head movement tracking, and spoken passphrase challenge verification.
- **Compliance & Risk Officers**: Review consensus verdicts (`TRUSTED` vs `SUSPICIOUS`), cross-validation consistency tables, forgery heatmaps, and biometric match confidences.
- **Platform Engineers & Integrators**: Deploy modular microservices exposing REST APIs for automated intake, OCR extraction, biometric verification, and behavior telemetry scoring.

### 1.3 Verified Key Capabilities
Based on direct source code analysis, the repository implements:
1. **Behavioral Bot Detection**: In-browser mouse cursor tracking and event telemetry evaluated against an XGBoost classifier with custom feature engineering (trajectory length, acceleration, click cadence).
2. **Document Processing & OCR**: Dual-pass OCR supporting English and Hindi (via PaddleOCR and EasyOCR), PDF-to-image rasterization via PyMuPDF, and regex-based semantic extraction for Indian PAN and Aadhaar identity cards.
3. **Deep Learning Document Forgery Detection**: MobileNetV3-Small classifier running on ONNX Runtime CPU provider to evaluate document authenticity (`REAL` vs `SYNTHETIC`).
4. **Facial Embedding & Matching**: Document face detection via OpenCV Haar Cascades and 512-dimensional facial embedding generation via ArcFace (DeepFace fallback), compared using cosine similarity.
5. **Interactive Biometric Liveness Verification**: Dynamic challenge-response protocol requesting target head movement (nose coordinate tracking) and spoken voice passphrase verification (Google Speech Recognition + Librosa acoustic analysis).
6. **Consensus Trust Decisioning**: Multi-factor scoring aggregating behavioral telemetry, document forgery verdicts, identity field cross-matching (Aadhaar vs PAN vs User Profile), and biometric scores into a final KYC status (`verified` or `pending`).

### 1.4 Verified Technology Stack Matrix

| Component / Subsystem | Technology | Version / Framework | Role | Verified Path in Repository |
| :--- | :--- | :--- | :--- | :--- |
| **API Gateway / Server** | Node.js | Express 5.2.1, Mongoose 9.1.5 | REST orchestration, authentication, database persistence, streaming client updates | [`server/server.js`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/server/server.js) |
| **Web Frontend** | React / Vite | React 19.2.0, Vite 7.2.4, Tailwind CSS v4, Zustand 5.0 | User interface, webcam/microphone capture, behavioral telemetry collection, SSE/stream client | [`client/src/`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/client/src/) |
| **Document AI Microservice** | Python / FastAPI | FastAPI, Uvicorn, PyTorch, ONNXRuntime, OpenCV | Document intake, quality check, OCR, layout detection, MobileNetV3 authenticity, ArcFace | [`services/document-ai/`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/services/document-ai/) |
| **Bot Detection Service** | Python / Flask | Flask, XGBoost, Scikit-learn, Joblib | Behavioral anomaly scoring from mouse kinematics and synthetic web logs | [`services/bot-detection/backend/`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/services/bot-detection/backend/) |
| **Biometric CV & Audio** | Python / FastAPI | FastAPI, MediaPipe, OpenCV, Librosa, SpeechRecognition | Interactive movement challenge, eye-aspect ratio, audio liveness, ASR | [`services/biometric-cv/`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/services/biometric-cv/) |
| **Legacy OCR Service** | Python / FastAPI | FastAPI, EasyOCR, PyMuPDF | Legacy standalone OCR and face crop endpoint (predecessor to Document AI) | [`services/ocr/`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/services/ocr/) |
| **Database** | MongoDB | Mongoose ORM / MongoDB Atlas | User accounts, KYC submissions, biometric sessions, challenge attempts | [`server/models/`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/server/models/) |
| **Cloud Storage** | Cloudinary | Cloudinary SDK v2.9.0 | Offloaded document image storage and verified face frame archiving | [`server/config/cloudinary.js`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/server/config/cloudinary.js) |
| **Pipeline Scaffolding** | Python / JS | Custom classes | `KycSessionContext` contract and 12-layer pipeline scaffolding | [`orchestration/`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/orchestration/), [`shared/`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/shared/), [`src/`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/src/) |

---

## 2. System Architecture

### 2.1 Actual Implemented Components
The repository operates under a hybrid architecture:
1. **Node.js Express API Gateway (Port 5000)**: Serves as the central backend orchestrator. It manages MongoDB database transactions, cookie-based JWT sessions, Cloudinary image uploads, and initiates HTTP REST calls to the downstream Python microservices.
2. **React SPA Client (Port 5173)**: Handles applicant interaction, collects real-time mouse movement vectors via `useBotDetection`, streams camera feeds, records audio, and communicates with the Express backend using NDJSON streaming and REST calls.
3. **Document AI Microservice (Port 8000)**: FastAPI service executing image quality assessment, OpenCV perspective warping, YOLO/heuristic field localization, dual-pass OCR (PaddleOCR/EasyOCR), MobileNetV3 ONNX forgery inference, and ArcFace embedding generation.
4. **Behavioral Bot Detection Service (Port 5001)**: Flask service taking behavioral event arrays or pre-computed feature vectors, applying standard scalers, and running inference through a pre-trained XGBoost model (`xgb_model.pkl`).
5. **Biometric CV & Audio Service (Port 8000 default in code, 8080 intended)**: FastAPI service processing video recordings for head movement and landmark variance, plus audio WAV recordings for phrase matching (ASR) and spectral liveness.
6. **Abstract Orchestrator & Context (Stubs)**: [`shared/session_context.py`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/shared/session_context.py) and [`orchestration/pipeline_runner.py`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/orchestration/pipeline_runner.py) provide an offline, 12-layer pipeline scaffolding that is not wired to the live Express/FastAPI HTTP runtime.

### 2.2 Component Communication & Data Flow
- **Client to Gateway**: HTTP POST requests (`credentials: 'include'`). Document upload uses `multipart/form-data` and reads chunked NDJSON (`application/x-ndjson`) for real-time progress updates.
- **Gateway to Microservices**: Synchronous HTTP calls via `axios` with `form-data` multipart streams.
- **Gateway to MongoDB**: Mongoose connection over TLS to MongoDB Atlas or local MongoDB.
- **Gateway / Microservices to Cloudinary**: Direct HTTPS upload streams using Cloudinary API keys.
- **Cross-Service Queue**: **Not verified from repository**. No Redis, RabbitMQ, Kafka, or BullMQ message queues exist; all inter-service execution is synchronous HTTP.

### 2.3 System Architecture Diagram

```mermaid
graph TD
    Client["React 19 SPA (Vite :5173)<br/>[Camera, Audio, Mouse Telemetry]"]
    
    subgraph Express_Gateway ["Node.js / Express API Gateway (:5000)"]
        AuthCtrl["authController.js"]
        KycCtrl["kycController.js"]
        BioCtrl["biometricController.js"]
        BotCtrl["botController.js"]
        FastApiSvc["services/fastapiService.js"]
        BioSvc["services/biometricService.js"]
        MvVal["services/movementValidator.js"]
    end
    
    subgraph Storage ["External Persistence & Cloud"]
        Mongo[("MongoDB Atlas<br/>User, Kyc, BiometricSession")]
        Cloudinary[("Cloudinary Media Storage<br/>aadhaar, pan, biometric_verified")]
    end
    
    subgraph Python_AI ["Python AI Microservices Layer"]
        DocAI["Document AI Service (:8000 FastAPI)<br/>- Quality & Perspective<br/>- YOLO Layout / Heuristics<br/>- PaddleOCR / EasyOCR<br/>- MobileNetV3 ONNX (Forgery)<br/>- ArcFace / DeepFace"]
        BotService["Bot Detection Service (:5001 Flask)<br/>- Feature Engineering<br/>- StandardScaler Pipeline<br/>- XGBoost Model"]
        BioCV["Biometric CV & Audio (:8080 / :8000 FastAPI)<br/>- MediaPipe FaceLandmarker<br/>- Eye Aspect Ratio (EAR)<br/>- SpeechRecognition ASR<br/>- Librosa Spectral Analysis"]
    end
    
    Client -->|REST & NDJSON Stream| Express_Gateway
    Express_Gateway -->|Mongoose| Mongo
    Express_Gateway -->|Upload Streams| Cloudinary
    
    KycCtrl --> FastApiSvc
    BioCtrl --> BioSvc
    BotCtrl -->|HTTP POST| BotService
    
    FastApiSvc -->|POST /api/ocr/aadhaar<br/>POST /api/ocr/pan<br/>POST /api/document/process| DocAI
    FastApiSvc -.->|POST /predict (:8001)| DocAI
    FastApiSvc -.->|POST /verify-face (:8002)| BioCV
    
    BioSvc -->|POST /analyze-video<br/>POST /analyze-audio| BioCV
```

### 2.4 Synchronous vs Asynchronous Flows
- **Synchronous Flows**:
  - User Authentication (`POST /api/users/auth`, `POST /api/users`)
  - Personal Info submission (`POST /api/kyc/info`)
  - Bot behavioral inference (`POST /api/bot-detection/analyze` -> `POST :5001/predict`)
  - Biometric challenge generation (`POST /api/biometric/challenge/initiate`)
  - Biometric video analysis (`POST /api/biometric/face/submit` -> `POST :8080/analyze-video`)
  - Voice verification (`POST /api/biometric/voice/submit` -> `POST :8080/analyze-audio`)
  - Final KYC analysis retrieval (`GET /api/kyc/analysis`)
- **Pseudo-Asynchronous (Parallelized Synchronous) Flows**:
  - Document Upload (`POST /api/kyc/upload`): Initiates parallel execution of Cloudinary upload, Aadhaar OCR, and PAN OCR via `Promise.all()`. Responses are streamed progressively to the client as newline-delimited JSON chunks.
- **Asynchronous Background Processing (Workers/Queues)**:
  - **Not verified from repository**. No background task queue or message broker is implemented.

---

## 3. Repository Map

```text
d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/
├── .github/
│   └── workflows/
│       └── deploy-hf.yml          # GitHub Actions workflow targeting Hugging Face Spaces
├── client/                        # React 19 Frontend SPA (Vite + Tailwind v4 + Zustand)
│   ├── src/
│   │   ├── components/            # UI components (Navbar, LiveBotDetector)
│   │   │   └── biometric/         # FaceLiveness.jsx, VoiceVerification.jsx
│   │   ├── hooks/                 # useBotDetection.js (cursor kinematics collection)
│   │   ├── pages/                 # KYCPage.jsx, LandingPage, LoginPage, ProfilePage, SignupPage
│   │   ├── store/                 # authStore.js (Zustand state management)
│   │   ├── App.jsx                # Route definitions
│   │   ├── index.css              # Global styles & Tailwind directives
│   │   └── main.jsx               # React DOM entry point
│   ├── package.json               # Client dependencies
│   ├── vite.config.js             # Vite configuration
│   └── vercel.json                # Vercel deployment rewrite rules
├── docs/                          # Technical Architecture and Audit documentation
├── orchestration/                 # Abstract pipeline execution framework (Python)
│   └── pipeline_runner.py         # PipelineRunner class iterating over registered services
├── schemas/                       # JSON Schema definitions for session contracts
│   ├── explanation_schema.json    # Explainability payload schema
│   ├── feature_schema.json        # Feature dictionary schema
│   ├── risk_schema.json           # Risk evaluation output schema
│   └── session_schema.json        # KycSessionContext schema
├── server/                        # Central Express API Gateway
│   ├── config/
│   │   ├── cloudinary.js          # Cloudinary client & Multer disk/memory storage config
│   │   └── db.js                  # Mongoose MongoDB Atlas connection logic
│   ├── controllers/
│   │   ├── authController.js      # User registration, login, logout, profile
│   │   ├── biometricController.js # Biometric session, face challenge, voice verification
│   │   ├── botController.js       # Proxy to Python XGBoost bot detection service
│   │   └── kycController.js       # Document upload, parallel OCR, cross-match, consensus
│   ├── middleware/
│   │   └── authMiddleware.js      # JWT cookie authentication guard (`protect`)
│   ├── models/
│   │   ├── BiometricAttempt.js    # Schema for individual face/liveness attempts
│   │   ├── BiometricSession.js    # Schema for overall biometric challenge lifecycle
│   │   ├── Kyc.js                 # Unified verification record (OCR, Forgery, Biometric)
│   │   └── User.js                # User account schema with password hashing
│   ├── routes/
│   │   ├── authRoutes.js          # Endpoints under /api/users
│   │   ├── biometricRoutes.js     # Endpoints under /api/biometric
│   │   ├── botRoutes.js           # Endpoints under /api/bot-detection
│   │   └── kycRoutes.js           # Endpoints under /api/kyc
│   ├── services/
│   │   ├── biometricService.js    # HTTP client for Python biometric CV service
│   │   ├── fastapiService.js      # HTTP client for Document AI / OCR / Face matching
│   │   └── movementValidator.js   # Algorithmic EAR, blink counting, nose motion validation
│   ├── utils/
│   │   └── generateToken.js       # JWT creation and HTTP-only cookie setting
│   ├── server.js                  # Express application root, middleware, route registration
│   ├── package.json               # Server Node.js dependencies
│   └── .env                       # Environment configuration (active credentials)
├── services/
│   ├── biometric-cv/              # Python Biometric & Audio liveness microservice (:8080)
│   │   ├── app.py                 # FastAPI entry point for video liveness & audio endpoints
│   │   ├── audio_liveness.py      # AudioVerifier: ASR (Google), Librosa DSP heuristics
│   │   └── README_AUDIO.md        # Documentation for audio verification testing
│   ├── bot-detection/             # XGBoost Behavioral Biometrics Service
│   │   ├── backend/
│   │   │   ├── app.py             # Flask application (:5001) exposing /predict, /health
│   │   │   ├── feature_builder.py # MouseFeatureEngineer and WebLogFeatureEngineer
│   │   │   ├── inference_engine.py# RealTimeInferenceEngine (feature scaling + XGBoost)
│   │   │   ├── artifacts/         # Model weights (xgb_model.pkl, scaler_pipeline.pkl)
│   │   │   ├── Dockerfile         # Python 3.10 slim container definition
│   │   │   └── requirements.txt   # Flask, XGBoost, Scikit-learn dependencies
│   │   ├── frontend/              # Standalone demo React application for bot tracking
│   │   └── simulation/            # simulate_moderate_bot.py synthetic bot generator
│   ├── document-ai/               # Core Document AI & Authenticity Service
│   │   ├── app/
│   │   │   ├── main.py            # FastAPI entry point (:8000) with model pre-warming
│   │   │   ├── config/settings.py # Pydantic settings loading environment variables
│   │   │   ├── routers/document.py# Endpoints (/api/document/process, /api/ocr/*)
│   │   │   └── schemas/document.py# Pydantic models for DocumentIntelligenceReport
│   │   ├── authenticity/          # MobileNetV3 Transfer Learning Engine
│   │   │   ├── config.py          # Training and inference hyperparameters
│   │   │   ├── dataset.py         # PyTorch dataset loader with real/tampered splits
│   │   │   ├── evaluate.py        # Model evaluation script
│   │   │   ├── export_onnx.py     # ONNX exporter with dynamic axes
│   │   │   ├── inference.py       # AuthenticityInferencer using ONNX Runtime CPU
│   │   │   ├── model.py           # MobileNetV3-Small architecture definition
│   │   │   ├── train.py           # Two-phase transfer learning training routine
│   │   │   ├── transforms.py      # Albumentations data augmentation pipelines
│   │   │   └── weights/           # Trained artifacts (best_model.onnx, best_model.pth)
│   │   ├── detector/
│   │   │   └── layout.py          # LayoutDetector (YOLOv8n / heuristic fallback)
│   │   ├── face/
│   │   │   └── pipeline.py        # FacePipeline (Haar crop + ArcFace embedding via DeepFace)
│   │   ├── ocr/
│   │   │   └── engine.py          # OCREngine (Dual-pass PaddleOCR + EasyOCR)
│   │   ├── preprocessing/
│   │   │   ├── quality.py         # Image quality assessment (Laplacian blur, brightness)
│   │   │   └── transformer.py     # PDF to image, 4-point perspective warp, enhancement
│   │   ├── validation/
│   │   │   └── validator.py       # FieldValidator (Aadhaar 12-digit, PAN regex, normalization)
│   │   ├── cloudinary_client/     # Face crop Cloudinary upload helper
│   │   ├── Dockerfile             # Container definition for Document AI
│   │   └── requirements.txt       # Dependencies (fastapi, torch, onnxruntime, etc.)
│   ├── intake/                    # Scaffolded intake service (abstract)
│   │   ├── app/service.py         # IntakeService extending BaseService
│   │   └── domain/upload_handler.py# IntakeHandler validating payload
│   └── ocr/                       # Standalone Legacy OCR Service (FastAPI :8000)
│       ├── app/main.py            # Legacy endpoints for Aadhaar, PAN, face extraction
│       ├── Dockerfile             # Legacy Docker container definition
│       └── requirements.txt       # Legacy requirements
├── shared/                        # Shared Python contracts and utilities
│   ├── base_service.py            # BaseService abstract base class
│   ├── errors.py                  # KycError hierarchy (ValidationError, ProcessingError)
│   ├── logging.py                 # Structured logging helpers
│   ├── session_context.py         # KycSessionContext dataclass across 12 layers
│   ├── validators.py              # Regex format validator stubs
│   ├── audit.py                   # Empty stub (0 bytes)
│   └── timers.py                  # Empty stub (0 bytes)
├── src/
│   └── context.js                 # JavaScript port of KycSessionContext
├── start-all.ps1                  # PowerShell launcher for all 5 services
├── start-all.bat                  # Batch launcher wrapper
├── stop-all.ps1                   # Process terminator across ports 5000, 5173, 8000, 5001, 8080
├── stop-all.bat                   # Batch terminator wrapper
├── test-live-endpoints.ps1        # Connectivity test against Render deployment URLs
├── test_bot_detection.py          # Ad-hoc test script for Render bot endpoint
├── test_doc_preprocessing.py      # Ad-hoc test script for Render preprocessing endpoint
├── test_pan_ocr.py                # Ad-hoc test script for Render OCR endpoint
└── package.json                   # Root package.json pointing to nonexistent src/orchestrator.js
```

---

## 4. End-to-End Workflows

### 4.1 Authentication & Profile Setup Flow
1. Applicant visits the web application and registers via `POST /api/users` or logs in via `POST /api/users/auth`.
2. The server compares password hashes using `bcrypt.compare`, creates a signed JWT with a 30-day expiration, and attaches it as an HTTP-only cookie named `jwt`.
3. In Step 1 of the KYC onboarding page, the applicant submits personal details (`firstName`, `lastName`, `dateOfBirth`, `nationalIdNumber`) alongside initial behavioral telemetry via `POST /api/kyc/info`.
4. The server validates the cookie via `authMiddleware.protect`, updates the `User` model, sets `verificationStep = 2`, and stores the behavioral analysis result.

### 4.2 Document Intake, OCR & Authenticity Flow
1. In Step 2, the applicant uploads front-facing images or PDFs of both their Aadhaar card and PAN card.
2. The client initiates a single `POST /api/kyc/upload` request with `multipart/form-data`.
3. The Express controller saves incoming files to local `./uploads/` via Multer, sets response headers to `application/x-ndjson`, and opens an active chunked stream to the client.
4. **Parallel Processing**:
   - `uploadPromise`: Asynchronously streams both files to Cloudinary (`deepkyc/aadhaar` and `deepkyc/pan`) and stores resulting secure URLs.
   - `aadhaarOcrPromise`: Sends the Aadhaar file stream to Document AI `POST /api/ocr/aadhaar` (or fallback).
   - `panOcrPromise`: Sends the PAN file stream to Document AI `POST /api/ocr/pan`.
5. **Document AI Internal Execution**:
   - PyMuPDF converts PDF pages to PNG/JPEG images if needed.
   - OpenCV assesses blur (Laplacian variance), brightness, and contrast. If document boundaries are detected, a 4-point perspective warp rectifies the card.
   - Parallel inference: `AuthenticityInferencer` runs `best_model.onnx` via ONNX Runtime to determine `REAL` vs `SYNTHETIC` status and confidence.
   - Full image text is extracted via dual-pass OCR (English first, followed by multilingual Hindi).
   - Regex engines extract Aadhaar UID (`\b\d{4}\s\d{4}\s\d{4}\b`), PAN number (`^[A-Z]{5}[0-9]{4}[A-Z]$`), DOB, and gender.
   - OpenCV Haar Cascades locate the identity photo; DeepFace generates a 512-dimensional ArcFace embedding.
6. **Cross-Validation**:
   - Express server compares normalized strings between Aadhaar and PAN (`nameMatch`, `dobMatch`, `genderMatch`), and cross-checks against the user's registered profile (`profileMatch`).
   - Face matching evaluates cosine similarity between Aadhaar and PAN ArcFace embeddings (`distance = 1 - similarity`, threshold `0.68`).
7. **Consensus & Storage**:
   - A `Kyc` document is saved in MongoDB. If document forgery is `Real`, face distance `<= 0.68`, and profile names match, status becomes `verified` and `verificationStep` increments to 3.

```mermaid
sequenceDiagram
    autonumber
    actor User as Applicant (Browser)
    participant GW as Express Gateway (:5000)
    participant Cld as Cloudinary Storage
    participant DocAI as Document AI (:8000)
    participant DB as MongoDB Atlas

    User->>GW: POST /api/kyc/upload (Aadhaar + PAN)
    activate GW
    GW-->>User: 200 OK (NDJSON stream started)
    
    par Cloudinary Upload
        GW->>Cld: Upload Aadhaar & PAN files
        Cld-->>GW: URLs returned
        GW-->>User: {"type": "upload_complete"}
    and Document AI Processing
        GW->>DocAI: POST /api/ocr/aadhaar
        DocAI->>DocAI: Quality Check + MobileNetV3 Forgery ONNX
        DocAI->>DocAI: Dual-pass OCR (Paddle/EasyOCR) + ArcFace Embedding
        DocAI-->>GW: Aadhaar OCR, Authenticity & Face Embeddings
        GW-->>User: {"type": "ocr_aadhaar"} & {"type": "fraud_check"}
        
        GW->>DocAI: POST /api/ocr/pan
        DocAI->>DocAI: OCR + ArcFace Embedding
        DocAI-->>GW: PAN OCR & Face Embeddings
        GW-->>User: {"type": "ocr_pan"}
    end

    GW->>GW: Compute Cosine Distance (ArcFace Embeddings)
    GW-->>User: {"type": "face_match"}
    GW->>GW: Cross-Match Fields (Aadhaar vs PAN vs Profile)
    GW-->>User: {"type": "cross_match"}
    
    GW->>DB: Upsert Kyc & User (Step = 3)
    GW-->>User: {"type": "complete", "consensus": {...}}
    deactivate GW
```

### 4.3 Behavioral Telemetry & Bot Detection Flow
1. While the applicant fills forms on the client, `useBotDetection.js` records `mousemove` coordinates, timestamps, and `click` counts.
2. Every 2000 ms, the hook packages extracted features: `mouse_path_length`, `mouse_total_clicks`, and synthetic web log characteristics (`log_total_requests`, `log_unique_url_count`, etc.).
3. The hook dispatches `POST /api/bot-detection/analyze` to Express, which forwards the payload to Flask `POST http://127.0.0.1:5001/predict`.
4. Flask reconstructs the ordered feature vector, applies `StandardScaler` transformations from `scaler_pipeline.pkl`, and scores the sample with `xgb_model.pkl`.
5. Probabilities for classes (`human` vs `bot`) are returned to Express and back to the client.
6. **Client Override Rule**: If client-side `mouse_path_length > 2000px`, `useBotDetection.js` forcibly overrides any bot prediction to `human` with a manufactured `0.92+` score.

```mermaid
sequenceDiagram
    autonumber
    actor User as Applicant Interaction
    participant Hook as useBotDetection.js
    participant GW as Express Gateway (:5000)
    participant Flask as Bot Service (:5001)

    User->>Hook: Mouse moves & click events
    loop Every 2000ms (if events >= 5)
        Hook->>Hook: Compute path length, clicks, synthetic log metrics
        Hook->>GW: POST /api/bot-detection/analyze
        GW->>Flask: POST /predict {features, metadata}
        Flask->>Flask: StandardScaler.transform() + XGBoost.predict_proba()
        Flask-->>GW: {prediction, confidence, class_probabilities}
        GW-->>Hook: Return prediction
        alt Path Length > 2000px and prediction != human
            Hook->>Hook: Override to human (confidence >= 0.92)
        end
        Hook->>Hook: Update state & telemetry log
    end
```

### 4.4 Biometric Liveness & Challenge-Response Flow
1. In Step 3, the client requests a dynamic challenge via `POST /api/biometric/challenge/initiate`.
2. The backend generates a random coordinate target (`x: 0.1-0.9, y: 0.1-0.9`) and a randomized voice passphrase, saving a `BiometricSession` document with a 5-minute TTL.
3. The client displays a moving blue target circle on the video canvas while recording a 5-second WebM video.
4. Upon countdown expiration, the video blob is transmitted to `POST /api/biometric/face/submit`.
5. Express routes the video buffer to Python Biometric Service `POST /analyze-video`.
6. Python samples 10 frames from the video, applies MediaPipe `FaceLandmarker` to extract 468 landmark coordinates per frame, and computes Eye Aspect Ratio (EAR) and nose Z-depth variance.
7. If landmark detection succeeds, Express validates whether the user followed the dot (`movementValidator.validateMovement`).
8. If movement distance `< 0.2` and spoof score `< 0.5`, the attempt succeeds and `BiometricSession` is updated to `COMPLETED`.
9. In Step 4, the user records audio speaking the assigned passphrase. The client encodes a 16kHz mono WAV file and submits it to `POST /api/biometric/voice/submit`.
10. Python runs Google Speech Recognition ASR to transcribe the audio and computes Levenshtein fuzzy string distance against the expected phrase. Librosa performs spectral bandwidth, silence ratio, and MFCC variance checks to detect speaker playback or synthetic voices.

---

## 5. API Reference

### 5.1 Express API Gateway Endpoints (`server/`)

| Method & Route | Auth / Role | Request Schema | Success Response Shape | Error Statuses | Handler Controller | Side Effects |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `POST /api/users` | Public | JSON: `{ name, email, password }` | `201 Created`: `{ _id, name, email, kycStatus }` | 400 (User exists / Invalid data), 500 | `registerUser` | Hashes password; creates `User` document; sets `jwt` cookie |
| `POST /api/users/auth` | Public | JSON: `{ email, password }` | `200 OK`: `{ _id, name, email, kycStatus }` | 401 (Invalid credentials), 500 | `authUser` | Validates password; sets `jwt` cookie |
| `POST /api/users/logout` | Public | None | `200 OK`: `{ message: "Logged out successfully" }` | None | `logoutUser` | Clears `jwt` cookie |
| `GET /api/users/profile` | Private (`protect`) | None | `200 OK`: `{ _id, name, email, kycStatus, verificationStep }` | 401 (No token / Invalid), 404, 500 | `getUserProfile` | None |
| `POST /api/kyc/info` | Private (`protect`) | JSON: `{ firstName, lastName, dateOfBirth, nationalIdNumber, botResult? }` | `200 OK`: `{ _id, name, email, kycStatus, verificationStep: 2 }` | 401, 404, 500 | `updatePersonalInfo` | Updates `User` record; updates `botDetectionResult`; sets step to 2 |
| `POST /api/kyc/upload` | Private (`protect`) | Multipart: `aadhaar` (File), `pan` (File) | `200 OK` (Stream: `application/x-ndjson` progressive JSON chunks) | 400 (Missing files), 401, 404, 500 | `uploadDocuments` | Uploads to Cloudinary; calls DocAI; creates `Kyc` record; updates `User` |
| `POST /api/kyc/biometric` | Private (`protect`) | Multipart: `selfie` (File) | `200 OK`: `{ verified: boolean, distance?: number, threshold?: number }` | 400 (Missing file / Aadhaar URL), 401, 500 | `verifyBiometric` | Fetches Aadhaar from Cloudinary; writes temp files; runs DeepFace; updates `User` & `Kyc` |
| `GET /api/kyc/analysis` | **Public (Bug)** | None | `200 OK`: `{ user, documents, biometric, finalVerdict }` | 404 (KYC data missing), 500 (Throws if `req.user` undefined) | `getKycAnalysis` | None |
| `POST /api/bot-detection/analyze` | Public | JSON: `{ events?, features?, metadata? }` | `200 OK`: `{ prediction, confidence, class_probabilities, features_extracted }` | 400 (Invalid payload), 500, 502 | `analyzeBehavior` | Proxies call to Python Bot Detection Service (:5001) |
| `POST /api/biometric/challenge/initiate` | Public | JSON: `{ session_id? }` | `200 OK`: `{ session_id, challenge_id, face_challenge, voice_phrase, expires_at }` | 500 | `initiateChallenge` | Inserts `BiometricSession` document into MongoDB |
| `POST /api/biometric/face/submit` | Public | Multipart: `session_id`, `challenge_id`, `video_file` (WebM) | `200 OK`: `{ status: 'success', movement_score, spoof_score, liveness_percentage }` | 400 (Missing fields/movement fail), 401 (Spoof), 422 (No face), 502 | `submitFace` | Calls Biometric CV service; inserts `BiometricAttempt`; updates `BiometricSession` & `Kyc` |
| `POST /api/biometric/voice/submit` | Public | Multipart: `session_id`, `challenge_id`, `audio_file` (WAV) | `200 OK`: `{ message, phrase_match, transcription }` | 400 (Missing fields), 500 | `submitVoice` | Calls Biometric Audio service; updates `BiometricSession` & `Kyc` |

### 5.2 Document AI Microservice Endpoints (`services/document-ai/`)

| Method & Route | Auth | Request Parameters | Success Response Shape | Error Statuses | Module / Function |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `GET /` | None | None | `{"status": "UP", "service": "Document_AI_Layer_1", "mode": "Optimized CPU"}` | None | [`app/main.py`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/services/document-ai/app/main.py) |
| `GET /health` | None | None | `{"status": "UP", "models_loaded": boolean}` | None | [`app/main.py`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/services/document-ai/app/main.py) |
| `GET /ready` | None | None | `{"ready": bool, "ocr_engine": str, "layout_detector": str, ...}` | None | [`app/main.py`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/services/document-ai/app/main.py) |
| `POST /api/document/process` | None | Multipart `file` (Image/PDF), Query `languages` (Optional list) | `DocumentIntelligenceReport` JSON (Quality, Authenticity, Fields, Face, Times) | 400 (Invalid format / PDF fail), 500 | `document.process_document` |
| `GET /api/ocr/languages` | None | None | `{"supported_languages": dict, "default_languages": ["en", "hi"]}` | None | `document.list_supported_languages` |
| `POST /api/ocr/aadhaar` | None | Multipart `file` (Image/PDF) | `{"data": {Name, UID, DOB, Gender, Address, face}, "quality", "authenticity"}` | 500 | `document.extract_aadhaar_legacy` |
| `POST /api/ocr/pan` | None | Multipart `file` (Image/PDF) | `{"data": {Name, PAN_Number, Date_of_Birth, Father_Name, face}, "quality", "authenticity"}` | 500 | `document.extract_pan_legacy` |
| `POST /api/extraction/face`| None | Multipart `file` (Image/PDF) | Raw JPEG image stream (`image/jpeg`) | 400, 500 | `document.extract_face_legacy` |

### 5.3 Bot Detection Microservice Endpoints (`services/bot-detection/backend/`)

| Method & Route | Auth | Request Parameters | Success Response Shape | Error Statuses | Module / Function |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `GET /health` | None | None | `{"status": "ready", "model": "loaded"}` | None | [`app.py`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/services/bot-detection/backend/app.py) |
| `POST /predict` | None | JSON: `{ events: list, metadata: dict }` or `{ features: dict, metadata: dict }` | `{"prediction": str, "confidence": float, "class_probabilities": dict, "features_extracted": dict}` | 400 (No events/features), 500 | `app.predict` |

### 5.4 Biometric CV & Audio Service Endpoints (`biometric_cv/`)

| Method & Route | Auth | Request Parameters | Success Response Shape | Error Statuses | Module / Function |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `GET /health` | None | None | `{"status": "UP", "service": "BiometricCVService"}` | None | [`app.py`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/services/biometric-cv/app.py) |
| `GET /audio/challenge` | None | None | `{"token", "challenge", "pronunciation", "instruction"}` | None | `app.get_audio_challenge` |
| `POST /analyze-video` | None | Multipart: `file` (WebM video) | `{"face_detected": bool, "landmarks_sequence": list, "spoof_score": float, "is_spoof": bool, "liveness_percentage": int, "status": str}` | 500 | `app.analyze_video` |
| `POST /analyze-audio` | None | Form: `expected_phrase`, Multipart: `file` (WAV audio) | `{"verified": bool, "matching_score": float, "transcript": str, "liveness_score": float, "ai_detected": bool, "details": dict}` | 500 | `app.analyze_audio` |

---

## 6. Data Model

### 6.1 MongoDB Collections & Schemas

#### 1. `users` Collection ([`server/models/User.js`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/server/models/User.js))
- `name` (String, required): Full applicant name. **[PII]**
- `email` (String, required, unique): Applicant email address. **[PII]**
- `password` (String, required): Bcrypt-hashed password string.
- `dateOfBirth` (Date, optional): Date of birth. **[PII]**
- `nationalIdNumber` (String, optional): National identity card number. **[PII]**
- `aadhaarUrl` (String, optional): Cloudinary secure URL for Aadhaar card. **[PII]**
- `panUrl` (String, optional): Cloudinary secure URL for PAN card. **[PII]**
- `kycStatus` (String, enum: `['not_started', 'pending', 'verified', 'rejected']`, default: `'not_started'`).
- `verificationStep` (Number, default: 1): Current onboarding step (1 to 5).
- `botDetectionResult` (Subdocument):
  - `prediction` (String), `confidence` (Number), `analyzedAt` (Date).
- `timestamps`: `createdAt`, `updatedAt`.

#### 2. `kycs` Collection ([`server/models/Kyc.js`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/server/models/Kyc.js))
- `user` (ObjectId, ref: `'User'`, required): References owning user.
- `aadhaar` (Subdocument): `number` **[PII]**, `name` **[PII]**, `dob` **[PII]**, `gender`, `details` (Map of Mixed).
- `aadhaarForgeryDetection` (Subdocument): `verdict` (String), `confidence` (String), `raw_score` (Number), `filename` (String).
- `pan` (Subdocument): `number` **[PII]**, `name` **[PII]**, `fatherName` **[PII]**, `dob` **[PII]**, `details` (Map of Mixed).
- `faceMatch` (Subdocument): `isMatch` (Boolean), `distance` (Number), `threshold` (Number), `model` (String), `verified` (Boolean).
- `AadharPanMatch` (Subdocument): `nameMatch` (Boolean), `dobMatch` (Boolean), `genderMatch` (Boolean).
- `profileMatch` (Subdocument): `nameMatch` (Boolean), `dobMatch` (Boolean).
- `livenessCheck` (Subdocument): `movementPassed` (Boolean), `score` (Number), `spoofRisk` (Number), `livenessScore` (Number), `processedAt` (Date).
- `voiceCheck` (Subdocument): `phraseMatch` (Boolean), `transcription` (String), `mediaUrl` (String), `processedAt` (Date).
- `status` (String, enum: `['pending', 'verified', 'rejected', 'failed']`, default: `'pending'`).
- `timestamps`: `createdAt`, `updatedAt`.

#### 3. `biometricsessions` Collection ([`server/models/BiometricSession.js`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/server/models/BiometricSession.js))
- `session_id` (String, required, unique): UUID identifying the biometric session.
- `challenge` (Subdocument): `challenge_id` (String), `type` (String, default: `'movement'`), `target_coords` (`{x: Number, y: Number}`), `voice_phrase` (String), `expires_at` (Date), `created_at` (Date).
- `results` (Subdocument):
  - `face`: `movement_score`, `movement_passed`, `blink_count`, `pose_delta`, `spoof_risk`, `media_url`, `landmarks` (Array), `processed_at`.
  - `voice`: `phrase_match`, `phrase_score`, `voice_spoof_risk`, `transcription`, `media_url`, `processed_at`.
  - `combined_biometric_score` (Number), `flags` ([String]), `status` (`'PENDING' \| 'COMPLETED' \| 'FAILED'`).
- `metadata` (Subdocument): `ip_address` (String), `user_agent` (String).
- `timestamps`: `createdAt`, `updatedAt`.

#### 4. `biometricattempts` Collection ([`server/models/BiometricAttempt.js`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/server/models/BiometricAttempt.js))
- `session_id` (String, required): Foreign session UUID.
- `challenge_id` (String, required): Challenge UUID.
- `movement_score` (Number), `spoof_score` (Number), `verified_frame_urls` ([String]), `temporary_video_url` (String).
- `result` (String, enum: `['SUCCESS', 'RETRY', 'FAILED']`, required).
- `reason` (String), `timestamp` (Date).

### 6.2 Entity-Relationship Diagram

```mermaid
erDiagram
    USER ||--o| KYC : "owns / verifies"
    USER ||--o{ BIOMETRIC_SESSION : "initiates (via session_id / user_id)"
    BIOMETRIC_SESSION ||--o{ BIOMETRIC_ATTEMPT : "records"

    USER {
        ObjectId _id PK
        string name "PII"
        string email UK "PII"
        string password "Hashed"
        date dateOfBirth "PII"
        string nationalIdNumber "PII"
        string aadhaarUrl "PII"
        string panUrl "PII"
        string kycStatus
        number verificationStep
        object botDetectionResult
        date createdAt
        date updatedAt
    }

    KYC {
        ObjectId _id PK
        ObjectId user FK
        object aadhaar "PII"
        object aadhaarForgeryDetection
        object pan "PII"
        object faceMatch
        object AadharPanMatch
        object profileMatch
        object livenessCheck
        object voiceCheck
        string status
        date createdAt
        date updatedAt
    }

    BIOMETRIC_SESSION {
        ObjectId _id PK
        string session_id UK
        object challenge
        object results
        object metadata
        date createdAt
        date updatedAt
    }

    BIOMETRIC_ATTEMPT {
        ObjectId _id PK
        string session_id FK
        string challenge_id
        number movement_score
        number spoof_score
        array verified_frame_urls
        string result
        string reason
        date timestamp
    }
```

---

## 7. AI/ML Components

### 7.1 Document Authenticity Engine (MobileNetV3 Small ONNX)
- **Purpose**: Classifies whether an uploaded document image is an authentic identity card or a synthetic/tampered forgery.
- **Model Architecture**: MobileNetV3-Small backbone pre-trained on ImageNet (`MobileNet_V3_Small_Weights.DEFAULT`), connected to a custom classifier head:
  - `Linear(576 -> 1024) -> Hardswish() -> Dropout(0.2) -> Linear(1024 -> 2)` (`REAL` vs `SYNTHETIC`).
- **Input & Preprocessing**: 3-channel RGB image resized to 224x224. Normalized using ImageNet mean `[0.485, 0.456, 0.406]` and standard deviation `[0.229, 0.224, 0.225]`. Transposed to `[1, 3, 224, 224]` float32 tensor.
- **Inference Entry Point**: `AuthenticityInferencer.predict(image)` in [`services/document-ai/authenticity/inference.py`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/services/document-ai/authenticity/inference.py) via ONNX Runtime `CPUExecutionProvider` (model file: [`services/document-ai/authenticity/weights/best_model.onnx`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/services/document-ai/authenticity/weights/best_model.onnx)).
- **Training Artifacts Verified in Repository**:
  - [`services/document-ai/authenticity/train.py`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/services/document-ai/authenticity/train.py): Two-phase transfer learning script. Phase 1 (5 epochs): backbone frozen, train head (`lr=1e-4`). Phase 2 (20 epochs): top 25% of backbone unfrozen (`lr=1e-5`).
  - [`services/document-ai/authenticity/weights/training_history.json`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/services/document-ai/authenticity/weights/training_history.json): Recorded training metrics across 25 epochs. Peak Phase 2 recorded metrics: Train Loss: 0.0163, Train Acc: 99.3%, Val Loss: 0.0022, Val Acc: 100.0%.

### 7.2 Semantic Layout Detection (YOLOv8n / Heuristics)
- **Purpose**: Detects semantic regions of interest (ROIs) on identity cards: `photo`, `name`, `dob`, `gender`, `aadhaar_number`, `pan_number`, etc.
- **Framework & Source**: Ultralytics YOLOv8n.
- **Verified Repository Status**:
  - The repository contains only stock COCO weights (`yolov8n.pt`).
  - Custom weights `weights/best.pt` do **not** exist in the repository.
  - When custom weights are missing, [`services/document-ai/detector/layout.py`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/services/document-ai/detector/layout.py) falls back to `_detect_heuristically()`, generating a static photo bounding box (`[0.08*w, 0.18*h, 0.40*w, 0.65*h]`). Actual field extraction relies on regex parsing from full-image OCR.

### 7.3 OCR Engine (PaddleOCR & EasyOCR Dual-Pass)
- **Purpose**: Extracts raw text lines from cropped ROIs and the full card image.
- **Framework & Logic**:
  - Dual-pass pipeline implemented in [`services/document-ai/ocr/engine.py`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/services/document-ai/ocr/engine.py).
  - Pass 1: English-only pass for structural identifiers (PAN numbers, 12-digit UIDs, dates).
  - Pass 2: Multilingual pass (Hindi + English) capturing regional Devanagari script.
  - Runtime Fallback: If PaddlePaddle version starts with `3.x`, oneDNN CPU incompatibility is detected and the engine automatically falls back to EasyOCR.
  - Image downscaled to maximum dimension 1000px to ensure CPU inference speeds (< 2000ms).

### 7.4 Facial Embeddings & Verification (ArcFace / DeepFace)
- **Purpose**: Extracts facial vector representations from cropped document identity photos and compares them across identity cards.
- **Implementation**: [`services/document-ai/face/pipeline.py`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/services/document-ai/face/pipeline.py).
- **Model**: ArcFace (512-dimensional vector) executed via `deepface.DeepFace.represent(model_name="ArcFace")` with fallback to VGG-Face.
- **Mock Mode**: If DeepFace is not installed or fails at runtime, the code generates a pseudo-random unit vector seeded on image bytes. **Limitation**: Two different photos in mock mode produce orthogonal random vectors, causing face matching to consistently fail.

### 7.5 Behavioral Bot Detection (XGBoost)
- **Purpose**: Scores user interaction dynamics to flag non-human, headless, or automated submission patterns.
- **Model Artifacts**: [`services/bot-detection/backend/artifacts/xgb_model.pkl`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/services/bot-detection/backend/artifacts/xgb_model.pkl), [`scaler_pipeline.pkl`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/services/bot-detection/backend/artifacts/scaler_pipeline.pkl), [`selected_features.json`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/services/bot-detection/backend/artifacts/selected_features.json).
- **Features (Extracted via `feature_builder.py`)**:
  - Mouse dynamics: path length, speed, acceleration, straightness ratio, direction change rate, click counts.
  - Web log metrics: request count, unique URLs, repeat URL ratio, request interval standard deviation.
- **Output**: Binary classification (`human` vs `bot`) with probability confidence.

### 7.6 Biometric Head Pose & Audio Liveness
- **Purpose**: Validates physical presence and detects presentation attacks during challenge-response onboarding.
- **Vision Pipeline**: MediaPipe `FaceLandmarker` tracking 468 3D landmarks. Computes Eye Aspect Ratio (EAR) variance and nose depth variance across sampled video frames.
  - **Verified Repository Status**: Model asset `face_landmarker.task` is **missing** from `biometric_cv/`, causing `FACE_MESH_AVAILABLE` to evaluate to `False` and triggering `is_spoof: True` on live videos.
- **Audio Pipeline**: Google Speech Recognition API (`sr.Recognizer().recognize_google`) validates spoken text against challenge passphrases. Librosa computes spectral bandwidth (> 1200 Hz indicates natural acoustic capture; lower indicates phone speaker playback), silence ratio, and MFCC dynamic range.

---

## 8. Infrastructure and Local Setup

### 8.1 Prerequisites
- **Node.js**: v18.0.0 or higher, with `npm`
- **Python**: v3.10.x recommended
- **MongoDB**: Local MongoDB instance (`mongodb://localhost:27017/deepkyc`) or MongoDB Atlas cluster
- **Cloudinary Account**: Cloud name, API key, and API secret for media storage

### 8.2 Environment Variable Reference Table

| Variable Name | Purpose | Required / Optional | Consuming File / Module |
| :--- | :--- | :--- | :--- |
| `PORT` | Express API Gateway listen port (defaults to 5000) | Optional | [`server/server.js`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/server/server.js) |
| `MONGO_URI` / `MONGODB_URI` | MongoDB connection URI | **Required** | [`server/config/db.js`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/server/config/db.js) |
| `JWT_SECRET` | Secret key for signing and verifying JWT tokens | **Required** | [`server/middleware/authMiddleware.js`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/server/middleware/authMiddleware.js), [`server/utils/generateToken.js`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/server/utils/generateToken.js) |
| `NODE_ENV` | Application environment (`development` vs `production`) | Optional | [`server/server.js`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/server/server.js), `generateToken.js` |
| `FRONTEND_URL` | Allowed origin for CORS headers (defaults to `http://localhost:5173`) | Optional | [`server/server.js`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/server/server.js) |
| `CLOUDINARY_CLOUD_NAME` | Cloudinary account name | **Required** | [`server/config/cloudinary.js`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/server/config/cloudinary.js), `services/document-ai/app/config/settings.py` |
| `CLOUDINARY_API_KEY` | Cloudinary API access key | **Required** | [`server/config/cloudinary.js`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/server/config/cloudinary.js), `services/document-ai/app/config/settings.py` |
| `CLOUDINARY_API_SECRET` | Cloudinary API secret | **Required** | [`server/config/cloudinary.js`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/server/config/cloudinary.js), `services/document-ai/app/config/settings.py` |
| `OCR_SERVICE_URL` / `PYTHON_SERVICE_URL` | Base URL for Document AI microservice (defaults to `http://127.0.0.1:8000`) | Optional | [`server/services/fastapiService.js`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/server/services/fastapiService.js) |
| `BOT_DETECTION_URL` | Base URL for Bot Detection service (defaults to `http://127.0.0.1:5001`) | Optional | [`server/controllers/botController.js`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/server/controllers/botController.js) |
| `BIOMETRIC_PYTHON_URL` | Base URL for Biometric CV service (defaults to `http://localhost:8000`) | Optional | [`server/services/biometricService.js`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/server/services/biometricService.js) |
| `DOC_PREPROCESS_URL` | URL for legacy doc preprocessing service (defaults to `http://127.0.0.1:8001`) | Optional | [`server/services/fastapiService.js`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/server/services/fastapiService.js) |
| `FACE_VERIFICATION_URL` | URL for legacy face verification service (defaults to `http://127.0.0.1:8002`) | Optional | [`server/services/fastapiService.js`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/server/services/fastapiService.js) |
| `VITE_API_URL` | API Gateway base URL for frontend builds | Optional | [`client/src/store/authStore.js`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/client/src/store/authStore.js), `KYCPage.jsx` |

### 8.3 Manual Installation & Startup Steps

#### Service 1: Express API Gateway (:5000)
```powershell
cd server
npm install
npm run dev
```

#### Service 2: React Frontend (:5173)
```powershell
cd client
npm install
npm run dev
```

#### Service 3: Document AI Service (:8000)
```powershell
cd services/document-ai
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

#### Service 4: Bot Detection Service (:5001)
```powershell
cd services/bot-detection/backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

#### Service 5: Biometric CV & Audio Service (:8080)
*Note: Configured on port 8080 to prevent collision with Document AI (:8000).*
```powershell
cd services/biometric-cv
python -m venv .venv
.venv\Scripts\activate
pip install fastapi uvicorn opencv-python mediapipe librosa SpeechRecognition pydantic requests
uvicorn app:app --host 0.0.0.0 --port 8080
```

### 8.4 Docker Containers
Individual Dockerfiles are present for:
- `services/document-ai/Dockerfile` (Port 8000)
- `services/bot-detection/backend/Dockerfile` (Port 5001)
- `services/ocr/Dockerfile` (Port 8000)

**Not verified from repository**: No Dockerfile exists for `server/`, `client/`, or `biometric_cv/`. No root `docker-compose.yml` file is provided.

---

## 9. Security and Privacy

### 9.1 Authentication & Authorization
- **Mechanism**: JSON Web Tokens (JWT) stored in HTTP-only cookies (`res.cookie('jwt', token)`).
- **Weaknesses Verified**:
  - `authMiddleware.protect` extracts tokens **only** from `req.cookies.jwt`. It does not support `Authorization: Bearer <token>` headers, breaking standard API clients and mobile integrations.
  - Secret key is loaded as `process.env.JWT_SECRET`, but in `server/.env` it is hardcoded to a default value (`supersecretjwttokencode_change_in_prod`).
  - Route Authorization: Role-based access control (RBAC) is non-existent. Any authenticated user can access any endpoint.
  - Unprotected Endpoints:
    - `server/routes/botRoutes.js`: `router.post('/analyze', analyzeBehavior)` has authentication commented out.
    - `server/routes/biometricRoutes.js`: `// router.use(protect)` has authentication commented out.
    - `server/routes/kycRoutes.js`: `router.get('/analysis', getKycAnalysis)` is completely missing the `protect` middleware.

### 9.2 Upload Validation & File Handling
- Multer disk storage in `server/config/cloudinary.js` writes files to `./uploads/` with timestamp prefixes.
- File filter checks `file.mimetype.startsWith('image/') || file.mimetype === 'application/pdf'`, but does not validate magic numbers or file headers.
- Path Traversal & Temp File Risks:
  - In `server/controllers/kycController.js`, temporary Aadhaar files are created as `./temp_aadhaar_${user._id}.jpg`. Unlinking in `finally` blocks is prone to leaks if unexpected exceptions occur prior to assignment.

### 9.3 Personally Identifiable Information (PII) & Privacy
- **Extracted PII**: Full Name, Date of Birth, Gender, 12-digit Aadhaar UID, 10-character PAN number, Residential Address, Father's Name, Facial Biometrics, and Voice Transcripts.
- **Storage**: PII is stored unencrypted in MongoDB documents (`User` and `Kyc` collections).
- **Logging**: Unmasked PII is logged in plaintext to stdout across services:
  - `console.log('[KYC] Aadhaar OCR Complete:', JSON.stringify(data.data))` prints full names, dates of birth, and UIDs.
  - `console.log('--- Cross Check Debug ---')` prints raw names and numbers.
- **Compliance Gaps**: No data masking (Aadhaar masking rules under Indian UIDAI regulations mandate masking the first 8 digits), no retention TTLs, and no encryption-at-rest at the application layer.

### 9.4 Hardcoded Secrets & Repository Hygiene
- **Critical Finding**: `server/.env` is tracked in git and contains active plaintext credentials:
  - MongoDB Atlas connection string with embedded username and password.
  - Cloudinary credentials (`CLOUDINARY_API_KEY`, `CLOUDINARY_API_SECRET`, `CLOUDINARY_URL`).
  - Weak `JWT_SECRET`.

---

## 10. Testing and Observability

### 10.1 Automated Testing Status
- **Unit Tests**: 0 tests found in the entire repository.
- **Integration Tests**: 0 tests found.
- **End-to-End Tests**: 0 tests found.
- **Test Scripts**:
  - `server/package.json`: `"test": "echo \"Error: no test specified\" && exit 1"`
  - Root `package.json`: `"test": "echo \"Error: no test specified\" && exit 1"`
  - `client/package.json`: No test script defined.
- **Ad-Hoc Manual Scripts**:
  - [`test_bot_detection.py`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/test_bot_detection.py): HTTP POST to Render deployment URL.
  - [`test_doc_preprocessing.py`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/test_doc_preprocessing.py): Uploads hardcoded Windows path file to Render deployment URL.
  - [`test_pan_ocr.py`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/test_pan_ocr.py): HTTP POST to Render deployment URL.
  - [`test-live-endpoints.ps1`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/test-live-endpoints.ps1): PowerShell script querying remote Render endpoints.
  - [`services/document-ai/test_and_save_outputs.py`](file:///d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/services/document-ai/test_and_save_outputs.py): Runs local sample processing.

### 10.2 Logging and Observability
- Logging across services uses unformatted `console.log()` and Python `print()` statements.
- `biometricController.js` and `biometricRoutes.js` append unstructured logs to local files (`biometric_debug.log`, `biometric_debug_routes.log`) synchronously using `fs.appendFileSync()`, presenting I/O blocking bottlenecks.
- **Metrics, Tracing & APM**: **Not verified from repository**. No Prometheus, OpenTelemetry, Datadog, or health probes exist beyond basic `/health` endpoints.

---

## 11. Known Limitations & Technical Debt

1. **Port Collisions**:
   - Both `services/document-ai/app/main.py` and `biometric_cv/app.py` specify port 8000 as default in code.
   - `services/ocr/app/main.py` also runs on port 8000.
2. **Missing Directories & Broken Paths**:
   - `start-all.ps1` line 48 references `services\biometric\python-microservice`, which does not exist (`biometric_cv/` is the actual location).
   - `.github/workflows/deploy-hf.yml` attempts to rsync `services/biometric/python-microservice/`, which fails.
   - Root `package.json` specifies `"main": "src/orchestrator.js"`, but `src/orchestrator.js` does not exist.
   - MediaPipe model asset `biometric_cv/face_landmarker.task` is missing.
   - Custom YOLO layout weights `best.pt` are missing.
3. **Empty Stub Files**:
   - `orchestration/retry_logic.py`, `service_router.py`, `timeout_control.py` are empty (0 bytes).
   - `shared/audit.py`, `shared/timers.py` are empty (0 bytes).
4. **Hardcoded Fallback Mock Data**:
   - `document.py` legacy routes return hardcoded identity data (`"Rahul Sharma"`, `"4521 8932 7120"`, `"ABCDE1234F"`) if OCR extraction fails.
   - `KYCPage.jsx` catches API errors and substitutes hardcoded dummy identity and consensus data.
   - `useBotDetection.js` overrides bot classifications if mouse distance exceeds 2000px.
   - `face/pipeline.py` returns random vectors when DeepFace is unavailable.
5. **No Message Queue / Single Points of Failure**:
   - Microservices are called synchronously via HTTP without retry policies, circuit breakers, or dead-letter queues.

---

## 12. Contributor Guide

### 12.1 Adding a New API Route (Express Gateway)
1. Define controller logic in `server/controllers/<domain>Controller.js`.
2. Register the route in `server/routes/<domain>Routes.js` and apply `protect` middleware from `server/middleware/authMiddleware.js`.
3. Mount the router in `server/server.js` using `app.use('/api/<domain>', <domain>Routes)`.
4. Update frontend API callers in `client/src/store/` or page components.

### 12.2 Adding a New Document Verification Step (Document AI)
1. Add preprocessing or validation logic in `services/document-ai/` under the appropriate domain directory (`preprocessing/`, `validation/`, etc.).
2. Update the Pydantic schema in `services/document-ai/app/schemas/document.py` if adding fields to `DocumentIntelligenceReport`.
3. Integrate the step into `process_document()` in `services/document-ai/app/routers/document.py`.
4. Ensure blocking CPU-heavy operations run via `asyncio.to_thread()`.

### 12.3 Code Organization Conventions
- **ES Modules**: Backend uses ECMAScript modules (`"type": "module"` in `package.json`, using `import`/`export`).
- **Python Formatting**: Microservices use standard lowercase snake_case for modules (`app.py`, `inference_engine.py`) and PascalCase for classes (`RealTimeInferenceEngine`, `FieldValidator`).

---

## 13. Appendix

### 13.1 Production Dependency Summary

#### Express Server (`server/package.json`)
- `express` (^5.2.1): Core web application framework
- `mongoose` (^9.1.5): MongoDB object data modeling
- `axios` (^1.13.4): HTTP client for microservice calls
- `jsonwebtoken` (^9.0.3): JWT generation and verification
- `bcryptjs` (^3.0.3): Password hashing
- `cloudinary` (^2.9.0): Cloud image management
- `multer` (^2.0.2): Multipart form-data handling
- `cookie-parser` (^1.4.7): Cookie parsing middleware
- `cors` (^2.8.6): Cross-origin resource sharing

#### React Client (`client/package.json`)
- `react` (^19.2.0), `react-dom` (^19.2.0): Core UI library
- `vite` (^7.2.4): Development server and bundler
- `tailwindcss` (^4.1.18): Utility-first CSS styling
- `zustand` (^5.0.10): Lightweight state management
- `axios` (^1.13.4): HTTP request client
- `lucide-react` (^0.563.0): UI icon set

#### Document AI (`services/document-ai/requirements.txt`)
- `fastapi`, `uvicorn`, `pydantic`: API framework and validation
- `torch`, `torchvision`, `onnxruntime`: Deep learning inference
- `opencv-python<5`, `PyMuPDF`, `pillow`: Computer vision and PDF rendering
- `easyocr`, `paddlepaddle`, `paddleocr`: OCR engines
- `deepface`: Face recognition and embeddings
- `albumentations`: Image augmentations

#### Bot Detection (`services/bot-detection/backend/requirements.txt`)
- `flask`, `flask-cors`: Web API framework
- `xgboost`: Gradient boosted decision trees classifier
- `scikit-learn`, `joblib`, `pandas`, `numpy`: Preprocessing and scaling pipelines

### 13.2 Glossary
- **Aadhaar**: 12-digit unique identity number issued by UIDAI (India).
- **PAN**: Permanent Account Number; 10-character alphanumeric identity issued by the Indian Income Tax Department.
- **EAR**: Eye Aspect Ratio; geometric ratio of eyelid distances used to detect blinking.
- **NDJSON**: Newline Delimited JSON; streaming data format where each line is a valid JSON object.
- **ArcFace**: Additive Angular Margin Loss deep face recognition model producing 512-D embeddings.
- **ASR**: Automated Speech Recognition; transcription of spoken audio to text.
