"""Run one 3D scene operation in the Blender installed on this computer, with the user's own access (stdlib only).

run_scene(work, ...) -> report  (paths inside `work`)
fetch_items(items, cache) -> {key: folder}: the shelf assets the code names, downloaded once into ``cache/<key>/``
    (sha256-checked). The folder name holds the content hash, so a saved scene's paths into it stay valid.
"""
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import tarfile
import time
import urllib.request

CACHE_MAX_BYTES = 30 * 1024 ** 3
FETCH_KEY = re.compile(r'^[a-z0-9][a-z0-9_.-]{0,95}$')
SHA256 = re.compile(r'^[0-9a-f]{64}$')


def _safe_rel(rel):
    parts = rel.replace('\\', '/').split('/')
    return bool(rel) and not rel.startswith('/') and '..' not in parts and all(parts)


def _folder_size(path):
    n = 0
    for dirpath, _dirs, files in os.walk(path):
        for f in files:
            try:
                n += os.path.getsize(os.path.join(dirpath, f))
            except OSError:
                pass
    return n


def _evict(cache, need, keep):
    """Delete least recently used cache folders (not in ``keep``) until ``need`` more bytes fit."""
    rows = []
    for name in os.listdir(cache):
        path = os.path.join(cache, name)
        ok = os.path.join(path, '.ok')
        if name in keep or not os.path.isdir(path):
            continue
        if not os.path.isfile(ok):  # a download that died half way
            shutil.rmtree(path, ignore_errors=True)
            continue
        rows.append((os.path.getmtime(ok), path))
    total = sum(_folder_size(os.path.join(cache, n)) for n in os.listdir(cache))
    for _t, path in sorted(rows):
        if total + need <= CACHE_MAX_BYTES:
            break
        total -= _folder_size(path)
        shutil.rmtree(path, ignore_errors=True)
    return total + need <= CACHE_MAX_BYTES


def _download_sha(url, dest, size_limit):
    h, n = hashlib.sha256(), 0
    req = urllib.request.Request(url, headers={'User-Agent': 'cliptude-scene3d/1'})
    with urllib.request.urlopen(req, timeout=600) as r, open(dest, 'wb') as fh:
        for chunk in iter(lambda: r.read(1 << 20), b''):
            n += len(chunk)
            if n > size_limit:
                raise ValueError('file larger than announced')
            h.update(chunk)
            fh.write(chunk)
    return h.hexdigest()


def fetch_items(items, cache):
    """items = [{"key", "files": [{"url", "sha256", "size", "rel"}], "extract": bool}]. "extract": the one file is a
    tar unpacked into the folder (members must be plain files under it). Returns {key: folder}; raises on a bad
    checksum or an unsafe member."""
    out = {}
    if not items:
        return out
    os.makedirs(cache, exist_ok=True)
    os.chmod(cache, 0o755)
    keep = {it['key'] for it in items}
    for it in items:
        key = it['key']
        if not FETCH_KEY.match(key):
            raise ValueError(f'bad cache key {key!r}')
        folder = os.path.join(cache, key)
        ok = os.path.join(folder, '.ok')
        if os.path.isfile(ok):
            os.utime(ok)
            out[key] = folder
            continue
        files = it.get('files') or []
        need = sum(int(f.get('size') or 0) for f in files) * (2 if it.get('extract') else 1)
        if not _evict(cache, need, keep):
            raise RuntimeError(f'not enough disk for {key} ({need // 10**6} MB)')
        tmp = f'{folder}.part{os.getpid()}'
        shutil.rmtree(tmp, ignore_errors=True)
        os.makedirs(tmp)
        try:
            for f in files:
                if not SHA256.match(str(f.get('sha256') or '')):
                    raise ValueError(f'{key}: bad sha256')
                rel = '.download.tar' if it.get('extract') else str(f.get('rel') or '')
                if not _safe_rel(rel):
                    raise ValueError(f'{key}: unsafe path {rel!r}')
                dest = os.path.join(tmp, rel)
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                got = _download_sha(f['url'], dest, int(f.get('size') or 0) + 1)
                if got != f['sha256']:
                    raise ValueError(f'{key}: sha256 {got[:12]} does not match {f["sha256"][:12]}')
                if it.get('extract'):
                    with tarfile.open(dest) as tf:
                        for m in tf.getmembers():
                            if not (m.isfile() or m.isdir()) or not _safe_rel(m.name):
                                raise ValueError(f'{key}: unsafe tar member {m.name!r}')
                        try:
                            tf.extractall(tmp, filter='data')
                        except TypeError:  # Python without extraction filters: members were checked above
                            tf.extractall(tmp)
                    os.remove(dest)
            for dirpath, _dirs, names in os.walk(tmp):
                os.chmod(dirpath, 0o755)
                for n in names:
                    os.chmod(os.path.join(dirpath, n), 0o644)
            with open(os.path.join(tmp, '.ok'), 'w') as fh:
                fh.write(key)
            shutil.rmtree(folder, ignore_errors=True)
            os.replace(tmp, folder)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        out[key] = folder
    return out


