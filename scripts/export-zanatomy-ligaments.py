"""Export the Z-Anatomy bones and ligaments used by fit-male-ligaments.py (CC BY-SA 4.0).

Usage:
    blender -b --factory-startup --disable-autoexec Startup.blend \
        --python scripts/export-zanatomy-ligaments.py -- /tmp/za-ligaments.npz
"""
import re
import runpy
import sys
from pathlib import Path

import bpy
import numpy as np

fit = runpy.run_path(str(Path(__file__).with_name("ligament_parts.py")))
wanted = {name for _, _, sources in fit["parts"]() for name in sources}
bones = {
    o.name for o in bpy.data.objects
    if o.type == "MESH" and re.fullmatch(fit["BONES"], o.name)
}
graph = bpy.context.evaluated_depsgraph_get()
out = {}
for name in sorted(wanted | bones):
    obj = bpy.data.objects[name].evaluated_get(graph)
    mesh = obj.to_mesh()
    mesh.calc_loop_triangles()
    co = np.empty(len(mesh.vertices) * 3)
    mesh.vertices.foreach_get("co", co)
    tri = np.empty(len(mesh.loop_triangles) * 3, "i4")
    mesh.loop_triangles.foreach_get("vertices", tri)
    m = np.array(obj.matrix_world)
    p = co.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]
    # Blender is Z-up in meters. The atlas is Y-up; the fit works in millimeters.
    out["v|" + name] = np.c_[p[:, 0], p[:, 2], -p[:, 1]] * 1000
    out["f|" + name] = tri.reshape(-1, 3)
    obj.to_mesh_clear()
np.savez(sys.argv[sys.argv.index("--") + 1], **out)
print("Exported", len(bones), "bones and", len(wanted), "ligaments")
