# 🏦 DeepKYC — Real-Time Synthetic Identity & KYC Fraud Defense for Banking

**DeepKYC** is a multi-layered digital onboarding and identity intelligence platform engineered for banks, NBFCs, and fintech institutions to stop **synthetic identity fraud, forged identity documents, presentation attacks, and automated onboarding bots** in real time.

By uniting **Document Computer Vision & Forgery Forensics (`MobileNetV3 ONNX` + `PaddleOCR/EasyOCR` + `ArcFace`)**, **Behavioral Bot Telemetry (`XGBoost`)**, and **Active Video & Voice Liveness (`MediaPipe` + `Librosa` + `ASR`)** behind a unified **Node.js/Express API Gateway**, DeepKYC delivers fast, auditable onboarding verdicts (`TRUSTED` / `SUSPICIOUS`) optimized to run cost-effectively on **standard CPU infrastructure**.

---

## 🎥 Live Platform Demo

[![Watch DeepKYC Demo](https://img.shields.io/badge/▶%20Watch%20Live%20Demo-End--to--End%20KYC%20Walkthrough-0A66C2?style=for-the-badge&logo=google-drive&logoColor=white)](https://drive.google.com/file/d/1ccu-sW_kvckLr4rkkOFz1g5NRqTXwX4j/view)

> **Direct Video Link:** [Watch End-to-End DeepKYC Demo on Google Drive](https://drive.google.com/file/d/1ccu-sW_kvckLr4rkkOFz1g5NRqTXwX4j/view)

---

## 🎯 Banking & Compliance Value Proposition

- **Zero-Touch Digital Onboarding with Fraud Defense:** Automates Aadhaar & PAN extraction, cross-document validation, and biometric checks while streaming live verification progress to the applicant over NDJSON.
- **Multi-Factor Identity Binding:** Prevents synthetic identity fabrication by verifying consistency across **four independent trust pillars**—signup identity, OCR-extracted government ID fields, 512-D facial embeddings, and active human liveness.
- **CPU-First Cost Efficiency:** Engineered around ONNX Runtime (`~3–20 ms` document authenticity inference), lightweight Haar/MediaPipe landmarking, and quantized/optimized pipelines to keep cloud inference costs low without requiring GPUs.
- **Complete Audit Trail:** Every verification attempt, biometric session, challenge token, and document consensus decision is persisted in MongoDB with structured telemetry logs.

---

## 🏗️ System Architecture

DeepKYC uses a **Polyglot Microservice Architecture**: a central **Node.js/Express Gateway** manages JWT authentication, media persistence (Cloudinary), database state (MongoDB), and parallel orchestration across **three specialized Python AI microservices**.

```mermaid
graph TD
    Applicant((Bank Applicant SPA)) <-->|REST + NDJSON Stream| Frontend[React 19 / Vite Portal :5173]
    Frontend <-->|JWT Cookies + HTTPS| Gateway[Node.js / Express API Gateway :5000]

    subgraph "Persistence & Media Vault"
        Gateway <-->|Mongoose ODM| MongoDB[(MongoDB Atlas)]
        Gateway <-->|Encrypted Media Upload| Cloudinary((Cloudinary Storage))
    end

    subgraph "Python AI Verification Services"
        Gateway <-->|HTTP POST :8000| DocAI[Document AI Microservice]
        Gateway <-->|HTTP POST :5001| BotDet[XGBoost Bot Detection Service]
        Gateway <-->|HTTP POST :8080| Biometric[Biometric Liveness Service]
    end

    subgraph "Document AI Concurrent Pipeline"
        DocAI --> Preproc[PyMuPDF + OpenCV 4-Point Warp]
        Preproc --> Quality[OpenCV Quality Metrics]
        Preproc --> Auth[MobileNetV3 ONNX Forgery Engine]
        Preproc --> Layout[YOLOv8n / Heuristic Layout Parser]
        Quality & Auth & Layout --> OCR[Dual-Pass English + Hindi OCR]
        OCR --> Validator[Regex & Field Normalizer]
        OCR --> Face[Haar Crop + DeepFace ArcFace 512-D]
    end
```

---

## 🧩 Microservices Matrix

| Service | Port | Tech Stack | Banking & Security Role |
| :--- | :---: | :--- | :--- |
| **Frontend Portal** | `5173` | React 19, Vite, Tailwind CSS v4, Zustand | Guided multi-step onboarding UI, live mouse/click telemetry capture, WebM/WAV biometric capture, and NDJSON progress streaming. |
| **API Gateway** | `5000` | Node.js, Express 5, Mongoose, Multer, JWT | Auth guards, session state, Cloudinary media ingestion, cross-document & ArcFace cosine matching, and consensus scoring. |
| **Document AI** | `8000` | FastAPI, PyTorch, ONNX Runtime, OpenCV, PyMuPDF, PaddleOCR, EasyOCR, DeepFace | PDF rendering, perspective correction, parallel quality/layout/forgery checks, multilingual OCR (`en`/`hi` + 19 languages), and 512-D ArcFace embeddings. |
| **Bot Detection** | `5001` | Python, Flask, XGBoost, Scikit-learn | Real-time behavioral classification (`human`, `moderate_bot`, `advanced_bot`) from cursor kinematics and request telemetry. |
| **Biometric Liveness** | `8080` | FastAPI, MediaPipe FaceLandmarker, Librosa, SpeechRecognition | Randomized coordinate head-tracking, Eye Aspect Ratio (EAR) & 3D Z-depth liveness checks, MD5 replay blocking, and spoken passphrase DSP + ASR verification. |

---

## 🔄 End-to-End 4-Stage Onboarding & Verification Pipeline

```
[1. Telemetry & Bot Check] ➔ [2. Document AI & Face Match] ➔ [3. Active Video & Voice Liveness] ➔ [4. Consensus Verdict]
```

### Stage 1: Behavioral Bot Defense
- **Continuous Capture (`useBotDetection.js`):** Tracks applicant cursor path length and click interactions during onboarding intake.
- **XGBoost Classifier:** Trained on behavioral mouse-trajectory and HTTP session telemetry from the [M4D Web Bot Detection Dataset](https://m4d.iti.gr/web-bot-detection-dataset/) across 8 scaled features (`mouse_path_length`, `mouse_total_clicks`, `log_total_requests`, `log_unique_url_count`, `log_repeat_url_ratio`, `log_std_request_interval`, `log_html_ratio`, `log_image_ratio`) to classify applicants as `human`, `moderate_bot`, or `advanced_bot`.

### Stage 2: Intelligent Document Forensics & Cross-Matching
- **Preprocessing & Quality:** Converts uploaded PDFs via PyMuPDF (`150 DPI`), applies Canny + 4-point perspective warping, and computes brightness, Laplacian blur, and contrast scores.
- **Parallel Inspection (`asyncio.to_thread` + `asyncio.gather`):** Runs image quality assessment, **MobileNetV3-Small ONNX** authenticity scoring (`REAL` vs `SYNTHETIC`), and layout region detection concurrently.
- **Multilingual Dual-Pass OCR:** Executes an English pass (for PAN numbers, Aadhaar UIDs, and dates) followed by a regional-language pass (Hindi/Devanagari and 19 additional scripts) with PaddleOCR + EasyOCR fallback and field format validation.
- **Cross-Document Biometric & Identity Binding:** Extracts 512-D **ArcFace** facial embeddings from both Aadhaar and PAN cards and validates cosine distance (`<= 0.68`) alongside normalized Name/DOB consistency against the applicant's submitted profile.

### Stage 3: Active Multi-Modal Liveness (Challenge-Response)
- **Randomized Video Challenge:** Issues a per-session random coordinate target (`5-minute` TTL). MediaPipe `FaceLandmarker` extracts 3D facial landmarks across 10 evenly sampled frames to verify:
  - **Active Compliance:** Nose-tip movement tracks to the randomized target (with webcam mirror tolerance, distance `< 0.2`).
  - **Anti-Spoof Dynamics:** Eye Aspect Ratio (EAR) micro-movement variance and 3D nose Z-depth variance distinguish a live 3D face from static photos or screens.
- **Voice Challenge Verification:** Issues a randomized passphrase. In a non-blocking threadpool, Python verifies:
  - **Replay Prevention:** MD5 audio hash deduplication.
  - **Speech Timing & Content:** Librosa RMS speech-onset reaction window (`0.1s–3.0s`) and Google Speech Recognition with Levenshtein fuzzy matching.
  - **Acoustic Spoof Heuristics:** MFCC variance, natural silence ratio, and spectral bandwidth (`> 1200 Hz` playback detection) fused via weighted scoring (`> 0.55` pass threshold).

### Stage 4: Final Consensus Verdict
Combines document authenticity (`REAL`), ArcFace biometric face matching (`<= 0.68` distance), applicant profile consistency, and human behavioral verification (`human`) into a unified **`TRUSTED`** or **`SUSPICIOUS`** onboarding decision.

---

## 🔬 Document Authenticity Engine: Training & Benchmarks

To deliver real-time CPU document forensics without GPU overhead, the forgery detector uses a custom two-phase transfer learning pipeline ([`services/document-ai/authenticity/`](services/document-ai/authenticity/)):

### 1. Architecture
- **Backbone:** `MobileNetV3-Small` initialized with ImageNet weights (`MobileNet_V3_Small_Weights.DEFAULT`).
- **Custom Classification Head:**
  ```python
  nn.Sequential(
      nn.Linear(in_features=576, out_features=1024),
      nn.Hardswish(),
      nn.Dropout(p=0.2, inplace=True),
      nn.Linear(in_features=1024, out_features=2) # [REAL, SYNTHETIC]
  )
  ```

### 2. Leak-Free Dataset & Camera-Realistic Augmentations
- **Dataset (`3,646` images):** `2,646` genuine document images (`239` unique source prefixes from [Roboflow Aadhaar Card Entity Detection v1](https://universe.roboflow.com/jizo/aadhar-card-entity-detection/dataset/1), `CC BY 4.0`) paired with `1,000` synthetic/tampered Aadhaar images (`105` unique card IDs spanning blur, contrast, hue/saturation, downscale, and upscale manipulations). Raw datasets are excluded from Git via `.gitignore` and contain no real customer PII.
- **Zero-Leakage Group Splitting (`GroupShuffleSplit`):** Partitioned strictly by base card ID (`2,877` train / `381` validation / `388` held-out test) so variants of the same card never cross splits.
- **Albumentations Pipeline:** `RandomResizedCrop(224×224, scale=(0.65, 1.0))` to eliminate aspect-ratio shortcuts, plus `ImageCompression(quality_range=(45, 100))`, `MotionBlur`, `GaussianBlur`, `GaussNoise`, `Perspective`, `ColorJitter`, `CLAHE`, `RandomGamma`, and `RandomShadow`. Flips and 90° rotations are excluded to preserve document orientation.

### 3. Two-Phase Transfer Learning & Regularization
- **Loss Function:** Balanced `CrossEntropyLoss` (`weights=[0.6909, 1.8094]`) with `label_smoothing=0.05` to address class imbalance and calibrate confidence.
- **Phase 1 (Classifier Warmup — 5 Epochs):** Backbone frozen; custom head trained with `AdamW(lr=1e-4, weight_decay=1e-4)` and `CosineAnnealingLR`. Best checkpoint saved at Epoch 2 (`Val Acc: 88.19%`, `Val Loss: 0.3521`).
- **Phase 2 (Top-25% Fine-Tuning):** Top 25% of parameters unfrozen at `lr=1e-5` with `EarlyStopping(patience=5)` preserving the pre-overfitting Phase 1 best weights.

### 4. Verified Evaluation Benchmarks (Held-Out Unseen Test Split — 388 Samples)
| Metric | Score | Notes |
| :--- | :---: | :--- |
| **Test Accuracy** | **97.94%** | Evaluated on `278` REAL + `110` SYNTHETIC unseen card IDs |
| **Fraud Recall (Sensitivity)** | **100.00%** | `0` synthetic/tampered cards missed (`0` False Negatives) |
| **Precision** | **93.22%** | `8` genuine edge-case cards flagged for review (`2.88%` FPR) |
| **F1 Score** | **96.49%** | Balanced harmonic score |
| **ROC-AUC** | **1.0000** | Complete class ranking separability |
| **ONNX Model Size & Speed** | **6.11 MB / ~3–20 ms** | CPU-only `ONNXRuntime` inference (`best_model.onnx`) |

> Confusion Matrix (`[[270, 8], [0, 110]]`) and full metrics are persisted in [`evaluation_metrics.json`](services/document-ai/authenticity/weights/evaluation_metrics.json) and [`confusion_matrix.png`](services/document-ai/authenticity/weights/confusion_matrix.png).

---

## 📁 Repository Structure

```text
Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/
├── client/                                  # React 19 Onboarding Portal (Vite, Tailwind v4, Zustand)
│   └── src/
│       ├── components/biometric/            # FaceLiveness.jsx, VoiceVerification.jsx
│       ├── hooks/useBotDetection.js         # Live mouse/click kinematic telemetry hook
│       └── pages/KYCPage.jsx                # 4-stage KYC flow & NDJSON stream consumer
├── server/                                  # Express API Gateway & Orchestrator (Port 5000)
│   ├── config/                              # MongoDB Atlas & Cloudinary/Multer setup
│   ├── controllers/                         # auth, kyc, biometric, and bot controllers
│   ├── middleware/authMiddleware.js         # JWT cookie + Bearer token guard
│   ├── models/                              # User, Kyc, BiometricSession, BiometricAttempt
│   ├── routes/                              # REST API routes
│   └── services/                            # fastapiService, biometricService, movementValidator
├── services/
│   ├── document-ai/                         # Document AI & Forgery Microservice (Port 8000)
│   │   ├── app/                             # FastAPI router, schemas, and startup pre-warming
│   │   ├── authenticity/                    # MobileNetV3 training, evaluation, ONNX export & inference
│   │   ├── preprocessing/                   # PyMuPDF PDF rendering, 4-pt warp & quality assessment
│   │   ├── detector/                        # Layout detector & heuristic ROI parser
│   │   ├── ocr/                             # Dual-pass PaddleOCR + EasyOCR multilingual engine
│   │   ├── face/                            # Haar crop & DeepFace ArcFace 512-D embeddings
│   │   └── validation/                      # Aadhaar/PAN regex, date & gender normalizers
│   ├── bot-detection/backend/               # XGBoost Behavioral Bot Service (Port 5001)
│   └── biometric-cv/                        # MediaPipe & Audio Liveness Service (Port 8080)
├── start-all.ps1                            # One-click PowerShell launcher for all 5 services
└── stop-all.ps1                             # Clean port terminator for all 5 services
```

---

## 🛠️ Installation & Quick Start

### 1. Prerequisites
- **Node.js** `v18+` & **Python** `3.9+`
- **MongoDB** (Local or MongoDB Atlas URI)
- **Cloudinary Account** (for encrypted document & face crop storage)

### 2. Environment Configuration
Copy [`server/.env.example`](server/.env.example) to `server/.env` and populate your credentials:
```env
PORT=5000
NODE_ENV=development
FRONTEND_URL=http://localhost:5173
MONGO_URI=your_mongodb_connection_uri
JWT_SECRET=your_strong_jwt_secret
CLOUDINARY_CLOUD_NAME=your_cloud_name
CLOUDINARY_API_KEY=your_api_key
CLOUDINARY_API_SECRET=your_api_secret
OCR_SERVICE_URL=http://127.0.0.1:8000
BOT_DETECTION_URL=http://127.0.0.1:5001
BIOMETRIC_PYTHON_URL=http://127.0.0.1:8080
```

### 3. One-Click Launch & Shutdown (Windows PowerShell)
Launch all 5 services simultaneously:
```powershell
powershell -ExecutionPolicy Bypass -File .\start-all.ps1
```
Cleanly terminate all running services across ports `5000`, `5173`, `8000`, `5001`, and `8080`:
```powershell
powershell -ExecutionPolicy Bypass -File .\stop-all.ps1
```

### 4. Manual Service Setup (Optional)
- **API Gateway (`:5000`):** `cd server && npm install && npm run dev`
- **Frontend (`:5173`):** `cd client && npm install && npm run dev`
- **Document AI (`:8000`):** `cd services/document-ai && pip install -r requirements.txt && python -m uvicorn app.main:app --host 0.0.0.0 --port 8000`
- **Bot Detection (`:5001`):** `cd services/bot-detection/backend && pip install -r requirements.txt && python app.py`
- **Biometric CV (`:8080`):** `cd services/biometric-cv && python app.py`

---

## 📊 Core API Endpoints

| Endpoint | Method | Service | Responsibility |
| :--- | :---: | :---: | :--- |
| `/api/kyc/info` | `POST` | Gateway (`5000`) | Captures applicant personal info and behavioral bot score. |
| `/api/kyc/upload` | `POST` | Gateway (`5000`) | Streams NDJSON progress while executing Cloudinary upload, OCR, forgery check, ArcFace matching, and cross-validation. |
| `/api/kyc/analysis` | `GET` | Gateway (`5000`) | Aggregates all layers into final `TRUSTED` / `SUSPICIOUS` KYC verdict. |
| `/api/bot-detection/analyze` | `POST` | Gateway (`5000`) | Proxies cursor telemetry to XGBoost `:5001/predict`. |
| `/api/biometric/challenge/initiate` | `POST` | Gateway (`5000`) | Generates randomized dot-tracking & voice challenge session. |
| `/api/biometric/face/submit` | `POST` | Gateway (`5000`) | Runs MediaPipe 3D liveness & nose-target validation via `:8080/analyze-video`. |
| `/api/biometric/voice/submit` | `POST` | Gateway (`5000`) | Verifies spoken challenge & audio anti-spoof heuristics via `:8080/analyze-audio`. |
| `/api/document/process` | `POST` | Doc AI (`8000`) | Full Layer-1 document intelligence pipeline returning structured `DocumentIntelligenceReport`. |

---

*Built for automated identity assurance and synthetic identity fraud defense in modern digital banking.*
