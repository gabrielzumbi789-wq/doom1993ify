"""Gera o exemplo do README por código (nenhuma imagem de terceiros)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import numpy as np
from PIL import Image, ImageDraw

from doom1993ify import transform_image, with_preset

HERE = Path(__file__).parent
rng = np.random.default_rng(1993)

# Céu em degradê + ruído leve, como uma foto/print comum.
w, h = 640, 400
sky = np.zeros((h, w, 3), dtype=np.float32)
for y in range(h):
    t = y / h
    sky[y, :, 0] = 90 + 120 * t
    sky[y, :, 1] = 150 + 60 * t
    sky[y, :, 2] = 220 - 90 * t
sky += rng.normal(0, 6, sky.shape)
img = Image.fromarray(np.clip(sky, 0, 255).astype(np.uint8))
d = ImageDraw.Draw(img)
d.ellipse([470, 40, 560, 130], fill=(255, 236, 160))          # sol
d.polygon([(0, 300), (180, 140), (360, 300)], fill=(96, 110, 130))   # montanha
d.polygon([(220, 300), (430, 110), (640, 300)], fill=(70, 88, 104))  # montanha
d.rectangle([0, 300, w, h], fill=(86, 128, 62))                 # chão
d.rectangle([70, 230, 210, 330], fill=(168, 92, 64))            # casa
d.polygon([(55, 230), (140, 175), (225, 230)], fill=(120, 52, 40))
d.rectangle([125, 275, 160, 330], fill=(70, 44, 28))
d.rectangle([88, 248, 112, 272], fill=(255, 220, 130))
d.ellipse([430, 255, 475, 300], fill=(52, 110, 52))            # árvore
d.rectangle([448, 295, 458, 335], fill=(92, 62, 36))
img.save(HERE / "entrada.png")

saida = transform_image(img, with_preset("doom1993"))
saida.save(HERE / "entrada-doom1993.png")

antes = img.resize((480, 300), Image.Resampling.LANCZOS)
depois = saida.resize((480, 300), Image.Resampling.NEAREST)
contato = Image.new("RGB", (480, 612), (10, 10, 12))
contato.paste(antes, (0, 0))
contato.paste(depois, (0, 312))
contato.save(HERE / "antes-depois.png")
print("exemplo gerado:", HERE)
