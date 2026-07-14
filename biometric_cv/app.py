import cv2
import mediapipe as mp
import numpy as np
from fastapi import FastAPI, UploadFile, File, Form
from pydantic import BaseModel
from typing import List
import io
import tempfile
import os
import requests

app = FastAPI()

# MediaPipe Setup (Tasks API)
try:
    BaseOptions = mp.tasks.BaseOptions
    FaceLandmarker = mp.tasks.vision.FaceLandmarker
    FaceLandmarkerOptions = mp.tasks.vision.FaceLandmarkerOptions
    VisionRunningMode = mp.tasks.vision.RunningMode

    # Must have face_landmarker.task in the same directory
    options = FaceLandmarkerOptions(
        base_options=BaseOptions(model_asset_path='face_landmarker.task'),
        running_mode=VisionRunningMode.IMAGE,
        num_faces=1
    )
    face_landmarker = FaceLandmarker.create_from_options(options)
    FACE_MESH_AVAILABLE = True
except Exception as e:
    print(f"Warning: MediaPipe FaceLandmarker could not be initialized: {e}")
    face_landmarker = None
    FACE_MESH_AVAILABLE = False

class Landmark(BaseModel):
    x: float
    y: float
    z: float

class FaceResult(BaseModel):
    landmarks: List[Landmark] = []
    face_detected: bool = False

def extract_landmarks_from_image(img):
    if not FACE_MESH_AVAILABLE or face_landmarker is None:
        return None

    img_rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=img_rgb)
    
    results = face_landmarker.detect(mp_image)

    if not results.face_landmarks or len(results.face_landmarks) == 0:
        return None

    landmarks = []
    # Results is a list of lists of landmarks
    for lm in results.face_landmarks[0]:
        landmarks.append(Landmark(x=lm.x, y=lm.y, z=lm.z))
        
    return landmarks

import math
def compute_liveness(landmarks_sequence):
    if len(landmarks_sequence) < 2:
        return 0.0, True, 0.0 # Default to spoof if not enough frames
    
    def dist(p1, p2):
        return math.sqrt((p1.x - p2.x)**2 + (p1.y - p2.y)**2)
        
    ears = []
    z_coords = []
    
    for frame in landmarks_sequence:
        if len(frame) > 386:
            # Eye Aspect Ratio (EAR)
            left_v = dist(frame[159], frame[145])
            left_h = dist(frame[33], frame[133])
            ear_left = left_v / left_h if left_h > 0 else 0
            
            right_v = dist(frame[386], frame[374])
            right_h = dist(frame[362], frame[263])
            ear_right = right_v / right_h if right_h > 0 else 0
            
            ears.append((ear_left + ear_right) / 2.0)
            z_coords.append(frame[1].z) # Nose tip depth
            
    ear_variance = float(np.var(ears)) if ears else 0
    z_variance = float(np.var(z_coords)) if z_coords else 0
    
    # Calculate liveness based on micro-expressions (blinks) and 3D depth variance
    # A static 2D photo has 0 EAR variance and 0 relative Z-depth variance
    liveness_score = 0.3 # Base
    
    if ear_variance > 0.00005: # Eye micro-movements or blinks detected
        liveness_score += 0.4
    if z_variance > 0.00005:   # 3D Head depth variations detected
        liveness_score += 0.3
        
    is_spoof = liveness_score < 0.6
    return liveness_score, is_spoof, int(liveness_score * 100)

@app.get("/health")
def health():
    return {"status": "UP", "service": "BiometricCVService"}

# Audio Verification Module
from audio_liveness import AudioVerifier
from fastapi.staticfiles import StaticFiles

# Initialize Audio Verifier
audio_verifier = AudioVerifier()

# Mount static for frontend demo
# Point to: services/biometric/frontend/audio_verification (relative to biometric_cv/app.py)
# structure:
# d:/Echelon-1/.../biometric_cv/app.py
# d:/Echelon-1/.../services/biometric/frontend/audio_verification/index.html
# Relative path from app.py is ../services/biometric/frontend/audio_verification (if they share parent root, which they don't exactly)
# app.py is in .../KYC-Systems/biometric_cv
# services is in .../KYC-Systems/services
# So we go up one level from biometric_cv to KYC-Systems, then down to services/...

