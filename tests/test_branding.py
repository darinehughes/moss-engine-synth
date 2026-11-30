"""Window branding through mocks and icon verification through Pillow only."""
import ctypes as ct
import hashlib
import importlib
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace
import tempfile
import tkinter as tk
import unittest
from unittest.mock import Mock, patch
import xml.etree.ElementTree as ET

from PIL import Image
from synth_workshop import branding


APP_ROOT = Path(__file__).resolve().parents[1]


class WindowBrandingTests(unittest.TestCase):
    def test_unwritable_data_error_is_explained_and_window_is_closed(self):
        from synth_workshop import ui
        root = SimpleNamespace(mainloop=Mock(), destroy=Mock())
        with patch.object(ui, 'set_app_user_model_id'), patch.object(ui.tk, 'Tk', return_value=root), \
                patch.object(ui, 'apply_window_icon'), \
                patch.object(ui, 'Workshop', side_effect=OSError('Choose a writable --data-dir')), \
                patch.object(ui.messagebox, 'showerror') as error:
            result = ui.main()
        self.assertEqual(result, 1)
        error.assert_called_once_with('MES could not start', 'Choose a writable --data-dir', parent=root)
        root.mainloop.assert_not_called()
        root.destroy.assert_called_once_with()

    def test_main_sets_identity_before_tk_then_applies_icon_before_workshop(self):
        from synth_workshop import ui
        order = []
        root = SimpleNamespace(mainloop=Mock(side_effect=lambda: order.append('mainloop')))
        def make_root():
            order.append('Tk')
            return root
        with patch.object(ui, 'set_app_user_model_id', side_effect=lambda: order.append('identity')) as identity, \
                patch.object(ui.tk, 'Tk', side_effect=make_root) as constructor, \
                patch.object(ui, 'apply_window_icon', side_effect=lambda window: order.append('icon')) as icon, \
                patch.object(ui, 'Workshop', side_effect=lambda *args, **kwargs: order.append('Workshop')) as workshop:
            ui.main(silent=True, data_dir='portable-test-data')
        self.assertEqual(order, ['identity', 'Tk', 'icon', 'Workshop', 'mainloop'])
        identity.assert_called_once_with()
        constructor.assert_called_once_with()
        icon.assert_called_once_with(root)
        workshop.assert_called_once_with(root, silent=True, data_dir='portable-test-data')
        root.mainloop.assert_called_once_with()

    def test_import_does_not_load_shell_or_create_tk(self):
        with patch.object(ct, 'WinDLL', create=True, side_effect=AssertionError('No native shell access')), \
                patch.object(tk, 'Tk', side_effect=AssertionError('No window creation')):
            importlib.reload(branding)

    def test_process_identity_is_explicit_and_uses_fixed_width_hresult(self):
        function = Mock(return_value=0)
        shell = SimpleNamespace(SetCurrentProcessExplicitAppUserModelID=function)
        with patch.object(branding.os, 'name', 'nt'), patch.object(ct, 'WinDLL', create=True, return_value=shell) as loader:
            self.assertTrue(branding.set_app_user_model_id())
        loader.assert_called_once_with('shell32.dll')
        function.assert_called_once_with('MossEngineSynth.Desktop')
        self.assertEqual(function.argtypes, [ct.c_wchar_p])
        self.assertIs(function.restype, ct.c_int32)

    def test_process_identity_fallback_never_blocks_application_start(self):
        with patch.object(branding.os, 'name', 'posix'), patch.object(ct, 'WinDLL', create=True) as loader:
            self.assertFalse(branding.set_app_user_model_id())
            loader.assert_not_called()
        for result in (-2147024809, -1):
            shell = SimpleNamespace(SetCurrentProcessExplicitAppUserModelID=Mock(return_value=result))
            with patch.object(branding.os, 'name', 'nt'), patch.object(ct, 'WinDLL', create=True, return_value=shell):
                self.assertFalse(branding.set_app_user_model_id())
        with patch.object(branding.os, 'name', 'nt'), patch.object(ct, 'WinDLL', create=True, side_effect=OSError('API unavailable')):
            self.assertFalse(branding.set_app_user_model_id())

    def test_existing_window_gets_icons_and_retains_photo_reference(self):
        root = SimpleNamespace(iconbitmap=Mock(), iconphoto=Mock())
        photo = object()
        with patch.object(branding.os, 'name', 'nt'), patch.object(tk, 'PhotoImage', return_value=photo) as image:
            self.assertTrue(branding.apply_window_icon(root))
        root.iconbitmap.assert_called_once_with(default=str(branding.ICON_ICO))
        image.assert_called_once_with(master=root, file=str(branding.ICON_PNG))
        root.iconphoto.assert_called_once_with(True, photo)
        self.assertIs(root._mes_icon_photo, photo)

    def test_png_fallback_after_ico_failure(self):
        root = SimpleNamespace(iconbitmap=Mock(side_effect=tk.TclError('unsupported bitmap')), iconphoto=Mock())
        photo = object()
        with patch.object(branding.os, 'name', 'nt'), patch.object(tk, 'PhotoImage', return_value=photo):
            self.assertTrue(branding.apply_window_icon(root))
        self.assertIs(root._mes_icon_photo, photo)

    def test_ico_still_works_if_png_cannot_load(self):
        root = SimpleNamespace(iconbitmap=Mock(), iconphoto=Mock())
        with patch.object(branding.os, 'name', 'nt'), patch.object(tk, 'PhotoImage', side_effect=tk.TclError('missing PNG')):
            self.assertTrue(branding.apply_window_icon(root))
        root.iconphoto.assert_not_called()
        self.assertFalse(hasattr(root, '_mes_icon_photo'))

    def test_non_windows_uses_photo_only(self):
        root = SimpleNamespace(iconbitmap=Mock(), iconphoto=Mock())
        with patch.object(branding.os, 'name', 'posix'), patch.object(tk, 'PhotoImage', return_value=object()):
            self.assertTrue(branding.apply_window_icon(root))
        root.iconbitmap.assert_not_called()
        root.iconphoto.assert_called_once()

    def test_missing_art_has_no_window_calls_and_returns_false(self):
        root = SimpleNamespace(iconbitmap=Mock(), iconphoto=Mock())
        missing = Mock()
        missing.is_file.return_value = False
        with patch.object(branding, 'ICON_ICO', missing), patch.object(branding, 'ICON_PNG', missing), \
                patch.object(tk, 'PhotoImage') as image:
            self.assertFalse(branding.apply_window_icon(root))
        root.iconbitmap.assert_not_called()
        root.iconphoto.assert_not_called()
        image.assert_not_called()


