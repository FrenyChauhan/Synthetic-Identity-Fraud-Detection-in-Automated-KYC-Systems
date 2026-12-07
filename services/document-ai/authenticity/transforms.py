import albumentations as A
from albumentations.pytorch import ToTensorV2
from . import config

def get_train_transforms():
    """
    Data Augmentation for Training (Albumentations 2.x compatible):
    - RandomResizedCrop (breaks aspect-ratio & border shortcuts)
    - Brightness/Contrast & ColorJitter
    - CLAHE
    - Perspective
    - Motion Blur / Gaussian Blur
    - JPEG Compression
    - Gaussian Noise
    - Random Gamma & Shadow
    - Normalize

    Avoid flips and 90 deg rotations to preserve document orientation.
    """
    return A.Compose([
        A.RandomResizedCrop(size=(config.IMG_SIZE, config.IMG_SIZE), scale=(0.65, 1.0), ratio=(0.75, 1.35), p=1.0),
        A.RandomBrightnessContrast(p=0.5),
        A.ColorJitter(brightness=0.15, contrast=0.15, saturation=0.15, hue=0.05, p=0.3),
        A.CLAHE(p=0.2),
        A.Perspective(scale=(0.05, 0.1), p=0.3),
        A.MotionBlur(blur_limit=5, p=0.2),
        A.GaussianBlur(blur_limit=(3, 7), p=0.2),
        A.ImageCompression(quality_range=(45, 100), p=0.35),
        A.GaussNoise(std_range=(0.02, 0.08), p=0.25),
        A.RandomGamma(gamma_limit=(80, 120), p=0.2),
        A.RandomShadow(p=0.15),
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
