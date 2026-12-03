"""Run inside Blender with -- mesh-data.json output-directory."""

import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

SCALE = 0.01
arguments = sys.argv[sys.argv.index("--") + 1:]
DATA_PATH, OUTPUT = map(Path, arguments[:2])
VIEWS = set(arguments[2:])
DATA = json.loads(DATA_PATH.read_text())
OUTPUT.mkdir(parents=True, exist_ok=True)


def vec(point):
    return SCALE * Vector(point)


def material(name, color, roughness=0.45, metal=0, glow=0, texture=False):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    shader = nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (*color, 1)
    shader.inputs["Roughness"].default_value = roughness
    shader.inputs["Metallic"].default_value = metal
    shader.inputs["Emission Color"].default_value = (*color, 1)
    shader.inputs["Emission Strength"].default_value = glow
    if texture:
        coords = nodes.new("ShaderNodeTexCoord")
        mapping = nodes.new("ShaderNodeVectorMath")
        mapping.operation = "MULTIPLY"
        mapping.inputs[1].default_value = (4, 4, 390)
        noise = nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 5
        noise.inputs["Detail"].default_value = 1
        bump = nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.14
        bump.inputs["Distance"].default_value = 0.003
        for source, target in [(coords.outputs["Object"], mapping.inputs[0]),
                               (mapping.outputs["Vector"], noise.inputs["Vector"]),
                               (noise.outputs["Fac"], bump.inputs["Height"]),
                               (bump.outputs["Normal"], shader.inputs["Normal"])]:
            mat.node_tree.links.new(source, target)
    return mat


def finish(obj, name, mat):
    obj.name = name
    obj.data.materials.append(MATS[mat])
    return obj


def mesh_object(mesh, offset):
    vertices = [vec(Vector(vertex) + Vector(offset)) for vertex in mesh["vertices"]]
    data = bpy.data.meshes.new(mesh["name"])
    data.from_pydata(vertices, [], mesh["triangles"])
    data.update()
    obj = bpy.data.objects.new(mesh["name"], data)
    bpy.context.collection.objects.link(obj)
    return finish(obj, mesh["name"], mesh["material"])


def cylinder(name, radius, length, center, mat, axis="z", bevel=0.2):
    rotation = (math.pi / 2, 0, 0) if axis == "y" else (0, 0, 0)
    bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=radius * SCALE, depth=length * SCALE,
                                        location=vec(center), rotation=rotation)
    obj = finish(bpy.context.object, name, mat)
    for polygon in obj.data.polygons:
        polygon.use_smooth = len(polygon.vertices) == 4
    if bevel:
        modifier = obj.modifiers.new("Edge bevel", "BEVEL")
        modifier.width, modifier.segments = bevel * SCALE, 3
        obj.modifiers.new("Weighted normals", "WEIGHTED_NORMAL")
    return obj


def block(name, size, center, mat, bevel=0.15):
    bpy.ops.mesh.primitive_cube_add(size=1, location=vec(center))
    obj = finish(bpy.context.object, name, mat)
    obj.dimensions = vec(size)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel:
        modifier = obj.modifiers.new("Edge bevel", "BEVEL")
        modifier.width, modifier.segments = bevel * SCALE, 3
        obj.modifiers.new("Weighted normals", "WEIGHTED_NORMAL")
    return obj


def surface_of_revolution(name, profile, center, mat, axis="z"):
    vertices, triangles = [], []
    n = 96
    for radius, height in profile:
        for i in range(n):
            angle = 2 * math.pi * i / n
            x, y = radius * math.cos(angle), radius * math.sin(angle)
            local = (x, height, -y) if axis == "y" else (x, y, height)
            vertices.append(vec(Vector(local) + Vector(center)))
    for row in range(len(profile) - 1):
        for i in range(n):
            a, b = row * n + i, row * n + (i + 1) % n
            triangles.append((a, b, b + n, a + n))
    data = bpy.data.meshes.new(name)
    data.from_pydata(vertices, [], triangles)
    data.update()
    for face in data.polygons:
        face.use_smooth = True
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    return finish(obj, name, mat)


