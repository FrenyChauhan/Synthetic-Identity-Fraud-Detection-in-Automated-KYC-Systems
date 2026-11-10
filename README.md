# 🛡️ DeepKYC: Synthetic Identity & Fraud Detection Platform

DeepKYC is an enterprise-grade, multi-layered identity verification platform engineered to detect synthetic identity fraud, document forgery, deepfakes, presentation attacks, and automated bot activity in real time.

By combining **Behavioral Biometrics (XGBoost)**, **Computer Vision & Document AI (YOLOv8n + PaddleOCR + ArcFace)**, **Deep Learning Document Authenticity Analysis (MobileNetV3 ONNX)**, and **Interactive Biometric Liveness Verification**, DeepKYC produces a multi-factor **Consensus Trust Score** to validate user identity during automated KYC onboarding.

---

## 🏗️ System Architecture

The platform follows a **Modular Microservice Pipeline** architecture. A central **Node.js/Express API Gateway** orchestrates requests between the **React 19 Frontend** and **3 specialized Python AI Microservices**, communicating asynchronously via a unified `KycSessionContext`.

```mermaid
graph TD
    User((User SPA)) <--> Frontend[React 19 / Vite Frontend]
    Frontend <--> Gateway[Node.js / Express API Gateway]
    
    subgraph "Data & Cloud Infrastructure"
        Gateway <--> MongoDB[(MongoDB Atlas)]
        Gateway <--> Cloudinary((Cloudinary Storage))
    end
    
    subgraph "AI Microservices Layer"
        Gateway <-->|Port 8000| DocAI[Document AI Service]
        Gateway <-->|Port 5001| BotDet[XGBoost Bot Detection Service]
        Gateway <-->|Port 8080| Biometric[Biometric Liveness Service]
    end

    subgraph "Document AI Internal Layer 1 Pipeline"
        DocAI --> Intake[Intake & PDF/Image Quality Check]
        Intake --> Preproc[OpenCV Preprocessing & Crop]
        Preproc --> YOLO[YOLOv8n Layout Detector]
        YOLO --> OCR[PaddleOCR Mobile Engine]
        YOLO --> Auth[MobileNetV3 ONNX Authenticity Engine]
        YOLO --> Face[InsightFace / ArcFace 512-D Embeddings]
    end
```

---

## 🧩 Microservices Matrix

| Microservice | Port | Tech Stack | Responsibilities |
| :--- | :--- | :--- | :--- |
| **API Gateway** | `5000` | Node.js, Express, Mongoose | Session lifecycle management, request orchestration, MongoDB & Cloudinary integration. |
| **React Frontend** | `5173` | React 19, Vite, Tailwind CSS v4, Zustand | Responsive glassmorphic UI, real-time behavioral telemetry capture, webcam video capture. |
| **Document AI** | `8000` | FastAPI, PyTorch, ONNXRuntime, YOLOv8n, PaddleOCR, ArcFace, OpenCV | Layer 1 Intake, PDF rendering, OpenCV quality check & preprocessing, semantic field layout detection, structured OCR, document forgery classification, face crop & 512-D embedding extraction. |
| **Bot Detection** | `5001` | Python, XGBoost, Scikit-learn | Real-time analysis of mouse trajectory, speed, acceleration, curve jitter, and typing cadence. |
| **Biometric Liveness** | `8080` | Python, OpenCV, MediaPipe, DeepFace | Head pose tracking, face landmark tracking, CNN anti-spoofing (screen/mask detection), voice ASR challenge matching. |

---

## 🔄 End-to-End Verification Pipeline

The platform transforms raw telemetry and user documents into a **Consensus Trust Verdict** through a 4-stage verification workflow:

```
[Intake & Telemetry] ➔ [Document AI (Layer 1 Intake + Preprocessing + Forgery + OCR)] ➔ [Biometric Liveness] ➔ [Consensus Engine]
```

### Stage 1: Behavioral Biometrics & Bot Detection
- **Telemetry Hook**: Collects granular mouse movement vectors, acceleration, trajectory curvature, click jitter, and typing cadence while the user completes intake forms.
- **Model**: **XGBoost Classifier**.
- **Detection Target**: Automated scripts, headless browser automation (Puppeteer/Selenium), and bot replay attacks.

### Stage 2: Intelligent Document AI & Authenticity Verification (Layer 1 Integration)
- **Document Preprocessing**: OpenCV quality assessment (blur, contrast, brightness), perspective warping, shadow suppression, and PDF-to-image conversion.
- **Layout Detection**: **YOLOv8n** identifies semantic ROIs (`photo`, `name`, `dob`, `gender`, `aadhaar_number`, `address`, `qr_code` for Aadhaar; `name`, `father_name`, `dob`, `pan_number`, `signature`, `photo` for PAN).
- **OCR Engine**: **PaddleOCR Mobile** extracts structured text independently per ROI.
- **Face Extraction**: **InsightFace / ArcFace** crops document photos and extracts 512-dimensional facial embeddings.
- **Authenticity Engine**: **MobileNetV3 Small (ONNX Runtime)** evaluates visual artifacting, pixel tampering, font inconsistency, and print-scan synthetic anomalies in parallel with OCR.

