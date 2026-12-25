# doom1993ify

Transforma **qualquer imagem** — foto, print, desenho, sprite — mudando a
**claridade e os tons** para parecer um FPS de 1993 estilo Doom:
paleta limitada, dither ordenado, sombra afundada, tom quente terroso
e luz de setor escurecendo as bordas.

![antes e depois](examples/antes-depois.svg)

> Projeto de fã, sem nenhum asset, paleta extraída ou código de nenhum
> jogo. As paletas são próprias, inspiradas nos tons da época.
> Doom é marca da id Software; este projeto não é afiliado a ela.

## Instalação

```bash
pip install .
# ou, direto do GitHub:
pip install git+https://github.com/gabrielzumbi789-wq/doom1993ify.git
```

Requer Python 3.10+, Pillow e NumPy (instalados junto).

## Uso rápido

```bash
# O padrão (preset fonte): grade de 160 texels, pixel 1,2x mais alto,
# paleta com distribuição de 1993, luz em bandas, sem branco limpo
doom1993ify foto.jpg

# Vídeo inteiro, mesmo tempo e mesmo áudio (copiado, sem re-encode)
doom1993ify video.mp4

# Foto/print mantendo o tamanho, só claridade e tons
doom1993ify print.png --preset foto

# Mais escuro e quente, do seu jeito
doom1993ify foto.jpg --claridade -25 --temperatura 40 --sombras -30

# Pixel art enxuta de 40 cores, vertical para celular
doom1993ify desenho.png --preset doom40

# Receita v3 aprovada da fábrica (paleta doom40, claridade -16,
# sombras -25, luz de setor 0,35, dither Bayer, pixel 2, tamanho original)
doom1993ify sprite.png --preset setor

# Uma pasta inteira de uma vez (vai para prints/doom1993/)
doom1993ify prints/

# Saída com nome escolhido
doom1993ify foto.jpg -o foto-doom.png --force
```

Sem instalar, a partir do código-fonte:

```bash
PYTHONPATH=src python3 -m doom1993ify foto.jpg
```

## Presets

| Preset | Para quê |
|---|---|
| `fonte` | **Fonte 1993 (padrão, apelido `doom93`)**: grade 160 texels, pixel 1,2x mais alto, paleta `doom93` (distribuição de 93: marrom/cinza/vermelho dominam, azul é minoria, sem branco puro), luz em 12 bandas tipo colormap, teto de branco, forma/contorno de sprite digitizado, grão em cluster, setor em degraus, fake contrast, limpeza de texel isolado. Sem dither: o motor de 93 não fazia dither na renderização |
| `setor` | **Receita v3 da fábrica** (apelidos `v3`/`fabrica`): paleta doom40, claridade −16, sombras −25, luz de setor 0,35, dither Bayer, pixel 2, tamanho original |
| `doom1993` | Padrão: tela 320×200, paleta cheia (≤256 cores), dither Bayer |
| `foto` | Mantém o tamanho; só claridade/tons/paleta, dither Floyd–Steinberg |
| `doom40` | Pixel art de 40 cores, 270×480, sem dither |
| `doom16` | 16 cores, o mais cru (8 bits), 180×320 |
| `vertical` | 270×480 (9:16) com a paleta cheia |
| `masmorra` | Escuro: claridade baixa, sombra afundada, luz de setor forte |

> **Aviso — presets globais × peça da fábrica:** `doom1993`, `foto`,
> `vertical`, `masmorra` e `doom16` aplicam saturação, dither e luz de
> setor na imagem **inteira** (grade global). Em peça publicável da
> fábrica isso já virou "saturado"/"fumaça" reprovado. Para a fábrica,
> use `setor` (receita v3 aprovada) ou `doom40` — e confira o fundo:
> fundo branco claro continua denunciando (nas referências Doom a
> luminância mediana é ~0,20, ~60% dos pixels são escuros e branco
> limpo quase não existe). Nenhum preset troca o fundo seletivamente
> nem apaga o sujeito; escurecer global forte demais também reprova
> (o personagem some no preto).

## Claridade e tons (as opções principais)

| Opção | Efeito |
|---|---|
| `--claridade -100..100` | Brilho geral. Negativo escurece, positivo clareia |
| `--gama 1.0` | Meios-tons: menor clareia, maior escurece |
| `--contraste 1.0` | Contraste (1.14 = +14%) |
| `--saturacao 1.0` | Força das cores (0.84 = tons contidos de 1993) |
| `--temperatura -100..100` | Tom frio (azul) ↔ quente (marrom/laranja) |
| `--sombras -100..100` | Afunda ou levanta só as partes escuras |
| `--luz-setor 0..1` | Escurece as bordas, centro aceso (luz de setor) |

## Outras opções

| Opção | Efeito |
|---|---|
| `--paleta doom93\|doom1993\|doom40\|doom16` | Paleta de cores |
| `--grade N` | Grade interna em texels, maior lado (160 = texel grande de fonte) |
| `--pixel-aspect 1.2` | Pixel mais alto que largo (tela 320×200 em 4:3) |
| `--niveis-luz 12` | Bandas de luz tipo colormap (0 desliga, 2–32) |
| `--teto-branco 172` | Teto de luminância: branco limpo fora |
| `--forma 0.65` / `--contorno 0.45` | Sombreado de forma e contorno de sprite |
| `--grao 8` / `--cluster 1` | Grão em cluster e limpeza de texel isolado |
| `--degraus-setor 0.2` / `--fake-contrast 0.35` | Setor em degraus e luz por orientação |
| `--dither none\|bayer\|floyd` | Tipo de dither |
| `--pixel N` | Tamanho do pixel (pixelação) |
| `--tamanho 320x200` ou `--tamanho original` | Tamanho de trabalho |
| `--encaixe fit\|crop\|stretch` | Encaixar, cortar ou esticar |
| `--ampliar N` | Ampliação final por inteiro, sem borrão (nearest) |
| `--relatorio` | Imprime relatório JSON do que foi feito |
| `--force` | Sobrescreve a saída se já existir |

Todas as opções também aceitam o nome em inglês
(`--brightness`, `--temperature`, `--size`...).

Formatos de entrada: PNG, JPG, WebP, BMP, TIFF, GIF e vídeo
(MP4, MOV, MKV, WebM — vídeo inteiro, mesmo tempo/fps, áudio copiado
sem re-encode; precisa de ffmpeg instalado).
(GIF animado é transformado quadro a quadro, mantendo duração e loop,
quando a saída também é `.gif`; para PNG/JPG sai o primeiro quadro).
Transparência é preservada. Foto de celular com EXIF é endireitada
automaticamente.

## Como funciona

A ordem importa, e é sempre esta:

1. grade interna de texels (preset `fonte`) ou redimensionar/pixelar;
2. **claridade e tons** (brilho, gama, contraste, saturação, temperatura, sombras);
3. forma de sprite, teto de branco, **bandas de luz**, setor em
   degraus, fake contrast, contorno e grão em cluster;
4. **quantizar na paleta por último** — nenhum efeito depois,
   senão nascem cores fora da paleta;
5. limpeza de texel isolado e volta com nearest, sem borrão.

## Uso como biblioteca

```python
from doom1993ify import transform_file, with_preset

transform_file("foto.jpg", "foto-doom.png", with_preset("doom1993", brightness=-20))
# Receita da fábrica: with_preset("setor")  # ou "v3" / "fabrica"
```

## Testes

```bash
python3 -m unittest discover -s tests -v
```

## Licença

MIT — veja [LICENSE](LICENSE). Use, modifique e compartilhe.
