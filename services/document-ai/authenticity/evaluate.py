import torch
from torch.utils.data import DataLoader
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, roc_auc_score
import numpy as np

from . import config
from .dataset import AuthenticityDataset
from .transforms import get_valid_transforms
from .model import get_authenticity_model
from .utils import plot_confusion_matrix

def main():
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    print(f"Evaluating on device: {device}")
    
    test_dataset = AuthenticityDataset(split='test', transforms=get_valid_transforms())
    test_loader = DataLoader(test_dataset, batch_size=config.BATCH_SIZE, shuffle=False)
    
    if len(test_dataset) == 0:
        print("No test data found.")
        return
        
    model = get_authenticity_model(pretrained=False)
    model.load_state_dict(torch.load(config.BEST_MODEL_PATH, map_location=device))
    model.to(device)
    model.eval()
    
    all_preds = []
    all_probs = []
    all_labels = []
    
    with torch.no_grad():
        for inputs, labels in test_loader:
            inputs = inputs.to(device)
            outputs = model(inputs)
            
            probs = torch.softmax(outputs, dim=1)
            _, preds = torch.max(outputs, 1)
            
            all_preds.extend(preds.cpu().numpy())
            # We assume binary classification for ROC-AUC
            all_probs.extend(probs[:, 1].cpu().numpy())
            all_labels.extend(labels.numpy())
            
    # Calculate metrics
    accuracy = accuracy_score(all_labels, all_preds)
    precision = precision_score(all_labels, all_preds, average='binary' if config.NUM_CLASSES == 2 else 'macro')
    recall = recall_score(all_labels, all_preds, average='binary' if config.NUM_CLASSES == 2 else 'macro')
    f1 = f1_score(all_labels, all_preds, average='binary' if config.NUM_CLASSES == 2 else 'macro')
    
    if config.NUM_CLASSES == 2:
        roc_auc = roc_auc_score(all_labels, all_probs)
    else:
        roc_auc = 0.0 # Multi-class ROC-AUC needs adjustment
        
    print(f"--- Evaluation Metrics ---")
    print(f"Accuracy:  {accuracy:.4f}")
    print(f"Precision: {precision:.4f}")
    print(f"Recall:    {recall:.4f}")
    print(f"F1 Score:  {f1:.4f}")
    if config.NUM_CLASSES == 2:
        print(f"ROC-AUC:   {roc_auc:.4f}")
        
    plot_confusion_matrix(all_labels, all_preds, config.CLASSES, config.CONFUSION_MATRIX_PATH)
    print(f"Confusion matrix saved to {config.CONFUSION_MATRIX_PATH}")

if __name__ == '__main__':
    main()