class IconAssetTests(unittest.TestCase):
    def test_png_and_all_ico_resolutions_are_rgba_with_visible_glyphs(self):
        with Image.open(APP_ROOT / 'art' / 'moss-engine.png') as png:
            self.assertEqual(png.size, (512, 512))
            self.assertEqual(png.mode, 'RGBA')
            self.assertEqual(png.getpixel((0, 0))[3], 0)
            self.assertEqual(png.getpixel((256, 290))[:3], (197, 231, 135))
            self.assertEqual(png.getpixel((350, 96))[:3], (245, 234, 199))
        expected = {(size, size) for size in (16, 24, 32, 48, 64, 128, 256)}
        with Image.open(APP_ROOT / 'art' / 'moss-engine.ico') as icon:
            self.assertEqual(icon.ico.sizes(), expected)
            for size in expected:
                with self.subTest(size=size):
                    frame = icon.ico.getimage(size).convert('RGBA')
                    self.assertEqual(frame.size, size)
                    self.assertEqual(frame.getchannel('A').getextrema(), (0, 255))
                    pixels = frame.load()
                    visible = [pixels[x, y] for y in range(size[1]) for x in range(size[0]) if pixels[x, y][3] > 200]
                    self.assertTrue(any(green > 210 and red > 170 and blue < 170 for red, green, blue, _ in visible))
                    self.assertTrue(any(red > 220 and blue > 170 for red, green, blue, _ in visible))
                    self.assertTrue(any(green < 70 and red < 50 for red, green, blue, _ in visible))

    def test_svg_and_provenance_match_original_assets(self):
        art = APP_ROOT / 'art'
        svg = ET.parse(art / 'moss-engine.svg').getroot()
        self.assertEqual(svg.attrib['viewBox'], '0 0 256 256')
        self.assertEqual(len(svg.findall('{http://www.w3.org/2000/svg}path')), 2)
        provenance = json.loads((art / 'moss-engine-icon-provenance.json').read_text())
        self.assertEqual(provenance['external_artwork'], [])
        self.assertEqual(provenance['fonts'], [])
        self.assertEqual(provenance['source'], 'tools/build_icon.py')
        for name, expected_hash in provenance['sha256'].items():
            self.assertEqual(hashlib.sha256((art / name).read_bytes()).hexdigest(), expected_hash)

    def test_build_source_reproduces_shipped_icon_assets(self):
        source = APP_ROOT / 'tools' / 'build_icon.py'
        spec = importlib.util.spec_from_file_location('mes_icon_builder_test', source)
        builder = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(builder)
        with tempfile.TemporaryDirectory() as directory:
            paths = builder.build(directory)
            for path in paths:
                self.assertEqual(path.read_bytes(), (APP_ROOT / 'art' / path.name).read_bytes())
        for size in (0, 15, 513, True, 32.5):
            with self.assertRaises(ValueError):
                builder.render_icon(size)


if __name__ == '__main__':
    unittest.main()
