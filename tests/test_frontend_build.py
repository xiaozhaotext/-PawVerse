from pathlib import Path
import runpy
import pytest

ensure_frontend = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'scripts/frontend_build.py'))['ensure_frontend']


def test_old_bundle_rebuilds_and_source_changes_are_detected(tmp_path):
    frontend = tmp_path / 'frontend'
    (frontend / 'src').mkdir(parents=True)
    (frontend / 'dist').mkdir()
    source = frontend / 'src' / 'App.vue'
    source.write_text('first')
    (frontend / 'dist' / 'index.html').write_text('old bundle')
    calls = []
    def run(args, cwd):
        calls.append(args)
        if args[-1] == 'build':
            (cwd / 'dist' / 'index.html').write_text('new bundle')
    assert ensure_frontend(frontend, 'npm', run)
    assert len(calls) == 2
    assert not ensure_frontend(frontend, None, run)
    source.write_text('second')
    assert ensure_frontend(frontend, 'npm', run)
    source.unlink()
    assert ensure_frontend(frontend, 'npm', run)


def test_failed_build_is_not_marked_current(tmp_path):
    (tmp_path / 'src').mkdir()
    with pytest.raises(RuntimeError, match='Node.js'):
        ensure_frontend(tmp_path, None, lambda *args: None)
    def fail(*args):
        raise RuntimeError('build failed')
    with pytest.raises(RuntimeError, match='build failed'):
        ensure_frontend(tmp_path, 'npm', fail)
    assert not (tmp_path / 'dist' / '.source-sha256').exists()
