import tempfile
import unittest
from pathlib import Path
from unittest.mock import call, patch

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
