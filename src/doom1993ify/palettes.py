"""Paletas inspiradas no visual de FPS de 1993 (sem assets do jogo original)."""
from __future__ import annotations

RGB = tuple[int, int, int]


def _hex(value: str) -> RGB:
    value = value.lstrip("#")
    return (int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16))


def _ramp(start: RGB, middle: RGB, end: RGB, steps: int) -> list[RGB]:
    """Rampa escuro -> meio -> claro, como as rampas de cor dos jogos de 1993."""
    colors: list[RGB] = []
    half = max(1, steps // 2)
    for i in range(steps):
        if i < half:
            t = i / max(1, half - 1) if half > 1 else 1.0
            a, b = start, middle
        else:
            t = (i - half) / max(1, steps - half - 1) if steps - half > 1 else 1.0
            a, b = middle, end
        colors.append(tuple(round(a[c] + (b[c] - a[c]) * t) for c in range(3)))  # type: ignore[return-value]
    return colors


def _doom1993_palette() -> list[RGB]:
    """256 cores em 8 rampas de 32: cinza, marrom, vermelho, verde,
    azul, laranja/amarelo, pele/rosa e roxo/ciano.

    É uma paleta própria, inspirada nos tons terrosos, escuros e
    saturados só no foco típicos de 1993 — nenhum dado foi extraído
    de nenhum jogo.
    """
    ramps = [
        ((0, 0, 0), (78, 82, 90), (232, 236, 240)),       # cinzas
        ((18, 10, 4), (104, 72, 40), (216, 184, 138)),    # marrons
        ((24, 0, 0), (158, 24, 18), (255, 120, 92)),      # vermelhos/sangue
        ((4, 22, 8), (34, 112, 44), (166, 255, 92)),      # verdes
        ((2, 6, 28), (36, 58, 104), (128, 168, 208)),     # azuis contidos
        ((30, 12, 0), (196, 104, 16), (255, 226, 110)),   # laranja/amarelo
        ((42, 18, 14), (176, 108, 74), (255, 214, 178)),  # pele/rosa
        ((16, 4, 34), (92, 44, 140), (110, 224, 232)),    # roxo/ciano
    ]
    palette: list[RGB] = []
    for start, middle, end in ramps:
        palette.extend(_ramp(start, middle, end, 32))
    # Remove duplicatas mantendo a ordem.
    seen: set[RGB] = set()
    unique: list[RGB] = []
    for color in palette:
        if color not in seen:
            seen.add(color)
            unique.append(color)
    return unique


# Paleta enxuta de 40 cores (8-16 bits, pixel art de respeito):
# fundo frio contido, cor forte só no foco com causa.
DOOM40_HEX = [
    "#050505", "#101216", "#1B1E26", "#2A2E3A", "#3D4356",
    "#5A6378", "#8A93A6", "#C7CEDA", "#E8ECF2", "#FFFFFF",
    "#1A0505", "#3D0A0A", "#6E1212", "#9E1B1B", "#C62F2F",
    "#E05252", "#0B1F14", "#14532D", "#1E7A3C", "#39D353",
    "#A6FF00", "#8FE34A", "#062A33", "#0E4D5C", "#17849B",
    "#7AD1E8", "#2B2103", "#5C4708", "#9C7A12", "#D9B23A",
    "#F2D06B", "#241133", "#3D1D5C", "#5FA83C", "#3A2A1A",
    "#6B4A2F", "#8D5524", "#C68642", "#F2C49B", "#B8A88A",
]

_DOOM16_INDEX = [0, 1, 4, 6, 8, 12, 14, 17, 19, 21, 23, 25, 27, 29, 32, 38]

def _doom93_palette() -> list[RGB]:
    """Paleta própria com a DISTRIBUIÇÃO de 1993 (análise 24/12/2026).

    O erro da paleta antiga era repartir 256 cores em 8 rampas iguais:
    azul/roxo/ciano demais, marrom de menos, e branco puro no topo.
    Nas imagens-fonte de 1993 a massa é cinza + marrom + vermelho +
    verde + pele/laranja; azul/roxo/ciano são minoria contida e quase
    não há branco limpo (o topo do cinza é cinza claro quente).
    Nenhum valor foi extraído de jogo nenhum — só a proporção.
    """
    ramps = [
        ((0, 0, 0), (72, 72, 72), (205, 205, 200), 32),       # cinzas
        ((16, 8, 4), (96, 62, 34), (205, 168, 120), 40),      # marrons
        ((24, 0, 0), (150, 24, 16), (255, 110, 70), 32),      # vermelhos
        ((4, 20, 6), (30, 96, 36), (150, 220, 80), 32),       # verdes
        ((36, 16, 10), (168, 96, 62), (255, 205, 160), 32),   # pele/laranja
        ((28, 18, 0), (170, 120, 24), (255, 225, 120), 24),   # amarelos
        ((4, 8, 28), (32, 52, 96), (110, 150, 190), 16),      # azuis contidos
        ((18, 4, 28), (84, 36, 110), (190, 110, 180), 16),    # roxo/rosa
        ((0, 24, 28), (16, 92, 96), (110, 210, 200), 16),     # ciano contido
        ((10, 10, 12), (120, 110, 96), (120, 110, 96), 16),   # cinza quente
    ]
    palette: list[RGB] = []
    for start, middle, end, steps in ramps:
        if middle == end:
            palette.extend(
                tuple(round(start[c] + (end[c] - start[c]) * i / (steps - 1))
                      for c in range(3))  # type: ignore[arg-type]
                for i in range(steps)
            )
        else:
            palette.extend(_ramp(start, middle, end, steps))
    seen: set[RGB] = set()
    unique: list[RGB] = []
    for color in palette:
        if color not in seen:
            seen.add(color)
            unique.append(color)
    return unique


PALETTES: dict[str, list[RGB]] = {
    "doom93": _doom93_palette(),
    "doom1993": _doom1993_palette(),
    "doom40": [_hex(h) for h in DOOM40_HEX],
    "doom16": [_hex(DOOM40_HEX[i]) for i in _DOOM16_INDEX],
}

ALIASES = {
    "fonte": "doom93",
    "1993": "doom1993",
    "256": "doom1993",
    "40": "doom40",
    "16": "doom16",
}


def get_palette(name: str) -> list[RGB]:
    if not isinstance(name, str):
        raise ValueError(f"paleta desconhecida: {name!r}")
    key = ALIASES.get(name.lower(), name.lower())
    if key not in PALETTES:
        raise ValueError(
            f"paleta desconhecida: {name!r} (opções: {', '.join(sorted(PALETTES))})"
        )
    return PALETTES[key]
