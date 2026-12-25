"""Núcleo: qualquer imagem -> claridade/tons de FPS de 1993.

Ordem do pipeline (aprendida na prática, não inverter):
1. redimensionar/pixelar (nearest na volta, sem borrão);
2. claridade e tons (brilho, gama, contraste, saturação, temperatura);
3. luz de setor (escurecer bordas, opcional);
4. quantizar na paleta por ÚLTIMO — nenhum efeito depois,
   senão nascem cores fora da paleta;
5. ampliar por inteiro com nearest, se pedido.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, fields, replace
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter, ImageOps, ImageSequence

from .palettes import get_palette

BAYER4 = np.array(
    [
        [0, 8, 2, 10],
        [12, 4, 14, 6],
        [3, 11, 1, 9],
        [15, 7, 13, 5],
    ],
    dtype=np.float32,
) / 16.0 - 0.5


@dataclass
class DoomOptions:
    """Opções de transformação. Claridade/tons são o coração da ferramenta."""

    palette: str = "doom1993"
    # Claridade: -100 (preto) .. +100 (branco). 0 = não mexe.
    brightness: float = -6.0
    # Gama: <1 clareia os meios-tons, >1 escurece. 1.0 = não mexe.
    gamma: float = 1.08
    # Contraste: 1.0 = não mexe; 1.15 = +15%.
    contrast: float = 1.14
    # Saturação: 1.0 = não mexe; 0.8 = tons mais contidos, cara de 1993.
    saturation: float = 0.84
    # Temperatura do tom: -100 frio (azul) .. +100 quente (marrom/laranja).
    temperature: float = 14.0
    # Sombras: -100 afunda o preto .. +100 levanta a sombra.
    shadows: float = -10.0
    # Luz de setor: 0 desligado .. 1 bordas bem escuras, centro aceso.
    sector_light: float = 0.22
    # Dither: "none" | "bayer" (ordenado, pixel art) | "floyd" (foto).
    dither: str = "bayer"
    dither_strength: float = 18.0
    # Pixelação: cada pixel de saída vale N x N da entrada. 1 = desligado.
    pixel_size: int = 2
    # Tamanho alvo (largura, altura) estilo 320x200; None = mantém.
    size: tuple[int, int] | None = (320, 200)
    # "fit" encaixa sem cortar; "crop" preenche cortando; "stretch" estica.
    fit: str = "fit"
    # Ampliação final por inteiro (nearest, sem borrão). 1 = desligado.
    upscale: int = 3
    # --- Pipeline "fonte 1993" (análise ponto a ponto, 24/12/2026) ---
    # Grade interna: maior lado em texels (0 = desligado). É o que faltava:
    # grade 240 preservava gradiente liso; fonte de 93 é texel grande.
    grade: int = 0
    # Pixel mais alto que largo (320x200 em tela 4:3 = pixel 1,2x mais alto).
    pixel_aspect: float = 1.0
    # Bandas de luz tipo COLORMAP: 0 desligado; 12 = luz em degraus, sem
    # gradiente contínuo (o motor de 93 tinha 32 tabelas, 16 níveis de setor).
    light_levels: int = 0
    # Teto de luminância: branco limpo quase não existe na fonte.
    white_cap: float = 255.0
    # Sombreado de forma (sprite digitizado): realça diferença pro entorno.
    form_shading: float = 0.0
    # Contorno escuro de 1 texel nas bordas fortes.
    edge_darkening: float = 0.0
    # Grão em cluster 2x2 só nos meios-tons/perto da fronteira de banda.
    grain: float = 0.0
    # Luz de setor em degraus verticais (0 desligado .. 1 forte).
    sector_steps: float = 0.0
    # Limpeza de cluster: texel isolado (sem vizinho igual) vira o vizinho
    # dominante. Arte-fonte era limpa à mão; pixel solto é ruído moderno.
    cluster_clean: int = 0
    # Fake contrast: borda vertical/horizontal recebe luz diferente
    # (parede leste-oeste mais escura que norte-sul no motor de 93).
    fake_contrast: float = 0.0

    def validate(self) -> None:
        # Tipos primeiro: bool é int em Python e float("nan")/inf passariam
        # despercebidos em algumas comparações — erro claro, nunca silêncio.
        for nome in ("brightness", "gamma", "contrast", "saturation",
                     "temperature", "shadows", "sector_light",
                     "dither_strength", "pixel_aspect", "white_cap",
                     "form_shading", "edge_darkening", "grain",
                     "sector_steps", "fake_contrast"):
            valor = getattr(self, nome)
            if isinstance(valor, bool) or not isinstance(valor, (int, float)) \
                    or not math.isfinite(valor):
                raise ValueError(f"{nome} deve ser um número finito")
        for nome in ("pixel_size", "upscale", "grade", "light_levels", "cluster_clean"):
            valor = getattr(self, nome)
            if isinstance(valor, bool) or not isinstance(valor, int):
                raise ValueError(f"{nome} deve ser um inteiro >= 1")
        if not -100 <= self.brightness <= 100:
            raise ValueError("brightness/claridade deve estar entre -100 e 100")
        if not 0.1 <= self.gamma <= 4.0:
            raise ValueError("gamma deve estar entre 0.1 e 4.0")
        if not 0 <= self.contrast <= 3:
            raise ValueError("contrast deve estar entre 0 e 3")
        if not 0 <= self.saturation <= 3:
            raise ValueError("saturation deve estar entre 0 e 3")
        if not -100 <= self.temperature <= 100:
            raise ValueError("temperature deve estar entre -100 e 100")
        if not -100 <= self.shadows <= 100:
            raise ValueError("shadows deve estar entre -100 e 100")
        if not 0 <= self.sector_light <= 1:
            raise ValueError("sector_light deve estar entre 0 e 1")
        if self.dither not in ("none", "bayer", "floyd"):
            raise ValueError("dither deve ser none, bayer ou floyd")
        if not 0 <= self.dither_strength <= 100:
            raise ValueError("dither_strength deve estar entre 0 e 100")
        if self.pixel_size < 1:
            raise ValueError("pixel_size deve ser >= 1")
        if self.upscale < 1:
            raise ValueError("upscale deve ser >= 1")
        if self.fit not in ("fit", "crop", "stretch"):
            raise ValueError("fit deve ser fit, crop ou stretch")
        if self.size is not None and (
            not isinstance(self.size, (tuple, list)) or len(self.size) != 2
            or any(isinstance(v, bool) or not isinstance(v, int) or v < 1
                   for v in self.size)
        ):
            raise ValueError("size deve ser (largura, altura) com inteiros >= 1")
        if self.grade < 0:
            raise ValueError("grade deve ser >= 0 (0 = desligado)")
        if not 0.5 <= self.pixel_aspect <= 2.0:
            raise ValueError("pixel_aspect deve estar entre 0.5 e 2.0")
        if self.light_levels != 0 and not 2 <= self.light_levels <= 32:
            raise ValueError("light_levels deve ser 0 ou entre 2 e 32")
        if not 16 <= self.white_cap <= 255:
            raise ValueError("white_cap deve estar entre 16 e 255")
        for nome in ("form_shading", "edge_darkening", "sector_steps", "fake_contrast"):
            if not 0 <= getattr(self, nome) <= 1:
                raise ValueError(f"{nome} deve estar entre 0 e 1")
        if self.cluster_clean < 0:
            raise ValueError("cluster_clean deve ser >= 0")
        if not 0 <= self.grain <= 64:
            raise ValueError("grain deve estar entre 0 e 64")
        get_palette(self.palette)


# AVISO (fábrica A Sombra da Ordem): doom1993/foto/vertical/masmorra/doom16
# aplicam saturação/dither/luz de setor na imagem INTEIRA (grade global).
# Em peça da fábrica isso já virou "saturado"/"fumaça" reprovado pelo Monk:
# para peça publicável use "setor" (receita v3 aprovada) ou "doom40", e
# confira o fundo — fundo branco claro continua denunciando (Doom tem
# luminância mediana ~0,20 e ~60% de pixels escuros; branco limpo quase
# não existe lá). Nenhum preset troca o fundo seletivamente.
PRESETS: dict[str, DoomOptions] = {
    # "Fonte 1993" (reescrita 24/12/2026, após o vídeo sair liso demais):
    # grade 160 texels, pixel 1,2x mais alto, paleta com distribuição de
    # 93, luz em 12 bandas, teto de branco, forma/contorno de sprite
    # digitizado, grão em cluster e setor em degraus. Sem dither Bayer:
    # o motor de 93 não fazia dither na renderização — a textura vinha
    # da arte-fonte em cluster, não de pontilhado regular.
    "fonte": DoomOptions(
        palette="doom93", size=None, pixel_size=1, upscale=1,
        brightness=-6, gamma=1.05, contrast=1.12, saturation=1.18,
        temperature=18, shadows=-18, sector_light=0.0,
        dither="none", dither_strength=0,
        grade=160, pixel_aspect=1.2, light_levels=12, white_cap=172,
        form_shading=0.65, edge_darkening=0.45, grain=8,
        sector_steps=0.20, cluster_clean=1, fake_contrast=0.35,
    ),
    # Receita v3 aprovada pelo Monk (Josh/Ludo, 24/12/2026): paleta doom40,
    # claridade -16, sombras -25, luz de setor 0,35, dither Bayer, pixel 2,
    # tamanho original, sem ampliação. Os demais valores (gama 1,08,
    # contraste 1,14, saturação 0,92, temperatura 14) são os que a receita
    # herdava do preset doom40/default na época — fixados aqui de propósito,
    # para a receita não mudar se o default mudar um dia.
    "setor": DoomOptions(
        palette="doom40", size=None, pixel_size=2, upscale=1,
        brightness=-16, gamma=1.08, contrast=1.14, saturation=0.92,
        temperature=14, shadows=-25, sector_light=0.35,
        dither="bayer", dither_strength=18,
    ),
    # O padrão: cara de tela de 1993 (320x200, paleta cheia, dither ordenado).
    "doom1993": DoomOptions(),
    # Foto/print mantendo o tamanho: só claridade, tons e paleta.
    "foto": DoomOptions(
        size=None, pixel_size=1, upscale=1, dither="floyd",
        brightness=-4, sector_light=0.12,
    ),
    # Pixel art enxuta de 40 cores, sem dither, grade baixa.
    "doom40": DoomOptions(
        palette="doom40", size=(270, 480), pixel_size=1, upscale=2,
        dither="none", saturation=0.92, sector_light=0.0,
    ),
    # 16 cores, o mais cru: 8 bits de verdade.
    "doom16": DoomOptions(
        palette="doom16", size=(180, 320), pixel_size=1, upscale=3,
        dither="bayer", dither_strength=22, contrast=1.2,
    ),
    # Vertical 9:16 para celular, paleta cheia.
    "vertical": DoomOptions(size=(270, 480), pixel_size=1, upscale=2),
    # Escuro de masmorra: claridade baixa, sombra afundada, setor forte.
    "masmorra": DoomOptions(
        brightness=-22, gamma=1.25, shadows=-30, sector_light=0.55,
        temperature=20, saturation=0.72,
    ),
}

# Apelidos da receita da fábrica (mesmo preset "setor", sem duplicar valores).
PRESET_ALIASES: dict[str, str] = {
    "doom93": "fonte",
    "fonte93": "fonte",
    "v3": "setor",
    "fabrica": "setor",
    "fábrica": "setor",
}


def _resize(image: Image.Image, options: DoomOptions) -> Image.Image:
    if options.size is None:
        result = image
    elif options.fit == "stretch":
        result = image.resize(options.size, Image.Resampling.LANCZOS)
    elif options.fit == "crop":
        result = ImageOps.fit(image, options.size, Image.Resampling.LANCZOS)
    else:  # fit: encaixa dentro da caixa, sem cortar nem esticar
        result = image.copy()
        result.thumbnail(options.size, Image.Resampling.LANCZOS)
    if options.pixel_size > 1:
        w, h = result.size
        small = (max(1, w // options.pixel_size), max(1, h // options.pixel_size))
        result = result.resize(small, Image.Resampling.BOX)
        result = result.resize((small[0] * options.pixel_size,
                                small[1] * options.pixel_size),
                               Image.Resampling.NEAREST)
        # Volta ao tamanho de trabalho para o dither ter grade fina.
        if options.size is not None and options.fit != "fit":
            result = result.resize(options.size, Image.Resampling.NEAREST)
    return result


def _tone(rgb: np.ndarray, options: DoomOptions) -> np.ndarray:
    """Claridade e tons em float 0..255."""
    x = rgb.astype(np.float32)
    # Sombras primeiro: mexe mais onde é escuro.
    if options.shadows:
        weight = 1.0 - (x / 255.0)
        x = x + (options.shadows / 100.0) * 64.0 * weight * weight
    # Claridade (brilho aditivo).
    x = x + (options.brightness / 100.0) * 255.0
    # Gama.
    x = 255.0 * np.power(np.clip(x, 0, 255) / 255.0, options.gamma)
    # Contraste em volta do meio.
    x = (x - 127.5) * options.contrast + 127.5
    # Saturação em volta da luminância.
    if options.saturation != 1.0:
        luma = (0.299 * x[..., 0] + 0.587 * x[..., 1] + 0.114 * x[..., 2])[..., None]
        x = luma + (x - luma) * options.saturation
    # Temperatura: quente empurra R e tira B; frio o contrário.
    if options.temperature:
        t = options.temperature / 100.0
        x[..., 0] *= 1.0 + 0.18 * t
        x[..., 1] *= 1.0 + 0.04 * t
        x[..., 2] *= 1.0 - 0.22 * t
    return np.clip(x, 0, 255)


def _sector_light(rgb: np.ndarray, strength: float) -> np.ndarray:
    if strength <= 0:
        return rgb
    h, w = rgb.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    cx, cy = (w - 1) / 2.0, (h - 1) / 2.0
    dist = np.sqrt(((xx - cx) / max(cx, 1)) ** 2 + ((yy - cy) / max(cy, 1)) ** 2)
    factor = 1.0 - strength * np.clip(dist / np.sqrt(2.0), 0, 1) ** 1.6
    return np.clip(rgb * factor[..., None], 0, 255)


def _luminance(rgb: np.ndarray) -> np.ndarray:
    return 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]


def _source_pipeline(rgb: np.ndarray, small: Image.Image,
                       options: DoomOptions) -> np.ndarray:
    """Etapas da fonte 1993 entre o tom e a quantização.

    Ordem: forma -> teto de branco -> bandas de luz -> oclusão perto de
    linha escura -> setor em degraus -> contorno -> grão em cluster.
    Tudo desligado por padrão: preset antigo não muda um pixel.
    """
    x = rgb
    if options.form_shading:
        blur = np.asarray(
            small.filter(ImageFilter.GaussianBlur(2.0))).astype(np.float32)
        # O borrado precisa passar pelo mesmo tom para a diferença ser forma,
        # não diferença de exposição.
        blur = _tone(blur.astype(np.uint8), options)
        x = np.clip(x + (x - blur) * options.form_shading, 0, 255)
    if options.white_cap < 255:
        lum = _luminance(x)
        x = x * np.minimum(1.0, options.white_cap / np.maximum(lum, 1.0))[..., None]
    if options.light_levels:
        lum = _luminance(x)
        levels = options.light_levels
        band = np.round(lum / 255.0 * (levels - 1)) / (levels - 1) * 255.0
        ratio = np.where(lum > 4, band / np.maximum(lum, 1.0), 1.0)
        x = np.clip(x * ratio[..., None], 0, 255)
    lum = _luminance(x)
    if options.form_shading:
        dark = np.clip((90.0 - lum) / 90.0, 0, 1)
        ao = np.asarray(
            Image.fromarray((dark * 255).astype(np.uint8))
            .filter(ImageFilter.GaussianBlur(1.6))).astype(np.float32) / 255.0
        x = x * (1.0 - 0.28 * ao)[..., None]
    if options.sector_steps:
        h = x.shape[0]
        yv = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
        steps = np.round(yv * 8) / 8
        x = x * (1.03 - 1.6 * options.sector_steps * steps)
    if options.fake_contrast:
        gx0 = np.zeros_like(lum)
        gy0 = np.zeros_like(lum)
        gx0[:, 1:-1] = np.abs(lum[:, 2:] - lum[:, :-2])
        gy0[1:-1] = np.abs(lum[2:] - lum[:-2])
        orient = np.clip((gy0 - gx0) / 110.0, -1, 1)
        x = np.clip(x * (1.0 + 0.18 * options.fake_contrast * orient)[..., None],
                    0, 255)
    if options.edge_darkening:
        gx = np.zeros_like(lum)
        gy = np.zeros_like(lum)
        gx[:, 1:-1] = np.abs(lum[:, 2:] - lum[:, :-2])
        gy[1:-1] = np.abs(lum[2:] - lum[:-2])
        edge = np.clip((gx + gy) / 110.0, 0, 1)
        x = x * (1.0 - options.edge_darkening * edge)[..., None]
    if options.grain and options.light_levels:
        h, w = x.shape[:2]
        yy, xx = np.mgrid[0:h, 0:w]
        cell = (((xx // 2) * 374761393 + (yy // 2) * 668265263) % 1000) / 1000.0 - 0.5
        frac = np.abs((lum / 255.0 * (options.light_levels - 1)) % 1 - 0.5) * 2
        amount = options.grain * (1 - frac) * np.clip(
            1 - np.abs(lum / 255.0 - 0.45) * 1.6, 0, 1)
        x = np.clip(x + (cell * amount)[..., None], 0, 255)
    return np.clip(x, 0, 255)


def _clean_isolated(image: Image.Image) -> Image.Image:
    """Texel sem nenhum vizinho igual vira a cor dominante ao redor."""
    a = np.asarray(image).astype(np.int32)
    if a.shape[0] < 3 or a.shape[1] < 3:
        return image
    center = a[1:-1, 1:-1]
    neighbors = [a[:-2, 1:-1], a[2:, 1:-1], a[1:-1, :-2], a[1:-1, 2:],
                 a[:-2, :-2], a[:-2, 2:], a[2:, :-2], a[2:, 2:]]
    same = np.zeros(center.shape[:2], dtype=np.int32)
    for nb in neighbors:
        same += np.all(nb == center, axis=2)
    isolated = same == 0
    if not isolated.any():
        return image
    out = a.copy()
    # Vizinho dominante simples: o de cima (cluster tende a crescer p/ baixo).
    out[1:-1, 1:-1][isolated] = neighbors[0][isolated]
    return Image.fromarray(out.astype(np.uint8), "RGB")


def _quantize(rgb: np.ndarray, options: DoomOptions) -> Image.Image:
    palette = get_palette(options.palette)
    palette_image = Image.new("P", (1, 1))
    flat: list[int] = []
    for r, g, b in palette:
        flat.extend([r, g, b])
    flat.extend([0] * (768 - len(flat)))
    palette_image.putpalette(flat)

    work = rgb
    if options.dither == "bayer" and options.dither_strength:
        h, w = work.shape[:2]
        tile = np.tile(BAYER4, (h // 4 + 1, w // 4 + 1))[:h, :w]
        work = np.clip(work + tile[..., None] * options.dither_strength, 0, 255)
    image = Image.fromarray(work.astype(np.uint8), "RGB")
    dither = (
        Image.Dither.FLOYDSTEINBERG
        if options.dither == "floyd"
        else Image.Dither.NONE
    )
    quantized = image.quantize(
        colors=len(palette), palette=palette_image, dither=dither
    )
    return quantized.convert("RGB")


def transform_image(image: Image.Image, options: DoomOptions | None = None) -> Image.Image:
    """Transforma uma imagem PIL. Preserva transparência (alfa binário na volta)."""
    options = options or DoomOptions()
    options.validate()
    image = ImageOps.exif_transpose(image)
    alpha = None
    if image.mode in ("RGBA", "LA") or (image.mode == "P" and "transparency" in image.info):
        rgba = image.convert("RGBA")
        alpha = rgba.getchannel("A")
        rgb_image = rgba.convert("RGB")
    else:
        rgb_image = image.convert("RGB")

    original_size = rgb_image.size
    if options.grade:
        scale = options.grade / max(original_size)
        work = (max(1, round(original_size[0] * scale)),
                max(1, round(original_size[1] * scale / options.pixel_aspect)))
        rgb_image = rgb_image.resize(work, Image.Resampling.BOX)
    else:
        rgb_image = _resize(rgb_image, options)
    if alpha is not None:
        alpha = alpha.resize(rgb_image.size, Image.Resampling.NEAREST)

    arr = np.asarray(rgb_image)
    arr = _tone(arr, options)
    arr = _source_pipeline(arr, rgb_image, options)
    arr = _sector_light(arr, options.sector_light)
    result = _quantize(arr, options)
    for _ in range(options.cluster_clean):
        result = _clean_isolated(result)
    if options.grade:
        # Volta ao tamanho de entrada com nearest: texel grande e duro,
        # pixel mais alto que largo quando pixel_aspect > 1.
        result = result.resize(original_size, Image.Resampling.NEAREST)
        if alpha is not None:
            alpha = alpha.resize(original_size, Image.Resampling.NEAREST)

    if options.upscale > 1:
        result = result.resize(
            (result.width * options.upscale, result.height * options.upscale),
            Image.Resampling.NEAREST,
        )
        if alpha is not None:
            alpha = alpha.resize(result.size, Image.Resampling.NEAREST)
    if alpha is not None:
        result = result.convert("RGBA")
        result.putalpha(alpha)
    return result


def transform_file(
    source: str | Path,
    destination: str | Path,
    options: DoomOptions | None = None,
    *,
    overwrite: bool = False,
) -> Path:
    """Transforma um arquivo (foto, print, PNG, JPG, WebP, BMP, GIF...).

    GIF animado: transforma quadro a quadro e mantém duração/loop.
    """
    source, destination = Path(source), Path(destination)
    # Nunca transformar por cima da própria entrada, nem com --force:
    # o original (exemplo/teste aprovado) não é descartável.
    if source.resolve() == destination.resolve():
        raise ValueError(f"destino igual à entrada, recusado: {source}")
    if destination.exists() and not overwrite:
        raise FileExistsError(f"destino já existe (use --force): {destination}")
    options = options or DoomOptions()
    options.validate()  # antes de criar pasta/arquivo qualquer
    destination.parent.mkdir(parents=True, exist_ok=True)

    with Image.open(source) as image:
        frames = getattr(image, "n_frames", 1)
        if frames > 1 and destination.suffix.lower() == ".gif":
            out_frames = []
            durations = []
            for frame in ImageSequence.Iterator(image):
                durations.append(frame.info.get("duration", 100))
                out_frames.append(transform_image(frame.copy(), options))
            out_frames[0].save(
                destination,
                save_all=True,
                append_images=out_frames[1:],
                duration=durations,
                loop=image.info.get("loop", 0),
            )
        else:
            result = transform_image(image.copy(), options)
            if destination.suffix.lower() in (".jpg", ".jpeg") and result.mode == "RGBA":
                background = Image.new("RGB", result.size, (0, 0, 0))
                background.paste(result, mask=result.getchannel("A"))
                result = background
            result.save(destination)
    return destination


def with_preset(name: str, **overrides: object) -> DoomOptions:
    """Preset pelo nome (apelidos v3/fabrica = setor) + ajustes pontuais.

    Override desconhecido ou valor fora da faixa é ValueError na hora,
    não surpresa no meio da transformação.
    """
    if not isinstance(name, str):
        raise ValueError(f"preset desconhecido: {name!r}")
    key = PRESET_ALIASES.get(name.lower(), name.lower())
    if key not in PRESETS:
        opcoes = ", ".join(sorted(PRESETS) + sorted(PRESET_ALIASES))
        raise ValueError(f"preset desconhecido: {name!r} (opções: {opcoes})")
    validos = {f.name for f in fields(DoomOptions)}
    desconhecidos = sorted(set(overrides) - validos)
    if desconhecidos:
        raise ValueError(
            f"opção desconhecida: {', '.join(desconhecidos)} "
            f"(opções: {', '.join(sorted(validos))})"
        )
    # None = "sem opinião" (a CLI passa assim), EXCETO size=None, que é
    # pedido de verdade: manter o tamanho original.
    clean = {k: v for k, v in overrides.items()
             if v is not None or k == "size"}
    options = replace(PRESETS[key], **clean)  # type: ignore[arg-type]
    options.validate()
    return options
