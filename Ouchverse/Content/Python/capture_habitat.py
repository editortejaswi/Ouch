"""Run from Tools > Execute Python Script. Creates a local ZIP, never uploads it."""
import json
from pathlib import Path
import re
import time
import uuid
import zipfile
import unreal as u


def capture():
    def full(path):
        return Path(u.Paths.convert_relative_path_to_full(path))
    root = full(u.Paths.project_dir())
    descriptor = root / 'Ouchverse.uproject'
    if not descriptor.is_file():
        raise RuntimeError('Open Ouchverse.uproject before running this script.')
    base = root / 'Saved'
    base.mkdir(exist_ok=True)
    dest = base / ('OuchReport-' + uuid.uuid4().hex[:8])
    dest.mkdir()
    png = dest / 'viewport.png'
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    actors = u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors()
    labels = {a.get_actor_label() for a in actors}
    report = dict(engine=u.SystemLibrary.get_engine_version(),
                  association=json.loads(descriptor.read_bytes()).get('EngineAssociation'),
                  level=world.get_path_name(),
                  observatory_exists=u.EditorAssetLibrary.does_asset_exist('/Game/ARing/Observatory'),
                  actors=[dict(label=a.get_actor_label(), kind=a.get_class().get_name()) for a in actors])
    expected = {'Saturn','Hull','Ice','Observatory view','Seat East','Seat West','Sun','Table glow'}
    report['missing_expected_labels'] = sorted(expected - labels)
    src = root/'SourceArt'
    report['missing_smoothing'] = sorted(p.name for p in src.glob('*.fbx')
                                         if b'LayerElementSmoothing' not in p.read_bytes())
    manifest = src / 'scene.json'
    report['missing_files'] = []
    if manifest.exists():
        data = json.loads(manifest.read_bytes())
        names = [k+'.fbx' for k in data['meshes']]
        names += [m['image'] for m in data['materials'].values() if m.get('image')]
        report['missing_files'] = [n for n in names if not (src/n).is_file()]
    else:
        report['missing_files'].append('scene.json')
    paths = [full(u.Paths.project_log_dir()),base/'Logs',Path.home()/'Library/Logs/Unreal Engine/Ouchverse']
    logs = [d/'Ouchverse.log' for d in paths if (d/'Ouchverse.log').is_file()]
    lines = []
    if logs:
        with max(logs,key=lambda x:x.stat().st_mtime).open('rb') as f:
            f.seek(max(0,f.seek(0,2)-4000000))
            for line in f.read().decode('utf8','replace').splitlines():
                if re.search(r'Ouchverse (importing|FBX|build stopped)|Observatory assembled|Log(Python|Fbx|Interchange\w*|Material|Shader\w*|Metal\w*): (Error|Warning)|smoothing group',line,re.I):
                    lines.append(re.sub(r'/Users/[^/]+/', '/Users/REDACTED/',line)[:800])
    report['log_found'] = bool(logs)
    (dest/'log.txt').write_text('\n'.join(lines[-100:]),encoding='utf8')

    def finish(message):
        report['capture'] = message
        (dest/'status.json').write_text(json.dumps(report,indent=2),encoding='utf8')
        archive = dest.with_suffix('.zip')
        with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
            for name in ['status.json','log.txt'] + (['viewport.png'] if message=='ok' else []):
                z.write(dest/name,name)
        u.log('Ouchverse report ready: '+str(archive))
        if message!='ok':u.log_warning(message)

    deadline = time.monotonic()+45
    def poll(delta):
        try:
            if png.is_file() and png.stat().st_size>12:
                with png.open('rb') as f:
                    f.seek(-8,2)
                    if f.read()==bytes.fromhex('49454e44ae426082'):
                        u.unregister_slate_post_tick_callback(handle)
                        finish('ok')
                        return
        except OSError:
            pass
        if time.monotonic()>deadline:
            u.unregister_slate_post_tick_callback(handle)
            finish('No completed PNG. Attach a manual viewport screenshot as well.')
    try:
        u.AutomationLibrary.take_high_res_screenshot(1280,720,str(png))
        handle=u.register_slate_post_tick_callback(poll)
    except Exception as error:
        finish('Screenshot unavailable: '+str(error))

capture()
