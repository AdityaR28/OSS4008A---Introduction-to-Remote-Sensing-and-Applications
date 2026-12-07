"""Upload edge cases and language model checks, with no Colab/Google login needed."""
from io import BytesIO
from pathlib import Path
import stat
import tempfile
import unittest
from zipfile import ZipFile, ZipInfo

from factory_mapper.intent_model import train, predict, load_model
from factory_mapper.pipeline import ROOT
from tools.colab_zip_loader import REQUIRED, choose_backend, extract_backend


def archive(prefix='', extra=None):
    buffer = BytesIO()
    with ZipFile(buffer, 'w') as out:
        for name in REQUIRED:
            out.writestr(prefix+name, b'{}')
        if extra:
            out.writestr(*extra)
    return buffer.getvalue()


class SetupTests(unittest.TestCase):
    def test_rootless_and_github_prefix_archives(self):
        with tempfile.TemporaryDirectory() as temp:
            for prefix in ['', 'canada-factory-mapper/', 'canada-factory-mapper-main/']:
                root = extract_backend(archive(prefix), destination=temp)
                self.assertTrue((root/'dashboard/index.html').is_file())

    def test_upload_uses_returned_bytes_not_filesystem_filename(self):
        with tempfile.TemporaryDirectory() as temp:
            root = choose_backend(temp, upload=lambda:{'backend renamed (1).zip':archive()})
            self.assertTrue((root/'factory_mapper/server.py').is_file())

    def test_files_pane_upload_with_colab_rename(self):
        with tempfile.TemporaryDirectory() as temp:
            (Path(temp)/'canada-factory-mapper-backend (2).zip').write_bytes(archive())
            root = choose_backend(temp, upload=lambda:self.fail('Should reuse the uploaded ZIP'))
            self.assertTrue((root/'models/map_assistant.json').is_file())

    def test_cancelled_upload_is_actionable(self):
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaisesRegex(RuntimeError, 'Upload cancelled'):
                choose_backend(temp, upload=lambda:{})

    def test_incomplete_old_zip_rejected(self):
        for payload in [b'not zip', self.old_zip()]:
            with self.assertRaises(ValueError):
                extract_backend(payload)

    @staticmethod
    def old_zip():
        buffer = BytesIO()
        with ZipFile(buffer,'w') as out:
            out.writestr('factory_mapper/server.py', '')
        return buffer.getvalue()

    def test_traversal_absolute_windows_and_symlink_rejected(self):
        link = ZipInfo('link'); link.external_attr = (stat.S_IFLNK | 0o777) << 16
        for name in ['../outside.py', '/absolute', 'C:/windows', 'foo\\bar', link]:
            with self.assertRaisesRegex(ValueError, 'Unsafe ZIP'):
                extract_backend(archive(extra=(name,'target')))

    def test_no_embedded_backend_in_progress_notebooks(self):
        # Backend ZIP excludes notebooks; this check also runs in the repository.
        for path in (ROOT/'notebooks').glob('Progress_[23]*.ipynb'):
            text = path.read_text()
            self.assertNotIn('BACKEND_ZIP_B64',text)
            self.assertLess(len(text),50000)


class IntentTests(unittest.TestCase):
    def test_saved_model_matches_deterministic_training(self):
        self.assertEqual(load_model(), train())
        self.assertFalse(train()['satellite_image_detector'])

    def test_held_out_supported_commands(self):
        cases = {
            'Display manufacturing plants in Quebec':'filter',
            'How many facilities match my selection?':'count',
            'Give a sector breakdown of these records':'summary',
            'Tell me about the selected marker':'selected',
            'How can I access Sentinel imagery?':'imagery',
            'Is the factory detection model trained yet?':'status',
            'Clear every active filter':'reset',
            'What questions can you answer?':'help',
            'zxqv 938274':'unknown',
        }
        for question, expected in cases.items():
            with self.subTest(question=question):
                self.assertEqual(predict(question, train())['intent'],expected)
