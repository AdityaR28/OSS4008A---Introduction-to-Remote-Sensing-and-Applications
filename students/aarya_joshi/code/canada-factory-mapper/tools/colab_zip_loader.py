"""Small standard-library bootstrap, not an embedded backend.

Copied into notebook setup cells so no module needs importing before ZIP upload.
"""
from pathlib import Path, PurePosixPath
from io import BytesIO
import importlib
import json
import stat
import sys
import tempfile
from zipfile import ZipFile, BadZipFile

REQUIRED = ('factory_mapper/server.py', 'factory_mapper/service.py',
            'factory_mapper/intent_model.py', 'config.json', 'dashboard/index.html',
            'dashboard/assistant-engine.mjs', 'dashboard/assistant.css',
            'models/map_assistant.json', 'data/raw/npri_manufacturing_2024.json')
VISION_REQUIRED = ('factory_mapper/detector.py','factory_mapper/vision_jobs.py',
                   'requirements-vision.txt','dashboard/vision-ui.mjs','dashboard/vision.css')


def extract_backend(payload, destination=None, require_vision=False):
    """Validate the entire ZIP before extracting into a fresh session directory."""
    try:
        archive = ZipFile(BytesIO(payload))
    except BadZipFile as exc:
        raise ValueError('That is not a valid ZIP. Upload canada-factory-mapper-backend.zip.') from exc
    with archive:
        members = archive.infolist()
        if not members or len(members) > 2000 or sum(m.file_size for m in members) > 100_000_000:
            raise ValueError('Backend ZIP is empty or exceeds the 2,000-file / 100 MB limit.')
        paths = set()
        for member in members:
            name = member.filename
            path = PurePosixPath(name)
            if (not name or path.is_absolute() or '..' in path.parts or '\\' in name
                    or ':' in name or stat.S_ISLNK(member.external_attr >> 16)):
                raise ValueError('Unsafe ZIP entry rejected: ' + name)
            if name in paths:
                raise ValueError('Duplicate ZIP entry: ' + name)
            paths.add(name)
        # Accept our ZIP, GitHub source archives, and rootless ZIPs.
        roots = [name[:-len('factory_mapper/server.py')] for name in paths
                 if name.endswith('factory_mapper/server.py')]
        required=REQUIRED+(VISION_REQUIRED if require_vision else ())
        roots = [root for root in roots if all(root + needed in paths for needed in required)]
        if len(roots) != 1:
            raise ValueError('This ZIP is old or incomplete. Use the NEW canada-factory-mapper-backend.zip '
                             '(not the Progress 1 ZIP). It must include the dashboard and models folder.')
        folder = Path(tempfile.mkdtemp(prefix='factory_mapper_', dir=destination)).resolve()
        archive.extractall(folder)
        root = folder / roots[0]
    return root.resolve()


def choose_backend(search_dir, upload=None, zip_path=None):
    """Use Files-pane ZIPs or the actual bytes returned by Colab files.upload()."""
    directory = Path(search_dir)
    if zip_path:
        path = Path(zip_path)
        if not path.is_file():
            raise FileNotFoundError('ZIP_PATH does not exist: ' + str(path))
        return extract_backend(path.read_bytes())
    candidates = sorted(directory.glob('*factory*mapper*.zip'), key=lambda p: p.stat().st_mtime, reverse=True)
    failures = []
    for path in candidates:
        try:
            root = extract_backend(path.read_bytes())
            print('Loaded uploaded ZIP:', path.name)
            return root
        except ValueError as exc:
            failures.append(path.name + ': ' + str(exc))
    if upload is None:
        raise FileNotFoundError('Place canada-factory-mapper-backend.zip in ' + str(directory)
                                + ', or set ZIP_PATH to its full path. ' + '; '.join(failures))
    print('Choose canada-factory-mapper-backend.zip in the upload picker below.')
    uploaded = upload()
    if not uploaded:
        raise RuntimeError('Upload cancelled. Run this cell again and choose the backend ZIP, '
                           'or upload it through Colab’s left Files pane and rerun this cell.')
    for filename, payload in uploaded.items():
        if filename.lower().endswith('.zip'):
            try:
                return extract_backend(payload)
            except ValueError as exc:
                failures.append(filename + ': ' + str(exc))
    raise ValueError('No compatible backend ZIP was uploaded. ' + '; '.join(failures))


def activate_backend(root):
    root = Path(root).resolve()
    for name in list(sys.modules):
        if name == 'factory_mapper' or name.startswith('factory_mapper.'):
            del sys.modules[name]
    sys.path.insert(0, str(root))
    importlib.invalidate_caches()
    return root
