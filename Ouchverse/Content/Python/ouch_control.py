"""Run once via Unreal's Execute Python Script. No network listener."""
import json
import math
from pathlib import Path
import time
import uuid
import unreal as ue

def start(u):
    project = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
    if not (project/'Ouchverse.uproject').is_file():
        raise RuntimeError('Open Ouchverse.uproject first')
    folder = project/'Saved'/'OuchControl'
    folder.mkdir(parents=True, exist_ok=True)
    editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    session = uuid.uuid4().hex
    flag = folder/'active'
    flag.write_text(session)
    def perform(data, request):
        action = data['action']
        if action == 'stop':
            flag.unlink()
            return 'Stopped'
        world = editor.get_editor_world()
        if not world:
            raise RuntimeError('Wait for the level to finish loading')
        if action == 'status':
            return dict(engine=u.SystemLibrary.get_engine_version(), level=world.get_name(),
                        map_exists=u.EditorAssetLibrary.does_asset_exist('/Game/ARing/Observatory'),
                        actors=[dict(label=a.get_actor_label(),kind=a.get_class().get_name())
                                for a in actors.get_all_level_actors()])
        if action == 'screenshot':
            dest = folder/(request+'.png')
            u.AutomationLibrary.take_high_res_screenshot(1280,720,str(dest))
            return dest.name
        label = data['label']
        matches = [a for a in actors.get_all_level_actors() if a.get_actor_label()==label]
        if len(matches)!=1:
            raise ValueError('Expected one actor with that label. Run status.')
        actor = matches[0]
        if action == 'select':
            actors.set_selected_level_actors([actor])
        elif action == 'view' and isinstance(actor,u.CameraActor):
            editor.set_level_viewport_camera_info(actor.get_actor_location(),actor.get_actor_rotation())
        elif action == 'light' and isinstance(actor,u.Light):
            value = float(data['intensity'])
            if not math.isfinite(value) or not 0<=value<=1000:
                raise ValueError('Use intensity between 0 and 1000')
            light = actor.get_component_by_class(u.LightComponent)
            with u.ScopedEditorTransaction('Ouchverse light intensity'):
                actor.modify()
                light.modify()
                light.set_editor_property('intensity',value)
            return dict(label=label,intensity=light.get_editor_property('intensity'),saved=False)
        else:
            raise ValueError('Unsupported command or actor type')
        return label

    last = 0
    busy = False
    def tick(delta):
        nonlocal last,busy
        if busy or time.monotonic()-last<.2:return
        last=time.monotonic()
        if not flag.exists() or flag.read_text()!=session:
            u.unregister_slate_post_tick_callback(handle)
            return
        for path in folder.glob('*.request'):
            request=path.stem
            busy=True
            try:
                data=json.loads(path.read_text())
                path.unlink()
                if data.get('session')!=session or time.time()>data.get('until',0):
                    continue
                result={'ok':True,'result':perform(data,request)}
            except Exception as exc:
                result={'ok':False,'error':str(exc)}
            finally:
                busy=False
            tmp=folder/(request+'.tmp')
            tmp.write_text(json.dumps(result))
            tmp.replace(folder/(request+'.reply'))
            break
    handle=u.register_slate_post_tick_callback(tick)
    u.log('Ouchverse controls active for this editor session')
start(ue)
