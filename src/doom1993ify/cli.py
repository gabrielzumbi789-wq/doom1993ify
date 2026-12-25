"""Linha de comando do doom1993ify (português primeiro, inglês aceito)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .core import PRESET_ALIASES, PRESETS, transform_file, with_preset
from .palettes import PALETTES
from .video import VIDEO_EXTENSIONS, transform_video

EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".tif", ".tiff"}


def _size(value: str) -> tuple[int, int] | None:
    if value.lower() in ("original", "none", "manter"):
        return None
    try:
        w, h = value.lower().split("x")
        size = int(w), int(h)
        if size[0] < 1 or size[1] < 1:
            raise ValueError("tamanho não positivo")
        return size
    except ValueError:
        raise argparse.ArgumentTypeError(
            "tamanho deve ser LARGURAxALTURA (ex.: 320x200) ou 'original'"
        ) from None


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="doom1993ify",
        description=(
            "Transforma qualquer imagem (foto, print, desenho) mudando a "
            "claridade e os tons para parecer FPS de 1993 estilo Doom."
        ),
    )
    parser.add_argument("entrada", nargs="?", help="imagem ou pasta de imagens")
    parser.add_argument("-o", "--saida", "--output", dest="saida",
                        help="arquivo ou pasta de saída (padrão: nome-doom1993.png)")
    parser.add_argument(
        "--preset", default="fonte",
        choices=sorted(PRESETS) + sorted(PRESET_ALIASES),
        help="preset: %(choices)s (padrão: fonte, a fonte 1993; "
             "setor/v3/fabrica = receita da fábrica)")
    parser.add_argument("--paleta", "--palette", dest="palette",
                        choices=sorted(PALETTES), help="paleta de cores")
    parser.add_argument("--claridade", "--brightness", dest="brightness",
                        type=float, help="claridade -100..100 (negativo escurece)")
    parser.add_argument("--gama", "--gamma", dest="gamma", type=float,
                        help="gama dos meios-tons (1.0 = igual)")
    parser.add_argument("--contraste", "--contrast", dest="contrast",
                        type=float, help="contraste (1.0 = igual)")
    parser.add_argument("--saturacao", "--saturation", dest="saturation",
                        type=float, help="saturação dos tons (1.0 = igual)")
    parser.add_argument("--temperatura", "--temperature", dest="temperature",
                        type=float, help="tom -100 frio .. +100 quente")
    parser.add_argument("--sombras", "--shadows", dest="shadows", type=float,
                        help="sombras -100 afunda .. +100 levanta")
    parser.add_argument("--luz-setor", "--sector-light", dest="sector_light",
                        type=float, help="escurecer bordas 0..1 (luz de setor)")
    parser.add_argument("--dither", choices=["none", "bayer", "floyd"],
                        help="dither: none, bayer (ordenado) ou floyd (foto)")
    parser.add_argument("--pixel", "--pixel-size", dest="pixel_size", type=int,
                        help="tamanho do pixel (1 = desligado)")
    parser.add_argument("--tamanho", "--size", dest="size", type=_size,
                        help="LARGURAxALTURA (ex.: 320x200) ou 'original'")
    parser.add_argument("--encaixe", "--fit", dest="fit",
                        choices=["fit", "crop", "stretch"],
                        help="fit encaixa, crop corta, stretch estica")
    parser.add_argument("--ampliar", "--upscale", dest="upscale", type=int,
                        help="ampliação final por inteiro, sem borrão")
    parser.add_argument("--force", "--forcar", action="store_true",
                        help="sobrescrever a saída se já existir")
    parser.add_argument("--grade", dest="grade", type=int,
                        help="grade interna em texels, maior lado (ex.: 160)")
    parser.add_argument("--pixel-aspect", dest="pixel_aspect", type=float,
                        help="pixel mais alto que largo (1.2 = tela 320x200)")
    parser.add_argument("--niveis-luz", "--light-levels", dest="light_levels",
                        type=int, help="bandas de luz tipo colormap (0 ou 2..32)")
    parser.add_argument("--teto-branco", "--white-cap", dest="white_cap",
                        type=float, help="teto de luminância (branco limpo fora)")
    parser.add_argument("--forma", "--form-shading", dest="form_shading",
                        type=float, help="sombreado de forma de sprite 0..1")
    parser.add_argument("--contorno", "--edge-darkening", dest="edge_darkening",
                        type=float, help="contorno escuro de 1 texel 0..1")
    parser.add_argument("--grao", "--grain", dest="grain", type=float,
                        help="grão em cluster nos meios-tons")
    parser.add_argument("--degraus-setor", "--sector-steps",
                        dest="sector_steps", type=float,
                        help="luz de setor em degraus 0..1")
    parser.add_argument("--cluster", dest="cluster_clean", type=int,
                        help="passadas de limpeza de texel isolado")
    parser.add_argument("--fake-contrast", dest="fake_contrast", type=float,
                        help="luz por orientação de borda 0..1")
    parser.add_argument("--relatorio", "--report", action="store_true",
                        help="imprimir relatório JSON do que foi feito")
    parser.add_argument("--listar-presets", action="store_true",
                        help="listar presets e sair")
    return parser


def _default_output(source: Path) -> Path:
    if source.suffix.lower() in VIDEO_EXTENSIONS:
        suffix = ".mp4"
    else:
        suffix = ".gif" if source.suffix.lower() == ".gif" else ".png"
    return source.with_name(f"{source.stem}-doom1993{suffix}")


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.listar_presets:
        for name, preset in sorted(PRESETS.items()):
            print(f"{name}: paleta={preset.palette} tamanho={preset.size} "
                  f"claridade={preset.brightness} sombras={preset.shadows} "
                  f"luz-setor={preset.sector_light} dither={preset.dither}")
        print("apelidos: doom93/fonte93 = fonte; v3/fabrica = setor")
        print("aviso: os demais presets aplicam saturação/dither/luz na "
              "imagem inteira; em peça da fábrica prefira setor ou doom40 "
              "e confira o fundo branco claro.")
        return 0
    if not args.entrada:
        build_parser().print_help()
        return 2

    overrides = {
        key: getattr(args, key)
        for key in ("palette", "brightness", "gamma", "contrast", "saturation",
                    "temperature", "shadows", "sector_light", "dither",
                    "pixel_size", "size", "fit", "upscale", "grade",
                    "pixel_aspect", "light_levels", "white_cap",
                    "form_shading", "edge_darkening", "grain", "sector_steps",
                    "cluster_clean", "fake_contrast")
    }
    # --tamanho original vira None de verdade (não é "sem opinião").
    try:
        options = with_preset(args.preset, **overrides)
    except ValueError as exc:
        print(f"erro: {exc}", file=sys.stderr)
        return 2
    tokens = argv if argv is not None else sys.argv[1:]
    if args.size is None and ("--tamanho" in tokens or "--size" in tokens):
        options.size = None

    source = Path(args.entrada)
    jobs: list[tuple[Path, Path]] = []
    if source.is_dir():
        out_dir = Path(args.saida) if args.saida else source / "doom1993"
        for item in sorted(source.iterdir()):
            if item.is_file() and item.suffix.lower() in EXTENSIONS | VIDEO_EXTENSIONS:
                suffix = (".mp4" if item.suffix.lower() in VIDEO_EXTENSIONS
                          else ".gif" if item.suffix.lower() == ".gif" else ".png")
                jobs.append((item, out_dir / f"{item.stem}-doom1993{suffix}"))
        if not jobs:
            print(f"nenhuma imagem encontrada em {source}", file=sys.stderr)
            return 1
    elif source.is_file():
        jobs.append((source, Path(args.saida) if args.saida else _default_output(source)))
    else:
        print(f"entrada não encontrada: {source}", file=sys.stderr)
        return 1

    done = []
    failures = 0
    for src, dst in jobs:
        try:
            if src.suffix.lower() in VIDEO_EXTENSIONS:
                info = transform_video(src, dst, options, overwrite=args.force)
                print(f"video: {info['quadros']} quadros, "
                      f"audio copiado={info['audio_copiado']}")
            else:
                transform_file(src, dst, options, overwrite=args.force)
        except (FileExistsError, ValueError, OSError, RuntimeError) as exc:
            # Um arquivo ruim/existente não cancela o lote inteiro.
            print(f"erro em {src}: {exc}", file=sys.stderr)
            failures += 1
            continue
        done.append({"entrada": str(src), "saida": str(dst)})
        print(f"{src} -> {dst}")

    if args.relatorio:
        print(json.dumps(
            {"preset": args.preset, "opcoes": vars(options),
             "arquivos": done, "falhas": failures},
            ensure_ascii=False, indent=2, default=str,
        ))
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
