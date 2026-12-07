import torch
import torch.nn as nn
from torch.utils.data import DataLoader
from tqdm import tqdm
import json
import os
import numpy as np
from sklearn.utils.class_weight import compute_class_weight

from . import config
from .dataset import AuthenticityDataset
from .transforms import get_train_transforms, get_valid_transforms
from .model import get_authenticity_model
from .utils import EarlyStopping, plot_training_history

def train_one_epoch(model, dataloader, criterion, optimizer, device):
    model.train()
    running_loss = 0.0
    correct = 0
    total = 0
    
    pbar = tqdm(dataloader, desc="Training")
    for inputs, labels in pbar:
        inputs = inputs.to(device)
        labels = labels.to(device)
        
        optimizer.zero_grad()
        outputs = model(inputs)
        loss = criterion(outputs, labels)
        loss.backward()
        optimizer.step()
        
        running_loss += loss.item() * inputs.size(0)
        _, predicted = torch.max(outputs.data, 1)
        total += labels.size(0)
        correct += (predicted == labels).sum().item()
        
        pbar.set_postfix({'loss': loss.item()})
        
    epoch_loss = running_loss / total
    epoch_acc = correct / total
    return epoch_loss, epoch_acc

def validate_one_epoch(model, dataloader, criterion, device):
    model.eval()
    running_loss = 0.0
    correct = 0
    total = 0
    
    with torch.no_grad():
        for inputs, labels in dataloader:
            inputs = inputs.to(device)
            labels = labels.to(device)
            
            outputs = model(inputs)
            loss = criterion(outputs, labels)
            
            running_loss += loss.item() * inputs.size(0)
            _, predicted = torch.max(outputs.data, 1)
            total += labels.size(0)
            correct += (predicted == labels).sum().item()
            
    epoch_loss = running_loss / total
    epoch_acc = correct / total
    return epoch_loss, epoch_acc

def main():
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    print(f"Using device: {device}")
    
    # Load Datasets
    train_dataset = AuthenticityDataset(split='train', transforms=get_train_transforms())
    valid_dataset = AuthenticityDataset(split='valid', transforms=get_valid_transforms())
    
    num_workers = 0 if os.name == 'nt' else 4
    train_loader = DataLoader(train_dataset, batch_size=config.BATCH_SIZE, shuffle=True, num_workers=num_workers, pin_memory=torch.cuda.is_available())
    valid_loader = DataLoader(valid_dataset, batch_size=config.BATCH_SIZE, shuffle=False, num_workers=num_workers, pin_memory=torch.cuda.is_available())
    
    print(f"Train samples: {len(train_dataset)}, Valid samples: {len(valid_dataset)}")
    
    model = get_authenticity_model(pretrained=True).to(device)
    
    class_weights = compute_class_weight(
        class_weight='balanced',
        classes=np.array([0, 1]),
        y=np.array(train_dataset.labels)
    )
    weight_tensor = torch.tensor(class_weights, dtype=torch.float32, device=device)
    print(f"Using balanced class weights: {class_weights.round(4).tolist()}")
    criterion = nn.CrossEntropyLoss(weight=weight_tensor, label_smoothing=0.05)
    
    history = {
        'train_loss': [], 'val_loss': [],
        'train_acc': [], 'val_acc': []
    }
    
    early_stopping = EarlyStopping(patience=config.PATIENCE, verbose=True, path=config.BEST_MODEL_PATH)
    
    # ================= PHASE 1 =================
    print("\n--- PHASE 1: Training Classifier Head ---")
    # Freeze backbone
    for name, param in model.named_parameters():
        if 'classifier' not in name:
            param.requires_grad = False
            
    optimizer_phase1 = torch.optim.AdamW(filter(lambda p: p.requires_grad, model.parameters()), 
                                         lr=config.LEARNING_RATE, weight_decay=config.WEIGHT_DECAY)
    scheduler_phase1 = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer_phase1, T_max=config.PHASE1_EPOCHS)
    
    for epoch in range(config.PHASE1_EPOCHS):
        print(f"Epoch {epoch+1}/{config.PHASE1_EPOCHS}")
        
        train_loss, train_acc = train_one_epoch(model, train_loader, criterion, optimizer_phase1, device)
        val_loss, val_acc = validate_one_epoch(model, valid_loader, criterion, device)
        
        scheduler_phase1.step()
        
        history['train_loss'].append(train_loss)
        history['val_loss'].append(val_loss)
        history['train_acc'].append(train_acc)
        history['val_acc'].append(val_acc)
        
        print(f"Train Loss: {train_loss:.4f}, Train Acc: {train_acc:.4f} | Val Loss: {val_loss:.4f}, Val Acc: {val_acc:.4f}")
        
        early_stopping(val_loss, model)
        if early_stopping.early_stop:
            print("Early stopping in Phase 1!")
            break

    # ================= PHASE 2 =================
    print("\n--- PHASE 2: Fine-Tuning Last 25% ---")
    
    # Load best model from Phase 1
    model.load_state_dict(torch.load(config.BEST_MODEL_PATH))
    
    # Unfreeze all, then freeze first 75%
    for param in model.parameters():
        param.requires_grad = True
        
    total_params = list(model.named_parameters())
    num_params = len(total_params)
    unfreeze_idx = int(num_params * 0.75)
    
    for i, (name, param) in enumerate(total_params):
        if i < unfreeze_idx:
            param.requires_grad = False
            
    optimizer_phase2 = torch.optim.AdamW(filter(lambda p: p.requires_grad, model.parameters()), 
                                         lr=config.LEARNING_RATE * 0.1, weight_decay=config.WEIGHT_DECAY)
    scheduler_phase2 = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer_phase2, T_max=config.PHASE2_EPOCHS)
    
    # Continue early stopping from Phase 1 best validation loss
    early_stopping.counter = 0
    early_stopping.early_stop = False
    
    for epoch in range(config.PHASE2_EPOCHS):
        print(f"Epoch {epoch+1}/{config.PHASE2_EPOCHS}")
        
        train_loss, train_acc = train_one_epoch(model, train_loader, criterion, optimizer_phase2, device)
        val_loss, val_acc = validate_one_epoch(model, valid_loader, criterion, device)
        
        scheduler_phase2.step()
        
        history['train_loss'].append(train_loss)
        history['val_loss'].append(val_loss)
        history['train_acc'].append(train_acc)
        history['val_acc'].append(val_acc)
        
        print(f"Train Loss: {train_loss:.4f}, Train Acc: {train_acc:.4f} | Val Loss: {val_loss:.4f}, Val Acc: {val_acc:.4f}")
        
        early_stopping(val_loss, model)
        if early_stopping.early_stop:
            print("Early stopping in Phase 2!")
            break

    # Save last model
    torch.save(model.state_dict(), config.LAST_MODEL_PATH)
    
    # Save history
    with open(config.HISTORY_PATH, 'w') as f:
        json.dump(history, f)
        
    # Plot curves
    plot_training_history(history, config.LOSS_CURVE_PATH, config.ACCURACY_CURVE_PATH)
    
    print("Training Complete!")

if __name__ == '__main__':
    main()
