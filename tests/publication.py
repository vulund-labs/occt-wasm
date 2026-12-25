"""Failure injection without a token, production tag, API requests or real uploads."""
from copy import deepcopy
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import publish as pub
import release as rel

COMMIT = 'a' * 40


class Remote:
    def __init__(self):
        self.data = {}
        self.release = None
        self.stop = None

    def commit(self):
        return COMMIT

    def find(self):
        return self.release

    def draft(self, commit, body):
        self.release = dict(tag_name=rel.TAG, id=1, name=rel.TITLE, draft=True, prerelease=False,
                            author=dict(login='github-actions[bot]'), body=body, assets=[])
        return self.release

    def upload(self, path):
        if len(self.data) == self.stop:
            raise OSError('interrupted')
        if path.name in self.data:
            raise AssertionError('overwrite')
        self.data[path.name] = path.read_bytes()
        self.release['assets'].append(dict(name=path.name, state='uploaded', id=len(self.data),
                                           size=path.stat().st_size))

    def fetch(self, asset, path):
        path.write_bytes(self.data[asset['name']])

    def promote(self, rid):
        assert rid == self.release['id'] and self.release['draft']
        self.release['draft'] = False
        return self.release


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.remote = Remote()
        for name in rel.ARCHIVES:
            (self.root / name).write_bytes(name.encode())
        shutil.copyfile(rel.ROOT / 'CHANGELOG.md', self.root / 'CHANGELOG.md')
        manifest = dict(commit=COMMIT, run='1', tag=rel.TAG, lock=rel.LOCK, compiler='em++',
                        version=rel.INFO, exports=rel.EXPORTS, archives=rel.archive_info(self.root))
        (self.root / 'manifest.json').write_text(json.dumps(manifest))
        (self.root / 'SHA256SUMS').write_text(rel.sums(self.root))

    def attempt(self):
        pub.publish(self.remote, self.root, COMMIT, '1')

    def test_interruption_resume_repeat(self):
        self.remote.stop = 2
        with self.assertRaises(OSError):
            self.attempt()
        self.assertTrue(self.remote.release['draft'])
        self.remote.stop = None
        self.attempt()
        self.assertFalse(self.remote.release['draft'])
        original = deepcopy(self.remote.__dict__)
        self.attempt()
        self.assertEqual(original, self.remote.__dict__)

    def test_corrupt_draft_and_concurrent_retry(self):
        self.remote.stop = 1
        with self.assertRaises(OSError):
            self.attempt()
        self.remote.data[rel.TAR] = b'X' * len(rel.TAR)
        with self.assertRaises(ValueError):
            self.attempt()
        self.assertTrue(self.remote.release['draft'])
        self.remote.data[rel.TAR] = rel.TAR.encode()
        self.remote.stop = None
        with patch.object(self.remote, 'find', side_effect=[self.remote.release, {'id': 2}]):
            with self.assertRaises(ValueError):
                self.attempt()
        self.assertTrue(self.remote.release['draft'])

    def test_missing_corrupt_and_wrong_run(self):
        with self.assertRaises(ValueError):
            pub.publish(self.remote, self.root, COMMIT, '2')
        (self.root / rel.ZIP).write_bytes(b'wrong')
        with self.assertRaises(ValueError):
            self.attempt()
        (self.root / rel.ZIP).rename(self.root / 'unexpected')
        with self.assertRaises(ValueError):
            self.attempt()
        self.assertIsNone(self.remote.release)

    def test_events(self):
        env = dict(GITHUB_EVENT_NAME='push', GITHUB_REPOSITORY=pub.REPO, GITHUB_REF='refs/tags/'+rel.TAG)
        for event in ('pull_request', 'workflow_dispatch'):
            with self.assertRaises(ValueError):
                pub.preflight(dict(env, GITHUB_EVENT_NAME=event), COMMIT, self.remote)
        for ref in ('refs/heads/main', 'refs/tags/v0.1.0', 'refs/tags/'+rel.TAG+'-rc1'):
            with self.assertRaises(ValueError):
                pub.preflight(dict(env, GITHUB_REF=ref), COMMIT, self.remote)
        with patch.object(pub, 'output', return_value=COMMIT):
            with patch.object(self.remote, 'commit', return_value='b'*40), self.assertRaises(ValueError):
                pub.preflight(env, COMMIT, self.remote)
            with patch.object(subprocess, 'run', side_effect=subprocess.CalledProcessError(1, 'git')):
                with self.assertRaises(subprocess.CalledProcessError):
                    pub.preflight(env, COMMIT, self.remote)
        for tag in ('v0.2.0', 'occt-8.0.2-vulund-0.1.0', 'occt-8.0.1-vulund-0.2.0',
                    rel.TAG+'-rc', rel.TAG+'x', 'occt-08.0.2-vulund-0.2.0'):
            with self.assertRaises(ValueError):
                rel.check_tag(tag)

    def test_workflow(self):
        config = (rel.ROOT / '.github/workflows/sdk.yml').read_text()
        verify, publish = config.split('  publish:\n')
        self.assertNotIn('contents: write', verify)
        self.assertEqual(verify.count('tools/sdk.py'), 1)
        self.assertIn('concurrency:', verify)
        self.assertIn('needs: verify', publish)
        self.assertIn('contents: write', publish)
        self.assertIn('needs.verify.outputs.assets', publish)
        self.assertNotIn('always()', publish)


if __name__ == '__main__':
    unittest.main()