def resolve_resources(res, folders):
    """The runner's kits/assets/library entries from a job's resources and the fetched folders."""
    res = res or {}
    assets = {}
    for aid, a in (res.get('assets') or {}).items():
        assets[aid] = {**{k: v for k, v in a.items() if k != 'key'}, 'root': folders[a['key']]}
    library = None
    lib = res.get('library')
    if lib:
        library = {'dir': folders[lib['key']], 'calls': lib.get('calls') or [],
                   'packs': [folders[k] for k in lib.get('packs') or []]}
    return {'kits': res.get('kits') or {}, 'assets': assets, 'library': library, 'no_models': bool(res.get('no_models'))}


def run_scene(work, *, blender, runner_src, code='', mode='run', blend=None, imports=None, export=None,
              timeout=300, gpu=False, kits=None, assets=None, library=None, no_models=False):
    """One operation in a new folder ``work``. ``blend`` = the head scene file (None = empty scene at revision 0)."""
    os.makedirs(work, exist_ok=True)
    os.makedirs(os.path.join(work, 'artifacts'), exist_ok=True)
    runner = os.path.join(work, 'bpy_runner.py')
    with open(runner, 'w') as fh:
        fh.write(runner_src)
    job = {'mode': mode, 'code': code, 'fresh': not blend, 'out_blend': os.path.join(work, 'scene.blend'),
           'artifacts_dir': os.path.join(work, 'artifacts'), 'result_path': os.path.join(work, 'report.json'),
           'imports': imports or [], 'export': export or {}, 'gpu': bool(gpu), 'kits': kits or {},
           'assets': assets or {}, 'library': library, 'no_models': bool(no_models)}
    with open(os.path.join(work, 'job.json'), 'w') as fh:
        json.dump(job, fh)
    cmd = [blender, '-b'] + ([blend] if blend else []) + [
        '--factory-startup', '--disable-autoexec', '-noaudio', '--python-exit-code', '3',
        '--python', runner, '--', os.path.join(work, 'job.json')]
    t0 = time.time()
    # The user's own Blender on their own computer: their environment (GPU drivers, Windows paths).
    posix = {'start_new_session': True} if os.name == 'posix' else {}
    proc = subprocess.Popen(cmd, cwd=work, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, **posix)
    try:
        log, _ = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        try:
            if os.name == 'posix':
                os.killpg(proc.pid, signal.SIGKILL)
            else:
                proc.kill()
        except OSError:
            pass
        proc.communicate()
        return {'ok': False, 'seconds': round(time.time() - t0, 1),
                'error': {'code': 'EXECUTION_TIMEOUT', 'message': f'The operation ran past {timeout} s and was '
                          'stopped; nothing was saved. Split the work or render smaller (resolution, samples, '
                          'frames).'}}
    seconds = round(time.time() - t0, 1)
    tail = (log or b'').decode('utf-8', 'replace')[-3000:]
    try:
        with open(job['result_path']) as fh:
            report = json.load(fh)
    except (OSError, ValueError):
        return {'ok': False, 'seconds': seconds, 'log_tail': tail,
                'error': {'code': 'BLENDER_CRASHED', 'message': f'Blender stopped without a report '
                          f'(exit {proc.returncode}).'}}
    report['seconds'] = seconds
    report['log_tail'] = tail
    if report.get('ok') and mode in ('run', 'import') and not os.path.isfile(job['out_blend']):
        report['ok'] = False
        report['error'] = {'code': 'NOT_SAVED', 'message': 'The scene was not saved.'}
    for a in report.get('artifacts') or []:
        a['path'] = os.path.join(job['artifacts_dir'], a['name'])
    if report.get('ok') and mode in ('run', 'import'):
        report['blend_path'] = job['out_blend']
    return report
