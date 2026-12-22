"""Runs inside Blender: imports the listed parts, lights them and renders one picture."""

import json
import math
import sys

import bpy
from mathutils import Vector

job = json.loads(open(sys.argv[sys.argv.index("--") + 1]).read())
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
low, high = Vector((1e9,) * 3), Vector((-1e9,) * 3)

for part in job["parts"]:
    bpy.ops.wm.stl_import(filepath=part["path"])
    thing = bpy.context.object
    material = bpy.data.materials.new(part["name"])
    material.use_nodes = True
    surface = material.node_tree.nodes["Principled BSDF"]
    surface.inputs["Base Color"].default_value = (*part["colour"], 1)
    surface.inputs["Roughness"].default_value = 0.42
    thing.data.materials.append(material)
    bpy.ops.object.shade_auto_smooth(angle=math.radians(28))
    for corner in thing.bound_box:
        for axis in range(3):
            low[axis], high[axis] = min(low[axis], corner[axis]), max(high[axis], corner[axis])

middle, reach = (low + high) / 2, (high - low).length
view = job["camera"]
turn, lift = math.radians(view["turn"]), math.radians(view["lift"])
toward = Vector((math.cos(turn) * math.cos(lift), math.sin(turn) * math.cos(lift), math.sin(lift)))
camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
scene.collection.objects.link(camera)
camera.data.lens = 85
camera.location = middle + toward * reach * 2.3
camera.rotation_euler = (-toward).to_track_quat("-Z", "Y").to_euler()
camera.data.clip_end = 5000
scene.camera = camera

bpy.ops.mesh.primitive_plane_add(size=6000, location=(0, 0, low.z))
floor = bpy.data.materials.new("floor")
floor.use_nodes = True
floor.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.62, 0.62, 0.65, 1)
floor.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.9
bpy.context.object.data.materials.append(floor)

for around, up, power, size in ((62, 38, 3.4, 0.45), (-70, 25, 0.9, 0.9), (165, 60, 3.0, 0.5)):
    a, b = turn + math.radians(around), math.radians(up)
    lamp = bpy.data.objects.new("lamp", bpy.data.lights.new("lamp", "AREA"))
    scene.collection.objects.link(lamp)
    lamp.data.energy = power * reach**2 * 3
    lamp.data.size = reach * size
    lamp.location = middle + Vector((math.cos(a) * math.cos(b), math.sin(a) * math.cos(b), math.sin(b))) * reach * 1.6
    lamp.rotation_euler = (middle - lamp.location).to_track_quat("-Z", "Y").to_euler()

scene.world = bpy.data.worlds.new("world")
scene.world.use_nodes = True
scene.world.node_tree.nodes["Background"].inputs[0].default_value = (0.9, 0.92, 1, 1)
scene.world.node_tree.nodes["Background"].inputs[1].default_value = 0.22
scene.render.engine = "BLENDER_EEVEE_NEXT"
scene.eevee.taa_render_samples = 64
scene.view_settings.view_transform = "AgX"
scene.render.resolution_x, scene.render.resolution_y = view["size"]
scene.render.filepath = job["output"]
bpy.ops.render.render(write_still=True)
