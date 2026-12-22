"""Extract frozen ResNet-18 patch features and score against a normal bank."""
import torch
from torch import nn
from torch.nn import functional as F
from torchvision.models import ResNet18_Weights, resnet18


class ResNet18Patches(nn.Module):
    weights = ResNet18_Weights.IMAGENET1K_V1

    def __init__(self):
        super().__init__()
        backbone = resnet18(weights=self.weights)
        self.stem = nn.Sequential(
            backbone.conv1, backbone.bn1, backbone.relu, backbone.maxpool, backbone.layer1
        )
        self.layer2 = backbone.layer2
        self.layer3 = backbone.layer3
        transforms = self.weights.transforms()
        self.register_buffer("mean", torch.tensor(transforms.mean).view(1, 3, 1, 1))
        self.register_buffer("std", torch.tensor(transforms.std).view(1, 3, 1, 1))
        self.requires_grad_(False)
        self.eval()

    def forward(self, images):
        mid = self.layer2(self.stem((images - self.mean) / self.std))
        deep = self.layer3(mid)
        mid = F.avg_pool2d(mid, 3, stride=1, padding=1, count_include_pad=False)
        deep = F.avg_pool2d(deep, 3, stride=1, padding=1, count_include_pad=False)
        deep = F.interpolate(deep, size=mid.shape[-2:], mode="bilinear", align_corners=False)
        features = torch.cat((F.normalize(mid, dim=1), F.normalize(deep, dim=1)), dim=1)
        return features.permute(0, 2, 3, 1).contiguous()


def patch_distance_maps(features, bank, chunk_size=1024):
    """Find the exact nearest bank row for each query, in bounded query batches."""
    queries = features.flatten(0, 2)
    bank_squared = bank.square().sum(dim=1)
    distances = []
    for chunk in queries.split(chunk_size):
        squared = chunk.square().sum(dim=1, keepdim=True) + bank_squared - 2 * (chunk @ bank.T)
        distances.append(squared.amin(dim=1).clamp_min(0).sqrt())
    return torch.cat(distances).reshape(features.shape[:3])