def button(z, exploded):
    radius = DATA["button"]["cap_diameter"] / 2
    surface_of_revolution("Bezel", [(0.01, 0), (radius - 1, 0), (radius, 1.3),
                                    (radius - 2.2, 5.5), (radius - 4.2, 6.2),
                                    (0.01, 6.2)], (0, 0, z), "bezel")
    dome = [(radius * 0.86 * math.cos(t), 5.8 + 7.5 * math.sin(t))
            for t in [i * math.pi / 2 / 28 for i in range(29)]]
    surface_of_revolution("Warm white lit cap", dome, (0, 0, z), "cap")
    if not exploded:
        return
    cylinder("Threaded button body", 13.7, 27, (0, 0, z - 13.5), "ivory")
    for dz in range(4, 27, 2):
        cylinder("Thread ridge", 14.1, 0.78, (0, 0, z - dz), "ivory", bevel=0.13)
    surface_of_revolution("Locknut", [(14.5, 0), (21, 0), (22, 1), (22, 6),
                                      (21, 7), (14.5, 7), (14.5, 0)],
                          (0, 0, z - 37), "ivory")
    block("Microswitch", (15, 10, 7), (-9, -3, z - 49), "charcoal", 0.8)
    for index in range(3):
        block("Microswitch blade", (6, 1.5, 0.9), (-18, -6 + 3 * index, z - 51), "brass")
    cylinder("Lamp holder", 5, 9, (9, -1, z - 47), "ivory")
    cylinder("Lamp", 3.1, 5.5, (9, -1, z - 41), "cap")
    for x in (7, 11):
        block("Lamp blade", (1, 3, 5), (x, -1, z - 53), "brass")


def speaker(y, z):
    r = DATA["speaker"]["diameter"] / 2
    cylinder("Speaker frame", r, 2.2, (0, y + 1.1, z), "charcoal", "y")
    surface_of_revolution("Cone and surround", [(0.01, 0.9), (7, 1.9), (14, -0.1),
                                              (16, -1.0), (18.2, -1.6), (19.3, 0.15),
                                              (19.8, 0.3)], (0, y - 0.2, z), "cone", "y")
    surface_of_revolution("Speaker basket", [(0.01, 2), (r, 2), (17, 5), (11.6, 10.7),
                                             (10.5, 13), (0.01, 13)],
                          (0, y, z), "steel", "y")
    cylinder("Magnet", 11.3, 6, (0, y + 16.1, z), "charcoal", "y")


def wire(name, path, colors):
    # Sample a Catmull-Rom spline and wind two conductors around its tangent.
    control = [Vector(point) for point in (path[:1] + path + path[-1:])]
    samples = []
    for i in range(len(control) - 3):
        p0, p1, p2, p3 = control[i:i + 4]
        for j in range(32):
            t = j / 32
            samples.append(0.5 * ((2 * p1) + (-p0 + p2) * t +
                                  (2 * p0 - 5 * p1 + 4 * p2 - p3) * t**2 +
                                  (-p0 + 3 * p1 - 3 * p2 + p3) * t**3))
    samples.append(control[-1])
    for k, mat in enumerate(colors):
        data = bpy.data.curves.new(name, "CURVE")
        data.dimensions, data.bevel_depth, data.bevel_resolution = "3D", 0.48 * SCALE, 3
        curve = data.splines.new("POLY")
        curve.points.add(len(samples) - 1)
        length = 0.0
        for i, center in enumerate(samples):
            if i:
                length += (center - samples[i - 1]).length
            tangent = (samples[min(i + 1, len(samples) - 1)] - samples[max(i - 1, 0)]).normalized()
            normal = tangent.cross(Vector((1, 0, 0))).normalized()
            binormal = tangent.cross(normal)
            angle = length * math.tau / 7.5 + k * math.pi
            point = center + 0.58 * (math.cos(angle) * normal + math.sin(angle) * binormal)
            curve.points[i].co = (*vec(point), 1)
        obj = bpy.data.objects.new(name, data)
        bpy.context.collection.objects.link(finish(obj, name, mat))


def feet(z=0):
    for x, y in DATA["feet"]:
        cylinder("Adhesive rubber foot", 4.5, 2.5, (x, y, z - 1.0), "rubber", bevel=0.35)


def card(extension):
    for name in ("microSD card", "Card grip"):
        if obj := bpy.data.objects.get(name):
            bpy.data.objects.remove(obj, do_unlink=True)
    locked_x, y, z, _, _ = DATA["ports"]["sd"]
    tip_x = locked_x + extension
    block("microSD card", (15, 11, 0.95), (tip_x - 7.5, y, z), "charcoal", 0.16)
    block("Card grip", (1, 9.8, 0.27), (tip_x - 0.8, y, z + 0.5), "rubber", 0.1)


def shoot(name, target, eye, scale, resolution):
    if VIEWS and name not in VIEWS:
        return
    scene = bpy.context.scene
    bpy.ops.object.camera_add(location=vec(eye))
    camera = bpy.context.object
    camera.rotation_euler = (vec(target) - camera.location).to_track_quat("-Z", "Y").to_euler()
    camera.data.type, camera.data.ortho_scale = "ORTHO", scale * SCALE
    scene.camera = camera
    scene.render.resolution_x, scene.render.resolution_y = resolution
    scene.render.filepath = str(OUTPUT / f"{name}.png")
    bpy.ops.render.render(write_still=True)


