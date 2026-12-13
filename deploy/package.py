"""Build the source archive used by the Docker release workflow."""
import argparse
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


ROOT = Path(__file__).resolve().parents[1]
EXCLUDED_DIRS = {'node_modules', 'dist', '__pycache__', 'auth', 'backups'}
EXCLUDED_SUFFIXES = {'.key', '.pem', '.pfx', '.p12', '.sqlite', '.sqlite3', '.db', '.zip', '.pyc'}
BASE_FILES = ['compose.yaml', '.dockerignore', '.gitattributes', 'backend/requirements-lock.txt', 'backend/.env.example']


def source_files():
    yield from (ROOT / name for name in BASE_FILES)
    for directory in ('backend/app', 'prototype', 'deploy'):
        for folder, dirs, files in (ROOT / directory).walk():
            dirs[:] = sorted(d for d in dirs if d not in EXCLUDED_DIRS and not d.startswith('.'))
            for name in sorted(files):
                path = folder / name
                if not name.startswith('.') and not name.endswith('.test.js') and path.suffix.lower() not in EXCLUDED_SUFFIXES:
                    yield path


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    output = parser.parse_args().output.resolve()
    temporary = output.with_name(output.name + '.tmp')
    with ZipFile(temporary, 'w', ZIP_DEFLATED) as archive:
        for path in source_files():
            if path.is_symlink() or path in (output, temporary):
                continue
            archive.write(path, path.relative_to(ROOT).as_posix())
    temporary.replace(output)
    print(output)
