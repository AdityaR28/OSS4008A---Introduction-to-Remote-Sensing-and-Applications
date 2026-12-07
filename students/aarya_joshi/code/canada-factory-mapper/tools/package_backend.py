"""Build an external Colab backend ZIP, excluding notebooks, credentials and imagery."""
from pathlib import Path
import shutil
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]


def package(destination=None):
    paths = [ROOT/p for p in ['config.json', 'requirements.txt', 'requirements-earthengine.txt', 'requirements-vision.txt',
             'final_app.py','requirements-final.txt','.streamlit/config.toml',
             'README.md', 'RA_MEETING_GUIDE.md', 'backend_manifest.json',
             'data/raw/npri_manufacturing_2024.json', 'results/summary.json',
             'results/manufacturing_candidates.geojson', 'results/tile_requests.json',
             'results/vision_demo/source.png','results/vision_demo/annotated.png','results/vision_demo/proposals.geojson']]
    for folder, pattern in [('factory_mapper','*.py'), ('dashboard','*'), ('models','*.json'),
                            ('tests','*.py'), ('tests','*.mjs'), ('tools','*.py'), ('docs','*.md')]:
        paths.extend(p for p in (ROOT/folder).glob(pattern) if p.is_file())
    # Include reproducible final case evidence when present, excluding runtime-only outputs.
    paths.extend(p for p in (ROOT/'results/final_cases').glob('*') if p.is_file())
    paths.extend(p for p in (ROOT/'results/final_live_cases').rglob('*') if p.is_file())
    destination = Path(destination or ROOT.parent/'canada-factory-mapper-backend.zip')
    with ZipFile(destination, 'w', compression=ZIP_DEFLATED, compresslevel=9) as archive:
        for path in sorted(set(paths)):
            archive.write(path, 'canada-factory-mapper/'+path.relative_to(ROOT).as_posix())
    print(destination, destination.stat().st_size, 'bytes')
    colab = ROOT/'colab'
    colab.mkdir(exist_ok=True)
    if destination.resolve() != (colab/'canada-factory-mapper-backend.zip').resolve():
        shutil.copyfile(destination, colab/'canada-factory-mapper-backend.zip')
    return destination


if __name__ == '__main__':
    package()
