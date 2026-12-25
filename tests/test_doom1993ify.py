import contextlib
import io
import math
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import numpy as np
from PIL import Image

from doom1993ify import DoomOptions, transform_file, transform_image, with_preset
from doom1993ify.cli import main
from doom1993ify.palettes import PALETTES, get_palette


def gradient(w=160, h=100):
    x = np.linspace(0, 255, w, dtype=np.float32)
    y = np.linspace(0, 255, h, dtype=np.float32)
    arr = np.zeros((h, w, 3), dtype=np.uint8)
    arr[..., 0] = x[None, :]
    arr[..., 1] = y[:, None]
    arr[..., 2] = 128
    return Image.fromarray(arr, "RGB")


class TestPaletas(unittest.TestCase):
    def test_tamanhos(self):
        self.assertLessEqual(len(PALETTES["doom1993"]), 256)
        self.assertGreater(len(PALETTES["doom1993"]), 200)
        self.assertEqual(len(PALETTES["doom40"]), 40)
        self.assertEqual(len(PALETTES["doom16"]), 16)

    def test_doom16_subconjunto_doom40(self):
        self.assertTrue(set(PALETTES["doom16"]) <= set(PALETTES["doom40"]))

    def test_paleta_desconhecida(self):
        with self.assertRaises(ValueError):
            get_palette("nao-existe")
        with self.assertRaises(ValueError):
            get_palette(None)


class TestTransformacao(unittest.TestCase):
    def test_saida_so_usa_cores_da_paleta(self):
        out = transform_image(gradient(), with_preset("doom40"))
        colors = set(out.convert("RGB").getdata())
        self.assertTrue(colors <= set(PALETTES["doom40"]))

    def test_claridade_escurece_e_clareia(self):
        base = gradient()
        escura = transform_image(base, DoomOptions(
            size=None, pixel_size=1, upscale=1, brightness=-40,
            sector_light=0, dither="none"))
        clara = transform_image(base, DoomOptions(
            size=None, pixel_size=1, upscale=1, brightness=40,
            sector_light=0, dither="none"))
        media = lambda im: float(np.asarray(im.convert("L"), dtype=float).mean())
        self.assertLess(media(escura), media(clara))

    def test_temperatura_quente_sobe_vermelho(self):
        base = Image.new("RGB", (40, 40), (120, 120, 120))
        quente = transform_image(base, DoomOptions(
            size=None, pixel_size=1, upscale=1, temperature=100,
            brightness=0, gamma=1, contrast=1, saturation=1,
            shadows=0, sector_light=0, dither="none"))
        r, _, b = quente.getpixel((20, 20))
        self.assertGreater(r, b)

    def test_tamanho_e_ampliacao_inteira(self):
        out = transform_image(gradient(640, 400), DoomOptions())
        # 320x200 de trabalho, pixel 2, upscale 3 => 960x600 sem borrão.
        self.assertEqual(out.size, (960, 600))

    def test_transparencia_preservada(self):
        img = Image.new("RGBA", (60, 60), (200, 40, 40, 0))
        out = transform_image(img, with_preset("foto"))
        self.assertEqual(out.mode, "RGBA")
        self.assertEqual(out.getchannel("A").getextrema(), (0, 0))

    def test_opcao_invalida(self):
        with self.assertRaises(ValueError):
            transform_image(gradient(), DoomOptions(brightness=500))

    def test_validacao_dura(self):
        for options in (
            DoomOptions(dither_strength=-1),
            DoomOptions(dither_strength=math.nan),
            DoomOptions(brightness=math.inf),
            DoomOptions(pixel_size=0),
            DoomOptions(pixel_size=2.5),
            DoomOptions(upscale=True),
            DoomOptions(size=(320,)),
            DoomOptions(size=(320, 0)),
            DoomOptions(size="320x200"),
        ):
            with self.assertRaises(ValueError):
                options.validate()

    def test_preset_setor_receita_v3(self):
        # Receita v3 aprovada: doom40, -16, sombras -25, setor 0,35,
        # Bayer, pixel 2, tamanho original, sem ampliação.
        setor = with_preset("setor")
        self.assertEqual(
            (setor.palette, setor.brightness, setor.shadows,
             setor.sector_light, setor.dither, setor.pixel_size,
             setor.size, setor.upscale),
            ("doom40", -16, -25, 0.35, "bayer", 2, None, 1),
        )
        self.assertEqual(with_preset("v3"), setor)
        self.assertEqual(with_preset("fabrica"), setor)
        out = transform_image(gradient(160, 100), setor)
        self.assertEqual(out.size, (160, 100))
        self.assertTrue(
            set(out.convert("RGB").getdata()) <= set(PALETTES["doom40"]))

    def test_with_preset_erros_claros(self):
        with self.assertRaises(ValueError):
            with_preset("nao-existe")
        with self.assertRaises(ValueError):
            with_preset("setor", brilho=-10)  # nome errado não passa calado
        with self.assertRaises(ValueError):
            with_preset("setor", brightness=500)
        # size=None é pedido (tamanho original), não "sem opinião".
        self.assertIsNone(with_preset("doom40", size=None).size)
        self.assertEqual(with_preset("doom40", brightness=None).brightness,
                         with_preset("doom40").brightness)


