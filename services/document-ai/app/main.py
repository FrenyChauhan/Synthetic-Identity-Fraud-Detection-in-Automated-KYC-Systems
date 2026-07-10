import os
import sys

# Limit threads to prevent CPU oversubscription and context-switch thrashing on 12-core CPU
os.environ["OMP_NUM_THREADS"] = "4"
os.environ["MKL_NUM_THREADS"] = "4"
os.environ["OPENBLAS_NUM_THREADS"] = "4"
os.environ["VECLIB_MAXIMUM_THREADS"] = "4"
os.environ["NUMEXPR_NUM_THREADS"] = "4"

# Set parent directory in system path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import torch
torch.set_num_threads(4)
import cv2
cv2.setNumThreads(4)

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.routers import document

app = FastAPI(
    title="DeepKYC Document AI Microservice",
    description="CPU-Optimized Document AI Service for Layout Detection, OCR, Quality, and Face Embedding.",
    version="1.0"
)

# Enable CORS for cross-service calls
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include main processing router
app.include_router(document.router)

@app.on_event("startup")
async def startup_event():
    print("==================================================")
    print("[Startup] Starting Document AI Microservice...")
    print("[Models] Pre-loading models to CPU...")
    try:
        # Pre-initialize OCR reader
        document.ocr_engine._lazy_init()
        print("[OK] OCR Engine initialized.")
        
        # Pre-initialize Face detector
        _ = document.face_pipeline
        print("[OK] Face Pipeline initialized.")
        
        # Pre-initialize Layout detector
        _ = document.detector
        print("[OK] Layout Detector initialized.")
        
        # Pre-initialize Authenticity Engine
        _ = document.authenticity_engine
        if document.authenticity_engine._initialized:
            print("[OK] Authenticity Engine initialized.")
        else:
            print("[Warning] Authenticity Engine failed to initialize (model missing?).")
    except Exception as e:
        print(f"[Warning] Error pre-loading models: {str(e)}")
    print("==================================================")

@app.get("/")
def read_root():
    return {
        "status": "UP",
        "service": "Document_AI_Layer_1",
        "mode": "Optimized CPU",
        "framework": "FastAPI"
    }

@app.get("/health")
def health_check():
    return {
        "status": "UP",
        "models_loaded": document.ocr_engine._initialized
    }

@app.get("/ready")
def model_readiness():
    easy_loaded = any(r is not None for r in document.ocr_engine._easy_readers.values()) if hasattr(document.ocr_engine, "_easy_readers") else False
    paddle_loaded = any(r is not None for r in document.ocr_engine._paddle_readers.values()) if hasattr(document.ocr_engine, "_paddle_readers") else False
    
    return {
        "ready": document.ocr_engine._initialized,
        "ocr_engine": "EasyOCR" if easy_loaded else ("PaddleOCR" if paddle_loaded else "None"),
        "layout_detector": "YOLOv8n" if document.detector.is_real_model else "Heuristics",
        "face_pipeline": "DeepFace" if document.face_pipeline is not None else "None",
        "authenticity_engine": "MobileNetV3 (ONNX)" if document.authenticity_engine._initialized else "None"
    }

if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=False)