base_dir = os.path.dirname(os.path.abspath(__file__)) # .../biometric_cv
project_root = os.path.dirname(base_dir) # .../KYC-Systems
static_dir = os.path.join(project_root, "services", "biometric", "frontend", "audio_verification")

print(f"[Python-CV] Static Directory Resolved to: {static_dir}")

if os.path.exists(static_dir):
    app.mount("/static", StaticFiles(directory=static_dir, html=True), name="static")
    print("[Python-CV] Static mount successful.")
else:
    print(f"[Python-CV] ERROR: Static directory not found at {static_dir}")

@app.get("/audio/challenge")
def get_audio_challenge():
    token, challenge_data = audio_verifier.generate_challenge()
    return {
        "token": token,
        "challenge": challenge_data["text"],
        "pronunciation": {
            "hindi": challenge_data["hindi"],
            "gujarati": challenge_data["gujarati"]
        },
        "instruction": f"Please say: '{challenge_data['text']}'"
    }

from starlette.concurrency import run_in_threadpool

@app.post("/analyze-audio")
async def analyze_audio(expected_phrase: str = Form(...), file: UploadFile = File(...)):
    print(f"[Audio-Verify] Received audio for phrase: {expected_phrase}")
    
    # Read audio bytes asynchronously
    audio_bytes = await file.read()
    
    # Audio verification is CPU bound (DSP), run in threadpool
    result = await run_in_threadpool(audio_verifier.verify_session, expected_phrase, audio_bytes)
    
    return {
        "verified": result.is_live,
        "matching_score": result.score,
        "transcript": result.details.get("transcript", ""),
        "liveness_score": result.details.get("scores", {}).get("spoof_heuristic", 0.0),
        "ai_detected": result.details.get("scores", {}).get("spoof_heuristic", 1.0) < 0.5,
        "details": result.details,
        "error": result.error
    }


@app.post("/analyze-video")
async def analyze_video(file: UploadFile = File(...)):
    print(f"[Python-CV] Analyzing uploaded video file...")
    
    # Save the uploaded file to a temporary location
    with tempfile.NamedTemporaryFile(delete=False, suffix=".webm") as temp_video:
        temp_video.write(await file.read())
        temp_video_path = temp_video.name

    cap = cv2.VideoCapture(temp_video_path)
    if not cap.isOpened():
        print(f"[Python-CV] Error: Could not open video file")
        os.remove(temp_video_path)
        return {"error": "Could not open video file"}

    frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    fps = cap.get(cv2.CAP_PROP_FPS)
    print(f"[Python-CV] Video info: {frame_count} frames, {fps} FPS")

    # Sample 10 frames evenly
    sample_indices = np.linspace(0, frame_count - 1, 10, dtype=int)
    landmarks_sequence = []
    
    for i in range(frame_count):
        ret, frame = cap.read()
        if not ret:
            break
        
        if i in sample_indices:
            print(f"[Python-CV] Processing frame {i}...")
            landmarks = extract_landmarks_from_image(frame)
            if landmarks:
                landmarks_sequence.append(landmarks)
    
    cap.release()
    if os.path.exists(temp_video_path):
        os.remove(temp_video_path)
    
    print(f"[Python-CV] Analysis complete. Extracted landmarks from {len(landmarks_sequence)} frames.")
    
    liveness_score, is_spoof, liveness_pct = compute_liveness(landmarks_sequence)
    print(f"[Python-CV] Liveness Score: {liveness_score}, Spoof: {is_spoof}")
    
    return {
        "face_detected": len(landmarks_sequence) > 0,
        "landmarks_sequence": landmarks_sequence,
        "spoof_score": float(is_spoof), # the node server checks spoof_score
        "is_spoof": is_spoof,
        "liveness_percentage": liveness_pct,
        "status": "SUCCESS" if len(landmarks_sequence) > 0 else "NO_FACE_DETECTED"
    }

if __name__ == "__main__":
    import uvicorn
    print("[Python-CV] Starting Biometrics CV + Audio Service on Port 8000...")
    # Open browser for user convenience (hackathon friendly)
    print("Frontend available at: http://localhost:8000/static/index.html")
    uvicorn.run(app, host="0.0.0.0", port=8000)