def studio():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    scene = bpy.context.scene
    scene.world.color = (0.15, 0.15, 0.15)
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 28
    scene.cycles.use_denoising = True
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.view_settings.view_transform = "AgX"
    block("Studio floor", (2000, 2000, 1), (0, 0, -3.0), "paper", bevel=0)
    for name, xyz, aim, power, size in [
        ("Key", (-180, -250, 320), (0, 0, 85), 500, 280),
        ("Fill", (230, -110, 205), (0, 0, 60), 265, 195),
        ("Rim", (-30, 230, 295), (0, 0, 100), 500, 180),
    ]:
        bpy.ops.object.light_add(type="AREA", location=vec(xyz))
        light = bpy.context.object
        light.name, light.data.energy, light.data.size = name, power, size * SCALE
        light.rotation_euler = (vec(aim) - light.location).to_track_quat("-Z", "Y").to_euler()


def show(part, offset=(0, 0, 0)):
    for mesh in DATA["meshes"][part]:
        mesh_object(mesh, offset)


MATS = {
    "shell": material("Warm grey PLA", (0.12, 0.115, 0.108), texture=True),
    "base": material("Charcoal grey PLA", (0.082, 0.083, 0.081), texture=True),
    "bezel": material("Translucent beige bezel", (0.60, 0.48, 0.34), 0.23, 0.22),
    "cap": material("Warm white diffuser", (1.0, 0.79, 0.49), 0.28, glow=0.62),
    "steel": material("Nickel and steel", (0.60, 0.64, 0.67), 0.32, 0.78),
    "brass": material("Brass", (0.71, 0.45, 0.18), 0.28, 0.66),
    "ivory": material("Ivory nylon", (0.77, 0.73, 0.64), 0.37),
    "pcb": material("Green solder mask", (0.077, 0.15, 0.063), 0.42),
    "charcoal": material("Dark polymer", (0.031, 0.035, 0.041), 0.45),
    "rubber": material("Rubber", (0.026, 0.026, 0.027), 0.80),
    "cone": material("Speaker diaphragm", (0.042, 0.044, 0.048), 0.64),
    "paper": material("Studio neutral", (0.76, 0.73, 0.68), 0.72),
    "red": material("Red insulation", (0.54, 0.035, 0.024)),
    "amber": material("Yellow insulation", (0.75, 0.45, 0.028)),
    "blue": material("Blue insulation", (0.038, 0.15, 0.53)),
}

studio()
show("base")
show("shell")
show("pcb")
show("clamp")
feet()
button(DATA["height"], exploded=False)
speaker(DATA["speaker_front_y"], DATA["speaker_z"])
card(0)
shoot("assembled", (0, 0, 37), (132, -210, 146), 189, (1320, 1000))
usb = DATA["ports"]["usb"]
shoot("usb-c-left", (usb[3], usb[1], usb[2] + 2), (-230, usb[1] - 35, 48), 80, (1120, 750))
card(4)
sd = DATA["ports"]["sd"]
shoot("microsd-right", (sd[3], sd[1], sd[2] + 2.5), (222, sd[1] - 33, 53), 80, (1120, 750))

studio()
show("base")
feet()
show("pcb", (0, 0, 33))
for x, y in DATA["pcb_mounts"]:
    cylinder("Heat-set insert", 2.30, 2.0, (x, y, DATA["case"]["board_bottom_z"] - 1), "brass")
    cylinder("PCB screw shaft", 1.45, 5, (x, y, 55.4), "steel")
    cylinder("PCB screw head", 2.75, 1.35, (x, y, 58.5), "steel")
for jst, colors, finish_point in zip(DATA["jsts"],
                                     [("amber", "ivory"), ("blue", "ivory"), ("red", "charcoal")],
                                     [(-19, -3, 172), (10, -1, 168), (12, -71, 91)]):
    rim = Vector(jst) + Vector((0, 0, 33))
    block("Crimp housing", (5.5, 5.3, 4.25), (rim.x, rim.y - 2, rim.z), "ivory", 0.3)
    wire("Twisted leads", [tuple(rim - Vector((0, 4, 0))),
                           (rim.x + 1, rim.y - 24, rim.z + 8),
                           (finish_point[0] + 6, finish_point[1] - 12, finish_point[2] - 15),
                           finish_point], colors)
show("shell", (0, 0, 92))
speaker(-78, 92)
show("clamp", (0, 0, 92 - DATA["speaker_z"]))
for x in (-26, 26):
    cylinder("Speaker screw", 1.25, 8.0, (x, -39, 92), "steel", "y")
    cylinder("Speaker screw head", 2.3, 1.7, (x, -34.1, 92), "steel", "y")
card(4)
button(DATA["height"] + 153, exploded=True)
shoot("exploded", (0, -6, 113), (148, -303, 230), 287, (1300, 1550))
