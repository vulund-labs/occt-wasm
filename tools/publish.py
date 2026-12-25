"""Only the gated job can create a draft or promote it. No replace/delete operations."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from release import FILES, TAG, TITLE, check_tag, require, sha, validate

REPO = 'vulund-labs/occt-wasm'


def output(*args):
    return subprocess.check_output(args, text=True).strip()


def preflight(env, commit, remote):
    require(env['GITHUB_EVENT_NAME'] == 'push' and env['GITHUB_REPOSITORY'] == REPO
            and env['GITHUB_REF'] == 'refs/tags/' + TAG, 'expected a release tag push')
    check_tag(TAG)
    require(output('git', 'rev-parse', 'HEAD') == commit
            and output('git', 'rev-parse', f'refs/tags/{TAG}^{{commit}}') == commit,
            'checkout and tag must match')
    require(remote.commit() == commit, 'tag moved')
    subprocess.run(['git', 'merge-base', '--is-ancestor', commit, 'refs/remotes/origin/main'], check=True)


class GitHub:
    def api(self, path, *args):
        return json.loads(output('gh', 'api', f'repos/{REPO}/{path}', *args))

    def commit(self):
        obj = self.api('git/ref/tags/' + TAG)['object']
        while obj['type'] == 'tag':
            obj = self.api('git/tags/' + obj['sha'])['object']
        require(obj['type'] == 'commit', 'expected commit')
        return obj['sha']

    def find(self):
        matches = [r for page in self.api('releases?per_page=100', '--paginate', '--slurp')
                   for r in page if r['tag_name'] == TAG]
        require(len(matches) <= 1, 'ambiguous release')
        return matches[0] if matches else None

    def draft(self, commit, body):
        return self.api('releases', '-X', 'POST', '-f', 'tag_name=' + TAG, '-f', 'name=' + TITLE,
                        '-f', 'target_commitish=' + commit, '-f', 'body=' + body, '-F', 'draft=true')

    def upload(self, path):
        subprocess.run(['gh', 'release', 'upload', TAG, str(path), '--repo', REPO], check=True)

    def fetch(self, asset, path):
        with path.open('xb') as out:
            subprocess.run(['gh', 'api', f"repos/{REPO}/releases/assets/{asset['id']}",
                            '-H', 'Accept: application/octet-stream'], stdout=out, check=True)

    def promote(self, rid):
        return self.api(f'releases/{rid}', '-X', 'PATCH', '-F', 'draft=false')


def description(commit, digest):
    return (f'Built from {commit}. See [usage and limitations](https://github.com/{REPO}/tree/{TAG}) '
            f'and CHANGELOG.md.\n\nmanifest.json SHA-256: {digest}')


def inspect(remote, release, commit, local, folder):
    require(release['tag_name'] == TAG and release['name'] == TITLE and not release['prerelease']
            and release['author']['login'] == 'github-actions[bot]', 'foreign release')
    if release['draft']:
        require(release['body'] == description(commit, sha(local / 'manifest.json')), 'draft conflict')
    names = set()
    for asset in release['assets']:
        name = asset['name']
        require(name in FILES and name not in names and asset['state'] == 'uploaded', 'asset conflict')
        names.add(name)
        path = folder / name
        remote.fetch(asset, path)
        require(asset['size'] == path.stat().st_size, 'wrong asset size')
        if release['draft']:
            require(sha(path) == sha(local / name), 'draft hash mismatch')
    if not release['draft'] or len(names) == len(FILES):
        validate(folder, commit)
        require(release['body'] == description(commit, sha(folder / 'manifest.json')), 'bad provenance')
    return names


def publish(remote, local, commit, run):
    require(validate(local, commit)['run'] == run, 'wrong Actions run')
    require(remote.commit() == commit, 'tag moved')
    release = remote.find() or remote.draft(commit, description(commit, sha(local / 'manifest.json')))
    with tempfile.TemporaryDirectory() as tmp:
        names = inspect(remote, release, commit, local, Path(tmp))
    if not release['draft']:
        print('Matching published release verified, no changes')
        return
    for name in FILES:
        if name not in names:
            remote.upload(local / name)
    current = remote.find()
    require(current['id'] == release['id'] and current['draft'], 'release changed')
    with tempfile.TemporaryDirectory() as tmp:
        require(inspect(remote, current, commit, local, Path(tmp)) == set(FILES), 'incomplete draft')
    require(remote.commit() == commit, 'tag moved')
    require(not remote.promote(release['id'])['draft'], 'failed to publish')


if __name__ == '__main__':
    remote = GitHub()
    commit = output('git', 'rev-parse', os.environ['GITHUB_SHA'] + '^{commit}')
    preflight(os.environ, commit, remote)
    if sys.argv[1:] == ['publish']:
        publish(remote, Path('release'), commit, os.environ['GITHUB_RUN_ID'])
