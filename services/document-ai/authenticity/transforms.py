import albumentations as A
from albumentations.pytorch import ToTensorV2
from . import config

def get_train_transforms():
    """
    Data Augmentation for Training:
    - Brightness/Contrast
    - CLAHE
    - Perspective
    - Motion Blur
    - Gaussian Blur
    - JPEG Compression
    - Gaussian Noise
    - Random Gamma
    - Random Shadow
    - Normalize
    
    Avoid flips, 90 deg rotations, CutMix, MixUp.
    """
    return A.Compose([
        A.Resize(config.IMG_SIZE, config.IMG_SIZE),
        A.RandomBrightnessContrast(p=0.5),
        A.CLAHE(p=0.2),
        A.Perspective(scale=(0.05, 0.1), p=0.3),
        A.MotionBlur(blur_limit=5, p=0.2),
        A.GaussianBlur(blur_limit=(3, 7), p=0.2),
        A.ImageCompression(quality_lower=50, quality_upper=100, p=0.3),
        A.GaussNoise(var_limit=(10.0, 50.0), p=0.2),
        A.RandomGamma(gamma_limit=(80, 120), p=0.2),
        A.RandomShadow(p=0.1),
        A.Normalize(mean=(0.485, 0.456, 0.406), std=(0.229, 0.224, 0.225)),
        ToTensorV2()
    ])

def get_valid_transforms():
    """
    Transforms for Validation/Testing:
    - Resize
    - Normalize
    """
    return A.Compose([
        A.Resize(config.IMG_SIZE, config.IMG_SIZE),
        A.Normalize(mean=(0.485, 0.456, 0.406), std=(0.229, 0.224, 0.225)),
        ToTensorV2()
    ])
