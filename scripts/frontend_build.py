"""Detect stale source-checkout bundles without depending on file timestamps."""
import hashlib
from pathlib import Path


def source_digest(frontend: Path) -> str:
    files = []
    for name in ('src', 'public'):
        folder = frontend / name
        if folder.exists():
            files.extend(p for p in folder.rglob('*') if p.is_file())
    files.extend(p for p in frontend.iterdir() if p.is_file())
    digest = hashlib.sha256()
    for path in sorted(files, key=lambda p: p.relative_to(frontend).as_posix()):
        relative = path.relative_to(frontend).as_posix().encode()
        content = path.read_bytes()
        digest.update(len(relative).to_bytes(8, 'big'))
        digest.update(relative)
        digest.update(len(content).to_bytes(8, 'big'))
        digest.update(content)
    return digest.hexdigest()


def ensure_frontend(frontend: Path, npm, run):
    expected = source_digest(frontend)
    marker = frontend / 'dist' / '.source-sha256'
    if (frontend / 'dist' / 'index.html').is_file() and marker.is_file():
        if marker.read_text(encoding='ascii').strip() == expected:
            return False
    if not npm:
        raise RuntimeError('Frontend is missing or outdated. Install Node.js 22.12+ and restart PawVerse.')
    run([npm, 'ci'], frontend)
    run([npm, 'run', 'build'], frontend)
    if not (frontend / 'dist' / 'index.html').is_file():
        raise RuntimeError('Frontend build did not produce dist/index.html')
    marker.write_text(expected, encoding='ascii')
    return True
