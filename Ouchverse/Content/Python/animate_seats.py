"""Optional second pass. Use with Observatory open. Leaves the static reference map intact."""
import unreal as u
from pathlib import Path
assets=u.EditorAssetLibrary
levels=u.get_editor_subsystem(u.LevelEditorSubsystem)
actors=u.get_editor_subsystem(u.EditorActorSubsystem)
root='/Game/ARing'
src=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))/'SourceArt'
def run():
    world=u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    assert world.get_name()=='Observatory','Open Observatory first'
    assert not assets.does_asset_exist(root+'/AnimatedDate')
    opts=u.FbxImportUI()
    for key,value in dict(automated_import_should_detect_type=False,mesh_type_to_import=u.FBXImportType.FBXIT_SKELETAL_MESH,import_as_skeletal=True,import_mesh=True,import_animations=True,import_materials=False,import_textures=False).items():
        opts.set_editor_property(key,value)
    opts.skeletal_mesh_import_data.set_editor_property('import_morph_targets',True)
    task=u.AssetImportTask()
    for k,v in dict(filename=str(src/'SeatedGuest.fbx'),destination_path=root+'/Rig',automated=True,save=True,options=opts).items():
        task.set_editor_property(k,v)
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    objects=[assets.load_asset(path) for path in assets.list_assets(root+'/Rig')]
    sk=next(o for o in objects if isinstance(o,u.SkeletalMesh))
    clip=next(o for o in objects if isinstance(o,u.AnimSequence))
    assert u.EditorLoadingAndSavingUtils.save_map(world,root+'/AnimatedDate')
    scene={o.get_actor_label():o for o in actors.get_all_level_actors()}
    for seat,coat in [('East','Jade'),('West','Midnight')]:
        view=scene['Seat '+seat]
        pos=view.get_actor_location()
        pos.z=0
        rot=view.get_actor_rotation()
        rot.pitch=0
        pos=pos*(96/84)
        actor=actors.spawn_actor_from_class(u.SkeletalMeshActor,pos,rot)
        actor.set_actor_label('Guest '+seat)
        comp=actor.get_component_by_class(u.SkeletalMeshComponent)
        comp.set_skeletal_mesh(sk)
        for i,slot in enumerate(sk.get_editor_property('materials')):
            name=str(slot.get_editor_property('material_slot_name')).replace('.','_').replace('-','_')
            if 'casualsuit' in name:name=coat
            path=root+'/Materials/M_'+name
            if assets.does_asset_exist(path):comp.set_material(i,assets.load_asset(path))
            else:u.log_warning('Check material slot '+name)
        comp.set_animation_mode(u.AnimationMode.ANIMATION_SINGLE_NODE)
        anim=u.SingleAnimationPlayData()
        anim.set_editor_property('anim_to_play',clip)
        anim.set_editor_property('saved_looping',True)
        anim.set_editor_property('saved_playing',True)
        comp.set_editor_property('animation_data',anim)
        for key,obj in scene.items():
            if key.startswith(seat+'_'):actors.destroy_actor(obj)
    assert levels.save_current_level()
run()