### Stage 3: Biometric Liveness & Challenge-Response
- **Interactive Challenge**: Generates a randomized movement (e.g., look left/right, tilt head) and spoken passphrase challenge.
- **Facial Pose Tracking**: OpenCV and MediaPipe validate 3D head rotation and landmark trajectories.
- **Anti-Spoofing CNN**: Checks for secondary reflections, screen bezel artifacts, printed photo masks, or deepfake injection.
- **Voice Matching**: ASR validates that the spoken audio matches the dynamic challenge text.

### Stage 4: Final Consensus Trust Engine
Aggregates weighted scores from all sub-systems into a unified **Fraud Probability & Trust Verdict**:
- `TRUSTED`: High confidence across document authenticity, OCR regex match, liveness, and human behavioral telemetry.
- `SUSPICIOUS`: Flagged for manual audit due to low authenticity confidence, field mismatch, or suspicious bot metrics.

---

## 🔬 Document Authenticity Engine: Training & Implementation

To ensure real-time CPU performance (< 100 ms per document), the document forgery engine was trained using a custom lightweight transfer learning pipeline.

### 1. Model Architecture
- **Backbone**: MobileNetV3 Small initialized with ImageNet pre-trained weights (`MobileNet_V3_Small_Weights.DEFAULT`).
- **Custom Classifier Head**:
  ```python
  nn.Sequential(
      nn.Linear(in_features=576, out_features=1024),
      nn.Hardswish(),
      nn.Dropout(p=0.2, inplace=True),
      nn.Linear(in_features=1024, out_features=2) # [REAL, SYNTHETIC]
  )
  ```

### 2. Dataset & Data Augmentations
- **Dataset Structure**: Real documents (`dataset/real/train`, `valid`, `test`) paired with tampered/synthetic documents (`dataset/custom-generated`).
- **Albumentations Augmentations**:
  - `RandomBrightnessContrast(p=0.5)` & `CLAHE(p=0.2)`
  - `Perspective(scale=(0.05, 0.1), p=0.3)`
  - `MotionBlur(blur_limit=5, p=0.2)` & `GaussianBlur(blur_limit=(3, 7), p=0.2)`
  - `ImageCompression(quality_lower=50, quality_upper=100, p=0.3)`
  - `GaussNoise(var_limit=(10.0, 50.0), p=0.2)` & `RandomGamma`, `RandomShadow`
  - *Note*: Flips and rotations are excluded to preserve document layout geometry.

### 3. Two-Phase Transfer Learning Strategy
- **Phase 1 (Classifier Warmup - 5 Epochs)**: Backbone layers frozen; only the custom classifier head is trained using AdamW (`lr=1e-4`, `weight_decay=1e-4`) and `CosineAnnealingLR`.
- **Phase 2 (Backbone Fine-Tuning - 20 Epochs)**: First 75% of backbone remains frozen; top **25% of backbone parameters** are unfrozen and fine-tuned with a lower learning rate (`1e-5`).

### 4. Recorded Performance Metrics
- **Phase 1 Accuracy**: Train Acc: 88.0% ➔ 96.7% | Val Acc: 97.6% ➔ 99.7%
- **Phase 2 Peak Performance**:
  - **Train Accuracy**: **99.3%**
  - **Validation Accuracy**: **100.0%**
  - **Validation Loss**: **0.0022**
- **Deployment**: Model exported to ONNX runtime format (`best_model.onnx`) with dynamic batch support for ultra-fast CPU inference.

---

## 📁 Repository Directory Structure

