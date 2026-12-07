import os
import re
import cv2
import numpy as np
from torch.utils.data import Dataset
from sklearn.model_selection import GroupShuffleSplit
from . import config

class AuthenticityDataset(Dataset):
    def __init__(self, split='train', transforms=None):
        """
        split: 'train', 'valid', or 'test'
        Uses deterministic group-based splitting by source card ID/prefix so
        augmented variants of the same card never leak across splits.
        """
        self.split = split
        self.transforms = transforms
        self.image_paths = []
        self.labels = []

        self._load_data()

    @staticmethod
    def _group_split(paths, group_ids):
        """Splits paths 80/10/10 by group_ids without cross-split leakage."""
        if not paths:
            return [], [], []

        paths_arr = np.array(paths)
        groups_arr = np.array(group_ids)

        gss_outer = GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=42)
        train_idx, temp_idx = next(gss_outer.split(paths_arr, groups=groups_arr))

        temp_paths = paths_arr[temp_idx]
        temp_groups = groups_arr[temp_idx]

        gss_inner = GroupShuffleSplit(n_splits=1, test_size=0.5, random_state=42)
        valid_rel_idx, test_rel_idx = next(gss_inner.split(temp_paths, groups=temp_groups))

        return (
            paths_arr[train_idx].tolist(),
            temp_paths[valid_rel_idx].tolist(),
            temp_paths[test_rel_idx].tolist(),
        )

    @staticmethod
    def _real_group_id(file_path):
        name = os.path.basename(file_path)
        return name.split('.rf.')[0]

    @staticmethod
    def _fake_group_id(file_path):
        name = os.path.basename(file_path)
        match = re.match(r'^(\d+)', name)
        return match.group(1) if match else name

    def _load_data(self):
        # REAL images (Label 0): Pool across Roboflow subdirs and group-split by source prefix
        real_root = os.path.join(config.DATASET_DIR, 'real')
        all_real_paths = sorted(self._get_files(real_root))
        real_groups = [self._real_group_id(p) for p in all_real_paths]
        train_real, valid_real, test_real = self._group_split(all_real_paths, real_groups)

        # FAKE/SYNTHETIC images (Label 1): Group-split by base card ID (1..107)
        fake_dir = os.path.join(config.DATASET_DIR, 'custom-generated')
        all_fake_paths = sorted(self._get_files(fake_dir))
        fake_groups = [self._fake_group_id(p) for p in all_fake_paths]
        train_fake, valid_fake, test_fake = self._group_split(all_fake_paths, fake_groups)

        split_map = {
            'train': (train_real, train_fake),
            'valid': (valid_real, valid_fake),
            'test': (test_real, test_fake),
        }
        real_paths_split, fake_paths_split = split_map.get(self.split, (test_real, test_fake))

        for p in real_paths_split:
            self.image_paths.append(p)
            self.labels.append(0)  # REAL

        for p in fake_paths_split:
            self.image_paths.append(p)
            self.labels.append(1)  # SYNTHETIC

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
