import os
import time
import numpy as np
import cv2
import onnxruntime as ort
from . import config

class AuthenticityInferencer:
    def __init__(self, model_path=config.BEST_ONNX_PATH):
        self._initialized = False
        self.session = None
        self.input_name = None
        self.output_name = None
        self.model_path = model_path
        
        if os.path.exists(self.model_path):
            self._init_session()
        else:
            print(f"[Warning] Authenticity ONNX model not found at {self.model_path}. Run training and export first.")
            
    def _init_session(self):
        try:
            # Use CPUExecutionProvider for fast CPU inference
            options = ort.SessionOptions()
            options.intra_op_num_threads = 4
            options.inter_op_num_threads = 4
            self.session = ort.InferenceSession(self.model_path, options, providers=['CPUExecutionProvider'])
            self.input_name = self.session.get_inputs()[0].name
            self.output_name = self.session.get_outputs()[0].name
            self._initialized = True
            
            # Warmup
            dummy = np.zeros((1, 3, config.IMG_SIZE, config.IMG_SIZE), dtype=np.float32)
            self.session.run([self.output_name], {self.input_name: dummy})
            print("[OK] Authenticity Engine loaded and warmed up.")
        except Exception as e:
            print(f"[Error] Failed to initialize Authenticity ONNX model: {str(e)}")
            
    def preprocess(self, image: np.ndarray):
        # image should be BGR from cv2
        img = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
        img = cv2.resize(img, (config.IMG_SIZE, config.IMG_SIZE))
        
        # Normalize (same as training)
        img = img.astype(np.float32) / 255.0
        mean = np.array([0.485, 0.456, 0.406], dtype=np.float32)
        std = np.array([0.229, 0.224, 0.225], dtype=np.float32)
        img = (img - mean) / std
        
        # HWC to CHW
        img = np.transpose(img, (2, 0, 1))
        # Add batch dimension
        img = np.expand_dims(img, axis=0)
        return img
        
    def predict(self, image: np.ndarray) -> dict:
        if not self._initialized:
            return {
                "prediction": "UNKNOWN",
                "confidence": 0.0,
                "model": "MobileNetV3 Small (ONNX)",
                "version": "1.0",
                "inference_time_ms": 0
            }
            
        start = time.time()
        
        # Preprocess
        input_data = self.preprocess(image)
        
        # Infer
        out = self.session.run([self.output_name], {self.input_name: input_data})[0]
        
        # Softmax to get probabilities
        exp_out = np.exp(out - np.max(out, axis=1, keepdims=True))
        probs = exp_out / np.sum(exp_out, axis=1, keepdims=True)
        probs = probs[0]
        
        pred_idx = np.argmax(probs)
        confidence = float(probs[pred_idx])
        prediction = config.CLASSES[pred_idx]
        
        inf_time = int((time.time() - start) * 1000)
        
        return {
            "prediction": prediction,
            "confidence": round(confidence, 4),
            "model": "MobileNetV3 Small (ONNX)",
            "version": "1.0",
            "inference_time_ms": inf_time
        }