```text
d:/e-kyc/Synthetic-Identity-Fraud-Detection-in-Automated-KYC-Systems/
├── client/                                  # React 19 Frontend (Vite, Tailwind, Zustand)
│   ├── src/
│   │   ├── components/                      # Biometric & Document UI components
│   │   ├── hooks/                           # Behavioral telemetry tracking hooks
│   │   └── pages/                           # KYC verification flow pages
├── server/                                  # Express API Gateway & Orchestrator
│   ├── controllers/                         # Route handlers & session orchestration
│   ├── models/                              # MongoDB Mongoose schemas
│   └── routes/                              # REST API endpoints
├── services/                                # Python AI Microservices
│   ├── document-ai/                         # Document AI & Authenticity Microservice (Layer 1 + Intelligence)
│   │   ├── app/                             # FastAPI application & endpoints
│   │   ├── authenticity/                    # PyTorch / ONNX Authenticity Engine
│   │   │   ├── config.py                    # Hyperparameters & paths
│   │   │   ├── dataset.py                   # Custom dataset loader & splits
│   │   │   ├── model.py                     # MobileNetV3 model architecture
│   │   │   ├── transforms.py                # Albumentations pipelines
│   │   │   ├── train.py                     # Two-phase transfer learning script
│   │   │   ├── evaluate.py                  # Test evaluation & metrics script
│   │   │   ├── export_onnx.py               # ONNX exporter
│   │   │   └── weights/                     # ONNX & PyTorch weight artifacts
│   │   ├── preprocessing/                   # Layer 1 OpenCV image quality & perspective crop
│   │   ├── detector/                        # Layout detector & heuristic parser
│   │   ├── ocr/                             # PaddleOCR integration
│   │   └── face/                            # InsightFace / ArcFace embedding extraction
│   ├── bot-detection/                       # XGBoost Behavioral Bot Detection Service (Port 5001)
│   └── biometric-cv/                        # Liveness & Face Landmark Service (Port 8080)
├── dataset/                                 # Training & evaluation datasets (Real + Synthetic)
├── docs/                                    # Technical documentation & readiness audits
│   ├── DEEPKYC_TECHNICAL_DOCUMENTATION.md   # Deep architectural breakdown & API guide
│   └── PRODUCTION_READINESS_AUDIT.md        # Comprehensive security & reliability audit
├── start-all.ps1                            # One-click PowerShell launcher for all 5 services
└── stop-all.ps1                             # Port terminator for all 5 services
```

---

## 🛠️ Installation & Setup Guide

### 1. Prerequisites
- **Node.js** (v18 or higher)
- **Python** (v3.9 or higher)
- **MongoDB** (Local instance or MongoDB Atlas URI)
- **Cloudinary Account** (for secure media uploads)

### 2. Environment Configuration
Create a `.env` file under the `server/` directory:
```env
PORT=5000
MONGO_URI=mongodb://localhost:27017/deepkyc
CLOUDINARY_CLOUD_NAME=your_cloud_name
CLOUDINARY_API_KEY=your_api_key
CLOUDINARY_API_SECRET=your_api_secret
DOCUMENT_AI_URL=http://localhost:8000
BOT_DETECTION_URL=http://localhost:5001
BIOMETRIC_SERVICE_URL=http://localhost:8080
```

### 3. Quick Start: One-Click Launch & Stop (All Services)
You can launch all 5 core services (Express Gateway, React Frontend, and 3 AI Microservices) simultaneously in separate terminal windows:

**Start All Services:**
```powershell
powershell -ExecutionPolicy Bypass -File .\start-all.ps1
```

**Stop All Services:**
To cleanly terminate all running microservices and release the occupied ports (`5000`, `5173`, `8000`, `5001`, `8080`):
```powershell
powershell -ExecutionPolicy Bypass -File .\stop-all.ps1
```

---

### 4. Manual / Individual Service Setup

#### A. Express API Gateway (Port 5000)
```bash
cd server
npm install
npm run dev
```

#### B. React Frontend (Port 5173)
```bash
cd client
npm install
npm run dev
```

#### C. Document AI Microservice (Port 8000)
```bash
cd services/document-ai
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

#### D. Bot Detection Microservice (Port 5001)
```bash
cd services/bot-detection/backend
python app.py
```

#### E. Biometric Liveness Service (Port 8080)
```bash
cd services/biometric-cv
python app.py
```

---

## 📊 Core API Endpoints

| Endpoint | Method | Microservice | Description |
| :--- | :--- | :--- | :--- |
| `/api/kyc/verify` | `POST` | Gateway (5000) | Submits document & behavioral telemetry for complete KYC verification. |
| `/api/document/process` | `POST` | Doc AI (8000) | Layer 1 process: executes quality check, OpenCV crop, YOLO layout, OCR text extraction, ONNX authenticity check, and ArcFace embeddings. |
| `/api/bot/predict` | `POST` | Bot Detection (5001) | Evaluates mouse trajectory and typing cadence telemetry via XGBoost. |
| `/api/biometric/verify` | `POST` | Biometric (8080) | Evaluates webcam video challenge, facial landmarks, anti-spoofing, and voice ASR. |

---

## 📜 Traceability & Real-Time Logging

DeepKYC uses unified, source-prefixed logging across all layers to ensure complete auditability during verification:
- `[KYC]` - Gateway orchestrator lifecycle events.
- `[DocAI]` - YOLO detection, PaddleOCR extraction, and MobileNetV3 authenticity scoring.
- `[FaceSubmit]` - Video frame parsing, landmark tracking, and anti-spoofing.
- `[BotDetection]` - Behavioral metric evaluation and XGBoost scoring.

---

*Developed for Synthetic Identity Fraud Detection in Automated KYC Systems.*