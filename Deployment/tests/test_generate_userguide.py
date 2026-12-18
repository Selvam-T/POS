import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))


@unittest.skipUnless(sys.platform == 'win32', 'Uses Windows Arial fonts')
class UserGuideTests(unittest.TestCase):
    def setUp(self):
        try:
            import generate_userguide
            from pypdf import PdfReader
        except ModuleNotFoundError as exc:
            if exc.name not in {'markdown_it', 'reportlab', 'pypdf', 'PIL'}:
                raise
            self.skipTest('Install Deployment/requirements-userguide.txt')
        self.guide = generate_userguide
        self.reader = PdfReader

    def test_installer_refreshes_pdf_from_staged_markdown(self):
        import build_installer
        with tempfile.TemporaryDirectory() as tmp, patch.object(build_installer, 'PRODUCTION', Path(tmp)):
            stage = Path(tmp) / 'stage'
            stage.mkdir()
            build_installer.stage_guide(self.guide.SOURCE, stage)
            source = stage / 'USERGUIDE.md'
            output = Path(tmp) / 'build/USERGUIDE.pdf'
            for label in ('First revision', 'Second revision'):
                source.write_text('# Manual\n\n' + label, encoding='utf-8')
                build_installer.generate_installer_guide(stage)
                self.assertEqual(output.read_bytes(), (stage / 'USERGUIDE.pdf').read_bytes())
                self.assertIn(label, self.reader(output).pages[0].extract_text())
            previous = output.read_bytes()
            source.write_text('# Manual\n\n![Missing](absent.png)', encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'PDF generation failed'):
                build_installer.generate_installer_guide(stage)
            self.assertEqual(output.read_bytes(), previous)

    def test_manual(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = self.guide.generate(output=Path(tmp) / 'manual.pdf')
            pdf = self.reader(output)
            text = [page.extract_text() for page in pdf.pages]
            self.assertEqual(len(pdf.outline), 10)
            self.assertIn('SelvamPOS User Manual', text[0])
            self.assertEqual(sum(len(page.images) for page in pdf.pages), 11)
            self.assertTrue(any('Keypad' in page and 'Side menu' in page for page in text))
            destinations = {a.get_object()['/Dest'][0].idnum
                            for a in pdf.pages[0]['/Annots']}
            for chapter in pdf.outline:
                page = pdf.pages[pdf.get_destination_page_number(chapter)]
                self.assertIn(page.indirect_reference.idnum, destinations)
                self.assertIn(chapter.title, page.extract_text())

    def test_missing_image_preserves_existing_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / 'manual.md'
            source.write_text('# Guide\n\n![Missing](missing.png)', encoding='utf-8')
            output = source.with_suffix('.pdf')
            output.write_bytes(b'previous')
            with self.assertRaisesRegex(ValueError, 'missing.png'):
                self.guide.generate(source, output)
            self.assertEqual(output.read_bytes(), b'previous')
