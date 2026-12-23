import io
import runpy
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
update = runpy.run_path(str(ROOT / 'scripts/update-firmware-archive.py'))['update_archive']
script = update.__globals__


def release(source, tag, keys, day, *, prerelease=False):
    spec = script['SOURCES'][source]
    names = [spec.asset_name(tag, key) for key in keys]
    return dict(tag_name=tag, draft=False, prerelease=prerelease,
                published_at=f'2026-12-{day:02d}T12:00:00Z',
                assets=[dict(name=name, state='uploaded', size=1,
                             browser_download_url=f'https://github.com/{spec.repository}/releases/download/{tag}/{name}')
                        for name in names])


class MacropadArchiveTests(unittest.TestCase):
    def test_partial_release_updates_only_macropad_v2_and_is_idempotent(self):
        baseline = script['render_readme']((ROOT / 'README.md').read_text(), {
            'q11': 'https://github.com/ergohaven/vial-qmk/releases/download/4.2.0/4.2.0_macropad_v2.uf2',
        })
        managed, static = script['load_manifest']()
        baseline_refs = script['read_references'](baseline)
        qmk = [release('qmk', '1.1', ['macropad_v2'], 18),
               release('qmk', '4.2.0', managed['qmk'].values(), 14),
               release('qmk', '1.2', ['macropad_v2'], 19, prerelease=True),
               release('qmk', '5.0.0', ['hpd_v1'], 20)]
        zmk_tag = baseline_refs[next(iter(managed['zmk']))].split('/')[7]
        releases = {'qmk': qmk, 'zmk': [release('zmk', zmk_tag, managed['zmk'].values(), 15)]}
        expected = 'https://github.com/ergohaven/vial-qmk/releases/download/1.1/1.1_macropad_v2.uf2'
        with tempfile.TemporaryDirectory() as tmp:
            readme = Path(tmp) / 'README.md'
            readme.write_text(baseline)
            with patch.dict(script, README_PATH=readme, fetch_releases=releases.__getitem__), redirect_stdout(io.StringIO()):
                self.assertEqual(update(write=True), 0)
                self.assertEqual(readme.read_text(), script['render_readme'](baseline, {'q11': expected}))
                self.assertEqual(update(write=False), 0)
                releases['qmk'].remove(qmk[0])  # A release missing from the API must not roll q11 back.
                self.assertEqual(update(write=True), 0)
                self.assertEqual(script['read_references'](readme.read_text())['q11'], expected)


if __name__ == '__main__':
    unittest.main()
