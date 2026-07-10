import os
import cv2
import numpy as np
from torch.utils.data import Dataset
from sklearn.model_selection import train_test_split
from . import config

class AuthenticityDataset(Dataset):
    def __init__(self, split='train', transforms=None):
        """
        split: 'train', 'valid', or 'test'
        """
        self.split = split
        self.transforms = transforms
        self.image_paths = []
        self.labels = []
        
        self._load_data()
        
    def _load_data(self):
        # REAL images (Label 0)
        # Spec says: real/train, real/valid, real/test
        real_dir = os.path.join(config.DATASET_DIR, 'real', self.split)
        real_paths = self._get_files(real_dir)
        
        # FAKE/SYNTHETIC images (Label 1)
        # Spec says: custom-generated/ all tampered images
        # We need to split custom-generated since it's a flat dir
        fake_dir = os.path.join(config.DATASET_DIR, 'custom-generated')
        fake_paths = self._get_files(fake_dir)
        
        # Deterministically split fake paths to match real train/valid/test
        if len(fake_paths) > 0:
            # 80/10/10 split
            train_fake, temp_fake = train_test_split(fake_paths, test_size=0.2, random_state=42)
            valid_fake, test_fake = train_test_split(temp_fake, test_size=0.5, random_state=42)
            
            if self.split == 'train':
                fake_paths_split = train_fake
            elif self.split == 'valid':
                fake_paths_split = valid_fake
            else:
                fake_paths_split = test_fake
        else:
            fake_paths_split = []

        # Combine
        for p in real_paths:
            self.image_paths.append(p)
            self.labels.append(0) # REAL
            
        for p in fake_paths_split:
            self.image_paths.append(p)
            self.labels.append(1) # SYNTHETIC
            
        # Optional: Shuffle data (DataLoader will also shuffle train)
        combined = list(zip(self.image_paths, self.labels))
        if self.split == 'train':
            np.random.seed(42)
            np.random.shuffle(combined)
        
        if combined:
            self.image_paths, self.labels = zip(*combined)
            self.image_paths = list(self.image_paths)
            self.labels = list(self.labels)

    def _get_files(self, dir_path):
        paths = []
        if not os.path.exists(dir_path):
            print(f"[Warning] Directory not found: {dir_path}")
            return paths
        
        valid_exts = ['.jpg', '.jpeg', '.png', '.webp']
        for root, _, files in os.walk(dir_path):
            for file in files:
                if any(file.lower().endswith(ext) for ext in valid_exts):
                    paths.append(os.path.join(root, file))
        return paths

    def __len__(self):
        return len(self.image_paths)

    def __getitem__(self, idx):
        img_path = self.image_paths[idx]
        label = self.labels[idx]
        
        # Read image
        image = cv2.imread(img_path)
        if image is None:
            # Fallback for corrupted images
            image = np.zeros((config.IMG_SIZE, config.IMG_SIZE, 3), dtype=np.uint8)
        else:
            image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
            
        # Apply albumentations transforms
        if self.transforms:
            augmented = self.transforms(image=image)
            image = augmented['image']
            
        return image, label