class TestArquivosECli(unittest.TestCase):
    def test_arquivo_e_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "foto.jpg"
            gradient().save(src)
            dst = Path(tmp) / "saida.png"
            transform_file(src, dst, with_preset("foto"))
            self.assertTrue(dst.exists())
            with self.assertRaises(FileExistsError):
                transform_file(src, dst, with_preset("foto"))
            codigo = main([str(src), "-o", str(Path(tmp) / "cli.png"),
                           "--preset", "doom40", "--claridade", "-20"])
            self.assertEqual(codigo, 0)

    def test_lote_pasta(self):
        with tempfile.TemporaryDirectory() as tmp:
            pasta = Path(tmp) / "prints"
            pasta.mkdir()
            gradient().save(pasta / "a.png")
            gradient().save(pasta / "b.png")
            codigo = main([str(pasta), "--preset", "foto"])
            self.assertEqual(codigo, 0)
            self.assertTrue((pasta / "doom1993" / "a-doom1993.png").exists())
            self.assertTrue((pasta / "doom1993" / "b-doom1993.png").exists())

    def test_nao_sobrescreve_a_propria_entrada(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "original.png"
            gradient().save(src)
            antes = src.read_bytes()
            with self.assertRaises(ValueError):
                transform_file(src, src, with_preset("setor"), overwrite=True)
            self.assertEqual(src.read_bytes(), antes)

    def test_cli_valor_invalido_sem_traceback(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "foto.png"
            gradient().save(src)
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(
                    main([str(src), "--preset", "setor",
                          "--claridade", "500"]), 2)
                # argparse recusa tamanho inválido com exit 2 (sem traceback
                # para quem usa no terminal; SystemExit aqui é o esperado).
                with self.assertRaises(SystemExit) as ctx:
                    main([str(src), "--tamanho", "0x200"])
                self.assertEqual(ctx.exception.code, 2)

    def test_cli_lote_continua_apos_falha(self):
        with tempfile.TemporaryDirectory() as tmp:
            pasta = Path(tmp) / "prints"
            pasta.mkdir()
            gradient().save(pasta / "a.png")
            gradient().save(pasta / "b.png")
            (pasta / "doom1993").mkdir()
            gradient().save(pasta / "doom1993" / "a-doom1993.png")
            with contextlib.redirect_stderr(io.StringIO()):
                codigo = main([str(pasta), "--preset", "foto"])
            self.assertEqual(codigo, 1)  # a já existia...
            # ...mas b foi transformado mesmo assim.
            self.assertTrue((pasta / "doom1993" / "b-doom1993.png").exists())

    def test_cli_listar_presets_mostra_setor_e_aviso(self):
        saida = io.StringIO()
        with contextlib.redirect_stdout(saida):
            self.assertEqual(main(["--listar-presets"]), 0)
        texto = saida.getvalue()
        self.assertIn("setor:", texto)
        self.assertIn("v3/fabrica = setor", texto)
        self.assertIn("aviso:", texto)


if __name__ == "__main__":
    unittest.main()


class TestFonte93(unittest.TestCase):
    def test_paleta_doom93_distribuicao(self):
        pal = PALETTES["doom93"]
        self.assertLessEqual(len(pal), 256)
        self.assertGreater(len(pal), 200)
        # Sem branco puro: o topo é cinza claro, como na fonte.
        self.assertNotIn((255, 255, 255), pal)

    def test_preset_fonte_grade_e_paleta(self):
        fonte = with_preset("fonte")
        self.assertEqual(with_preset("doom93"), fonte)
        self.assertEqual((fonte.palette, fonte.grade, fonte.light_levels),
                         ("doom93", 160, 12))
        out = transform_image(gradient(720, 720), fonte)
        self.assertEqual(out.size, (720, 720))  # volta ao tamanho original
        self.assertTrue(
            set(out.convert("RGB").getdata()) <= set(PALETTES["doom93"]))

    def test_fonte_teto_branco_e_bandas(self):
        branco = Image.new("RGB", (200, 200), (255, 255, 255))
        out = transform_image(branco, with_preset("fonte"))
        self.assertLess(float(np.asarray(out.convert("L"), dtype=float).max()), 220)

    def test_fonte_validacao(self):
        for options in (DoomOptions(grade=-1), DoomOptions(light_levels=1),
                        DoomOptions(white_cap=10), DoomOptions(grain=99),
                        DoomOptions(cluster_clean=-1)):
            with self.assertRaises(ValueError):
                options.validate()

    def test_video_mesmo_tempo_e_audio(self):
        import shutil
        import subprocess
        if not shutil.which("ffmpeg"):
            self.skipTest("sem ffmpeg")
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "in.mp4"
            dst = Path(tmp) / "out.mp4"
            subprocess.run(
                ["ffmpeg", "-v", "error", "-f", "lavfi",
                 "-i", "testsrc=size=160x120:rate=10:duration=1",
                 "-f", "lavfi", "-i", "sine=frequency=440:duration=1",
                 "-c:v", "libx264", "-c:a", "aac", "-shortest", str(src)],
                check=True, timeout=60)
            codigo = main([str(src), "-o", str(dst), "--preset", "fonte"])
            self.assertEqual(codigo, 0)
            self.assertTrue(dst.exists())
