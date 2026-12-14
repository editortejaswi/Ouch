"""Execute via Tools > Execute Python Script in an empty UE5 editor session."""
from pathlib import Path
import json, traceback
import unreal as u
src=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))/'SourceArt'
scene=json.loads((src/'scene.json').read_text())
root='/Game/ARing'
tools=u.AssetToolsHelpers.get_asset_tools()
assets=u.EditorAssetLibrary
actors=u.get_editor_subsystem(u.EditorActorSubsystem)
levels=u.get_editor_subsystem(u.LevelEditorSubsystem)
lib=u.MaterialEditingLibrary
origin=u.Vector(0,0,0)
def require(value,msg):
    if not value:raise RuntimeError(msg)
    return value

def load(file,folder,kind):
    u.log('Ouchverse importing '+file.name)
    task=u.AssetImportTask()
    for k,v in dict(filename=str(file),destination_path=root+'/'+folder,automated=True,save=True,replace_existing=False).items():
        task.set_editor_property(k,v)
    if kind==u.StaticMesh:
        opt=u.FbxImportUI()
        opt.set_editor_property('automated_import_should_detect_type',False)
        opt.set_editor_property('mesh_type_to_import',u.FBXImportType.FBXIT_STATIC_MESH)
        opt.set_editor_property('import_as_skeletal',False)
        opt.set_editor_property('import_materials',False)
        opt.set_editor_property('import_textures',False)
        data=opt.get_editor_property('static_mesh_import_data')
        data.set_editor_property('combine_meshes',True)
        data.set_editor_property('normal_import_method',u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
        try:
            data.set_editor_property('generate_lightmap_u_vs',False)
        except Exception:
            u.log_warning('Using default lightmap UV generation')
        data.set_editor_property('auto_generate_collision',False)
        task.set_editor_property('options',opt)
    tools.import_asset_tasks([task])
    for path in task.get_editor_property('imported_object_paths'):
        obj=assets.load_asset(path)
        if isinstance(obj,kind):return obj
    raise RuntimeError('Could not import '+str(file))

def shader(key,params):
    m=tools.create_asset('M_'+key,root+'/Materials',u.Material,u.MaterialFactoryNew())
    def node(kind,y,**args):
        n=lib.create_material_expression(m,kind,-420,y)
        for k,v in args.items():n.set_editor_property(k,v)
        return n
    def wire(n,prop,out=''):
        require(lib.connect_material_property(n,out,getattr(u.MaterialProperty,'MP_'+prop)),key+' '+prop)
    def number(prop,v,y):
        wire(node(u.MaterialExpressionConstant,y,r=float(v)),prop)
    if params['glass']:
        m.set_editor_property('blend_mode',u.BlendMode.BLEND_TRANSLUCENT)
        m.set_editor_property('translucency_lighting_mode',u.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
        # Clear head-on, more reflective and visible at grazing angles.
        try:
            edge=node(u.MaterialExpressionFresnel,530,exponent=4.8,base_reflect_fraction=.04)
            opacity=node(u.MaterialExpressionLinearInterpolate,740,
                         const_a=.025 if key=='Hull' else .09,
                         const_b=.38 if key=='Hull' else .58)
            require(lib.connect_material_expressions(edge,'',opacity,'Alpha'),'Glass edge connection')
            wire(opacity,'OPACITY')
        except Exception as exc:
            u.log_warning('Using constant glass opacity: '+str(exc))
            number('OPACITY',.065 if key=='Hull' else .18,510)
    hair='ponytail' in key
    if hair:m.set_editor_property('blend_mode',u.BlendMode.BLEND_MASKED)
    m.set_editor_property('two_sided',True)
    if params['image']:
        tex=load(src/params['image'],'Maps',u.Texture2D)
        n=node(u.MaterialExpressionTextureSample,-310,texture=tex)
        wire(n,'BASE_COLOR','RGB')
        if hair:wire(n,'OPACITY_MASK','A')
    else:
        n=node(u.MaterialExpressionConstant3Vector,-300,constant=u.LinearColor(*params['color'],1))
        wire(n,'BASE_COLOR')
    number('METALLIC',params['metal'],80)
    number('ROUGHNESS',params['rough'],220)
    if params['glow']:
        color=[i*params['glow'] for i in params['color']]
        wire(node(u.MaterialExpressionConstant3Vector,390,constant=u.LinearColor(*color,1)),'EMISSIVE_COLOR')
    lib.recompile_material(m)
    return m

def spawn(cls,label,where=origin):
    obj=require(actors.spawn_actor_from_class(cls,where),label)
    obj.set_actor_label(label)
    return obj

def build():
    editor=u.get_editor_subsystem(u.UnrealEditorSubsystem)
    u.SystemLibrary.execute_console_command(editor.get_editor_world(),'Interchange.FeatureFlags.Import.FBX False')
    if assets.does_directory_exist(root):
        raise RuntimeError('ARing already exists. Keep it and run this builder from a fresh extraction to avoid overwriting your map.')
    for name in scene['meshes']:
        file=src/(name+'.fbx')
        require(b'LayerElementSmoothing' in file.read_bytes(),'Missing smoothing groups in '+file.name)
    u.log('Ouchverse FBX preflight passed')
    require(levels.new_level(root+'/Observatory'),'Cannot create level')
    materials={k:shader(k,v) for k,v in scene['materials'].items()}
    pieces={}
    for key,entry in scene['meshes'].items():
        mesh=load(src/(key+'.fbx'),'Geometry',u.StaticMesh)
        if not mesh.get_editor_property('static_materials'):
            mesh.set_editor_property('static_materials',[u.StaticMaterial()])
        mesh.set_material(0,materials[entry['material']])
        a=spawn(u.StaticMeshActor,key)
        c=a.static_mesh_component
        c.set_static_mesh(mesh)
        c.set_material(0,materials[entry['material']])
        if entry['material'] in ['Hull','Crystal','Flame','Amber']:
            c.set_editor_property('cast_shadow',False)
        if key.startswith(('East_','West_')):a.set_folder_path('Guests/'+key.split('_')[0])
        pieces[key]=a
    # Determine actual import axes from geometry rather than relying on FBX forward settings.
    def center(name):return pieces[name].get_actor_bounds(False)[0]
    east=center('East_Human_body')
    west=center('West_Human_body')
    side=u.Vector(east.x-west.x,east.y-west.y,0)
    length=(side.x**2+side.y**2)**.5
    require(120<length<245,'Check FBX metre scale and preserve scene origins')
    side=side*(1/length)
    planet=center('Saturn')
    forward=u.Vector(-side.y,side.x,0)
    if forward.x*planet.x+forward.y*planet.y<0:forward=forward*(-1)
    cam=spawn(u.CameraActor,'Observatory view',forward*(-245)+u.Vector(0,0,134))
    cam.set_actor_rotation(u.MathLibrary.find_look_at_rotation(cam.get_actor_location(),u.Vector(0,0,112)),False)
    cam.get_component_by_class(u.CameraComponent).set_field_of_view(71.)
    try:
        cam.set_editor_property('auto_activate_for_player',u.AutoReceiveInput.PLAYER0)
    except Exception:
        u.log_warning('Pilot Observatory view in the viewport for the desktop camera')
    for name,sign in [('East',1),('West',-1)]:
        eye=spawn(u.CameraActor,'Seat '+name,side*(84*sign)+u.Vector(0,0,130))
        eye.set_actor_rotation(u.MathLibrary.find_look_at_rotation(eye.get_actor_location(),u.Vector(0,0,124)),False)
    sun=spawn(u.DirectionalLight,'Sun',u.Vector(0,0,400))
    sun.set_actor_rotation(u.MathLibrary.find_look_at_rotation(origin,side*.87+forward*.25+u.Vector(0,0,-.42)),False)
    for lamp,intensity,color in [(sun,4.2,(1,.94,.83)),(spawn(u.PointLight,'Table glow',u.Vector(0,0,112)),32,(1,.44,.16)),(spawn(u.PointLight,'Canopy fill',u.Vector(0,0,238)),85,(1,.84,.69))]:
        c=lamp.get_component_by_class(u.LightComponent)
        c.set_mobility(u.ComponentMobility.MOVABLE)
        if lamp!=sun:c.set_editor_property('cast_shadows',False)
        c.set_intensity(intensity)
        c.set_light_color(u.LinearColor(*color,1))
    # Bounce from the ice field and a broad soft source behind the guests.
    try:
        bounce=spawn(u.RectLight,'Ice bounce',forward*165+u.Vector(0,0,180))
        bounce.set_actor_rotation(u.MathLibrary.find_look_at_rotation(bounce.get_actor_location(),u.Vector(0,0,117)),False)
        rect=bounce.get_component_by_class(u.RectLightComponent)
        rect.set_mobility(u.ComponentMobility.MOVABLE)
        rect.set_editor_property('source_width',230.)
        rect.set_editor_property('source_height',64.)
        rect.set_editor_property('cast_shadows',False)
        rect.set_light_color(u.LinearColor(.58,.76,1.,1.))
        rect.set_intensity(115.)
        spawn(u.SphereReflectionCapture,'Habitat reflections',u.Vector(0,0,148))
    except Exception as exc:
        u.log_warning('Check ice lighting: '+str(exc))
    require(levels.save_current_level(),'Map save failed')
    require(assets.save_directory(root,False,True),'Failed to save imported assets')
    editor.set_level_viewport_camera_info(cam.get_actor_location(),cam.get_actor_rotation())
    u.log('Observatory assembled with %d meshes'%len(pieces))

try:
    build()
except Exception:
    u.log_error('Ouchverse build stopped\n'+traceback.format_exc())
    raise
