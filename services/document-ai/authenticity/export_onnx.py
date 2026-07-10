import torch
import onnx
from . import config
from .model import get_authenticity_model
import os

def export_to_onnx():
    if not os.path.exists(config.BEST_MODEL_PATH):
        print(f"Error: {config.BEST_MODEL_PATH} not found. Train the model first.")
        return
        
    print(f"Loading weights from {config.BEST_MODEL_PATH}")
    model = get_authenticity_model(pretrained=False)
    model.load_state_dict(torch.load(config.BEST_MODEL_PATH, map_location='cpu'))
    model.eval()
    
    # Dummy input for MobileNetV3 (batch_size, channels, height, width)
    dummy_input = torch.randn(1, 3, config.IMG_SIZE, config.IMG_SIZE, requires_grad=True)
    
    print(f"Exporting model to {config.BEST_ONNX_PATH}")
    torch.onnx.export(
        model, 
        dummy_input, 
        config.BEST_ONNX_PATH, 
        export_params=True,
        opset_version=11, 
        do_constant_folding=True, 
        input_names=['input'], 
        output_names=['output'], 
        dynamic_axes={'input': {0: 'batch_size'}, 'output': {0: 'batch_size'}}
    )
    
    print("Checking ONNX model...")
    onnx_model = onnx.load(config.BEST_ONNX_PATH)
    onnx.checker.check_model(onnx_model)
    print("Export successful!")

if __name__ == '__main__':
    export_to_onnx()
