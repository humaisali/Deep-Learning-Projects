"""Mean-centered convolutional autoencoder used in the bottle experiments."""
from torch import nn
from torch.nn import functional as F


class ConvAutoencoder(nn.Module):
    """Encode RGB residuals as a spatial code and decode them at the input resolution."""

    def __init__(self, mean_image, code_channels=4):
        super().__init__()
        channels, height, width = mean_image.shape
        if channels != 3 or height != width or height < 32 or height % 8:
            raise ValueError("Expected a square RGB reference with side divisible by eight and at least 32")
        self.register_buffer("mean_image", mean_image.clone())
        self.encoder = nn.Sequential(
            nn.Conv2d(3, 8, 3, stride=2, padding=1), nn.LeakyReLU(0.1),
            nn.Conv2d(8, 16, 3, stride=2, padding=1), nn.LeakyReLU(0.1),
            nn.Conv2d(16, 24, 3, stride=2, padding=1), nn.LeakyReLU(0.1),
            nn.AdaptiveAvgPool2d((4, 4)), nn.Conv2d(24, code_channels, 1), nn.Tanh(),
        )
        self.decoder = nn.Sequential(
            nn.Conv2d(code_channels, 24, 3, padding=1), nn.LeakyReLU(0.1),
            nn.Upsample(scale_factor=2, mode="nearest"),
            nn.Conv2d(24, 16, 3, padding=1), nn.LeakyReLU(0.1),
            nn.Upsample(scale_factor=2, mode="nearest"),
            nn.Conv2d(16, 8, 3, padding=1), nn.LeakyReLU(0.1),
            nn.Upsample(scale_factor=2, mode="nearest"), nn.Conv2d(8, 3, 3, padding=1),
        )
        nn.init.zeros_(self.decoder[-1].weight)
        nn.init.zeros_(self.decoder[-1].bias)

    def encode(self, x):
        return self.encoder(x - self.mean_image)

    def decode(self, code):
        side = self.mean_image.shape[-1] // 8
        grid = F.interpolate(code, size=(side, side), mode="nearest")
        return (self.mean_image + self.decoder(grid)).clamp(0, 1)

    def forward(self, x):
        return self.decode(self.encode(x))

