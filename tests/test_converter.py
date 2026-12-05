import tempfile
import unittest
from pathlib import Path
from unittest.mock import call, patch

from pxr import Usd, UsdShade

from scripts import converter


class OcclusionExportTests(unittest.TestCase):
    def test_metallic_occlusion(self):
        self.assert_occlusion_export(
            converter.export_metallic,
            albedo_path="albedo.png",
            metallic_path="metallic.png",
        )

    def test_specular_occlusion(self):
        self.assert_occlusion_export(
            converter.export_specular,
            diffuse_path="diffuse.png",
            specular_path="specular.png",
        )

    def assert_occlusion_export(self, exporter, **workflow_paths):
        with tempfile.TemporaryDirectory() as temp_dir:
            directory = Path(temp_dir)
            existing = directory / "occlusion.png"
            existing.touch()
            cases = (
                ("omitted", None, []),  # argparse supplies None when --occlusion is omitted.
                ("missing", str(directory / "missing.png"), []),
                ("directory", str(directory), []),
                ("file", str(existing), [call(str(existing), "textures/occlusion.png")]),
            )
            for case, path, expected in cases:
                with self.subTest(case=case), patch.object(
                    converter.Sdf.ZipFileWriter, "CreateNew"
                ) as create_writer:
                    writer = create_writer.return_value
                    exporter(
                        base_name="model",
                        texture_format="png",
                        normal_path="normal.png",
                        roughness_path="roughness.png",
                        occlusion_path=path,
                        **workflow_paths,
                    )

                    writer.Save.assert_called_once_with()
                    occlusion_calls = [
                        entry for entry in writer.AddFile.call_args_list
                        if entry.args[1] == "textures/occlusion.png"
                    ]
                    self.assertEqual(occlusion_calls, expected)


class OcclusionMaterialTests(unittest.TestCase):
    def test_occlusion_connection_requires_an_existing_file(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            directory = Path(temp_dir)
            existing = directory / "occlusion.png"
            existing.touch()
            cases = (
                (None, False),
                (str(directory / "missing.png"), False),
                (str(directory), False),
                (str(existing), True),
            )
            for metallic in (False, True):
                for path, has_texture in cases:
                    with self.subTest(metallic=metallic, path=path):
                        stage = Usd.Stage.CreateInMemory()
                        converter.gen_material(stage, "png", metallic, path)

                        shader = UsdShade.Shader.Get(stage, converter.SHADER)
                        texture = UsdShade.Shader.Get(stage, converter.OCCLUSION)
                        occlusion = shader.GetInput("occlusion")
                        self.assertEqual(bool(texture), has_texture)
                        self.assertEqual(bool(occlusion), has_texture)
                        if has_texture:
                            source, channel, _ = occlusion.GetConnectedSource()
                            self.assertEqual(source.GetPrim().GetPath(), converter.OCCLUSION)
                            self.assertEqual(channel, "r")
                            self.assertEqual(texture.GetInput("file").Get().path, "textures/occlusion.png")


class TextureColorSpaceTests(unittest.TestCase):
    def test_only_data_maps_override_the_default_color_space(self):
        workflows = (
            (False, (converter.NORMAL, converter.ROUGHNESS), (converter.DIFFUSE, converter.SPECULAR)),
            (True, (converter.NORMAL, converter.ROUGHNESS, converter.METALLIC), (converter.ALBEDO,)),
        )
        for metallic, data_maps, color_maps in workflows:
            stage = Usd.Stage.CreateInMemory()
            converter.gen_material(stage, "png", metallic)

            for path in data_maps + color_maps:
                with self.subTest(metallic=metallic, path=str(path)):
                    texture = UsdShade.Shader.Get(stage, path)
                    self.assertTrue(texture)
                    color_space = texture.GetInput("sourceColorSpace")
                    if path in data_maps:
                        self.assertTrue(color_space)
                        self.assertEqual(color_space.Get(), "raw")
                    else:
                        self.assertFalse(color_space)
