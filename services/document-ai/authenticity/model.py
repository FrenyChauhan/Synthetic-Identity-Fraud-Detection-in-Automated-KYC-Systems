import torch
import torch.nn as nn
from torchvision.models import mobilenet_v3_small, MobileNet_V3_Small_Weights
from . import config

def get_authenticity_model(pretrained=True):
    """
    Returns MobileNetV3 Small with modified classifier head.
    """
    if pretrained:
        weights = MobileNet_V3_Small_Weights.DEFAULT
        model = mobilenet_v3_small(weights=weights)
    else:
        model = mobilenet_v3_small(weights=None)
        
    # Replace the classifier head
    # The classifier in mobilenet_v3_small is a Sequential block:
    # (0): Linear(in_features=576, out_features=1024, bias=True)
    # (1): Hardswish()
    # (2): Dropout(p=0.2, inplace=True)
    # (3): Linear(in_features=1024, out_features=1000, bias=True)
    
    in_features = model.classifier[0].in_features
    
    model.classifier = nn.Sequential(
        nn.Linear(in_features, 1024),
        nn.Hardswish(),
        nn.Dropout(p=0.2, inplace=True),
        nn.Linear(1024, config.NUM_CLASSES)
    )
    
    return model
