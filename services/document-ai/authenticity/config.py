import os

# Project Root
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Dataset paths
DATASET_DIR = os.path.join(BASE_DIR, 'dataset')
TRAIN_DIR = os.path.join(DATASET_DIR, 'real', 'train')
VALID_DIR = os.path.join(DATASET_DIR, 'real', 'valid')
TEST_DIR = os.path.join(DATASET_DIR, 'real', 'test')
TAMPERED_DIR = os.path.join(DATASET_DIR, 'custom-generated')

# Model output paths
WEIGHTS_DIR = os.path.join(os.path.dirname(__file__), 'weights')
os.makedirs(WEIGHTS_DIR, exist_ok=True)

BEST_MODEL_PATH = os.path.join(WEIGHTS_DIR, 'best_model.pth')
LAST_MODEL_PATH = os.path.join(WEIGHTS_DIR, 'last_model.pth')
BEST_ONNX_PATH = os.path.join(WEIGHTS_DIR, 'best_model.onnx')
HISTORY_PATH = os.path.join(WEIGHTS_DIR, 'training_history.json')
METRICS_PATH = os.path.join(WEIGHTS_DIR, 'evaluation_metrics.json')
CONFUSION_MATRIX_PATH = os.path.join(WEIGHTS_DIR, 'confusion_matrix.png')
LOSS_CURVE_PATH = os.path.join(WEIGHTS_DIR, 'loss_curve.png')
ACCURACY_CURVE_PATH = os.path.join(WEIGHTS_DIR, 'accuracy_curve.png')

# Hyperparameters
IMG_SIZE = 224
BATCH_SIZE = 16
LEARNING_RATE = 1e-4
WEIGHT_DECAY = 1e-4
PHASE1_EPOCHS = 5
PHASE2_EPOCHS = 20
PATIENCE = 5
NUM_CLASSES = 2 # REAL vs SYNTHETIC/FAKE
CLASSES = ["REAL", "SYNTHETIC"]

# Inference config
INFERENCE_THRESHOLD = 0.5
