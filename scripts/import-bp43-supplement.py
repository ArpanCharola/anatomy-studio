# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["numpy", "trimesh", "scipy", "pillow", "networkx", "fast-simplification"]
# ///
"""Import BodyParts3D 4.3 structures (CC BY-SA 2.1 JP) that BodyParts3D 4.0 lacks:
8th to 10th costal cartilages, falx cerebri, stylomandibular ligaments, olfactory
tracts, and deep brain nuclei and tracts. Both releases model the same body in the
same pose, so nothing is registered or moved.

The four parathyroid glands are left out. The thyroid gland comes from another
source, and the right inferior gland would sit entirely inside it.

Usage:
    uv run scripts/import-bp43-supplement.py /tmp/batch_bc/bp43_cache

Idempotent: replaces any existing `BP43:sup-*` entries and the
`bp43-supplement-male.bin` chunk entry in `public/models/atlas.json`.
"""

from __future__ import annotations

import gzip
import json
import sys
from pathlib import Path
from urllib.parse import quote
from urllib.request import urlretrieve

import numpy as np
import trimesh

BASE_URL = "https://media.githubusercontent.com/media/olivercase/body_parts_3d_api/fd527e6f4daf732fd814314d9257df5877b844bc/"
ROOT = Path(__file__).resolve().parent.parent
MODELS_DIR = ROOT / "public" / "models"
ATLAS_PATH = MODELS_DIR / "atlas.json"
CHUNK_FILENAME = "bp43-supplement-male.bin"
CHUNK_URL = f"/models/{CHUNK_FILENAME}"
CHUNK_GZ_URL = f"/models/{CHUNK_FILENAME}.gz"
ID_PREFIX = "BP43:sup-"
MAX_TRIANGLES = 6000  # the falx and substantia nigra are far denser than the view needs

# (part_id, display_name, system, bp43_rel_path)
TARGETS: list[tuple[str, str, str, str]] = [
    # 8th-10th costal cartilages (connective)
    ("BP43:sup-costal-cart-8-l", "Left eighth costal cartilage", "connective", "meshes/FJ3668_BP19584_FMA7651_Left eighth costal cartilage.obj"),
    ("BP43:sup-costal-cart-8-r", "Right eighth costal cartilage", "connective", "meshes/FJ3668M_BP19583_FMA7650_Right eighth costal cartilage.obj"),
    ("BP43:sup-costal-cart-9-l", "Left ninth costal cartilage", "connective", "meshes/FJ3669_BP19587_FMA7654_Left ninth costal cartilage.obj"),
    ("BP43:sup-costal-cart-9-r", "Right ninth costal cartilage", "connective", "meshes/FJ3669M_BP19586_FMA7653_Right ninth costal cartilage.obj"),
    ("BP43:sup-costal-cart-10-l", "Left tenth costal cartilage", "connective", "meshes/FJ3667_BP19590_FMA7657_Left tenth costal cartilage.obj"),
    ("BP43:sup-costal-cart-10-r", "Right tenth costal cartilage", "connective", "meshes/FJ3667M_BP19589_FMA7656_Right tenth costal cartilage.obj"),
    # Stylomandibular ligaments & falx cerebri (connective)
    ("BP43:sup-stylomandibular-lig-l", "Left stylomandibular ligament", "connective", "meshes/FJ7248_BP37079_FMA57086_Left stylomandibular ligament.obj"),
    ("BP43:sup-stylomandibular-lig-r", "Right stylomandibular ligament", "connective", "meshes/FJ7347_BP37078_FMA57085_Right stylomandibular ligament.obj"),
    ("BP43:sup-falx-cerebri", "Falx cerebri", "connective", "meshes/FJ7445_BP37119_FMA83870_Falx cerebri.obj"),
    # Midbrain & deep brain nuclei + tracts (nervous)
    ("BP43:sup-substantia-nigra-l", "Left substantia nigra", "nervous", "meshes/FJ7481M_BP37158_FMA72415_Left substantia nigra.obj"),
    ("BP43:sup-substantia-nigra-r", "Right substantia nigra", "nervous", "meshes/FJ7481_BP37157_FMA72414_Right substantia nigra.obj"),
    ("BP43:sup-subthalamic-nuc-l", "Left subthalamic nucleus", "nervous", "meshes/FJ7482M_BP37160_FMA72397_Left subthalamic nucleus.obj"),
    ("BP43:sup-subthalamic-nuc-r", "Right subthalamic nucleus", "nervous", "meshes/FJ7482_BP37159_FMA72396_Right subthalamic nucleus.obj"),
    ("BP43:sup-red-nucleus-l", "Left red nucleus", "nervous", "meshes/FJ7487_BP37169_FMA72418_Right red nucleus.obj"),
    ("BP43:sup-red-nucleus-r", "Right red nucleus", "nervous", "meshes/FJ7487M_BP37170_FMA72419_Left red nucleus.obj"),
    ("BP43:sup-mammillothalamic-l", "Left mammillothalamic tract", "nervous", "meshes/FJ7486_BP37167_FMA62051_Right mammillothalamic tract of hypothalamus.obj"),
    ("BP43:sup-mammillothalamic-r", "Right mammillothalamic tract", "nervous", "meshes/FJ7486M_BP37168_FMA62052_Left mammillothalamic tract of hypothalamus.obj"),
    ("BP43:sup-olfactory-tract-l", "Left olfactory tract", "nervous", "meshes/FJ3914_BP29747_FMA77624_Left olfactory tract.obj"),
    ("BP43:sup-olfactory-tract-r", "Right olfactory tract", "nervous", "meshes/FJ4012_BP29379_FMA77623_Right olfactory tract.obj"),
    # Key hypothalamic nuclei (nervous)
    ("BP43:sup-scn-l", "Left suprachiasmatic nucleus", "nervous", "meshes/FJ7493_BP37181_FMA77656_Left suprachiasmatic nucleus.obj"),
    ("BP43:sup-scn-r", "Right suprachiasmatic nucleus", "nervous", "meshes/FJ7493M_BP37182_FMA77655_Right suprachiasmatic nucleus.obj"),
    ("BP43:sup-supraoptic-l", "Left supraoptic nucleus", "nervous", "meshes/FJ7494_BP37183_FMA77658_Left supraoptic nucleus.obj"),
    ("BP43:sup-supraoptic-r", "Right supraoptic nucleus", "nervous", "meshes/FJ7494M_BP37184_FMA77657_Right supraoptic nucleus.obj"),
    ("BP43:sup-paraventricular-l", "Left paraventricular nucleus of hypothalamus", "nervous", "meshes/FJ7489_BP37173_FMA77652_Left paraventricular nucleus of hypothalamus.obj"),
    ("BP43:sup-paraventricular-r", "Right paraventricular nucleus of hypothalamus", "nervous", "meshes/FJ7489M_BP37174_FMA77651_Right paraventricular nucleus of hypothalamus.obj"),
    ("BP43:sup-vmh-l", "Left ventromedial nucleus of hypothalamus", "nervous", "meshes/FJ7490_BP37175_FMA77660_Left ventromedial nucleus of hypothalamus.obj"),
    ("BP43:sup-vmh-r", "Right ventromedial nucleus of hypothalamus", "nervous", "meshes/FJ7490M_BP37176_FMA77659_Right ventromedial nucleus of hypothalamus.obj"),
    ("BP43:sup-arcuate-l", "Left arcuate nucleus of hypothalamus", "nervous", "meshes/FJ7488_BP37171_FMA77666_Left arcuate nucleus of hypothalamus.obj"),
    ("BP43:sup-arcuate-r", "Right arcuate nucleus of hypothalamus", "nervous", "meshes/FJ7488M_BP37172_FMA77665_Right arcuate nucleus of hypothalamus.obj"),
]

GROUP_CONCEPTS: list[tuple[str, str, list[str]]] = [
    ("BP43:sup-stylomandibular-ligaments", "Stylomandibular ligament", ["BP43:sup-stylomandibular-lig-l", "BP43:sup-stylomandibular-lig-r"]),
    ("BP43:sup-substantia-nigra", "Substantia nigra", ["BP43:sup-substantia-nigra-l", "BP43:sup-substantia-nigra-r"]),
    ("BP43:sup-subthalamic-nucleus", "Subthalamic nucleus", ["BP43:sup-subthalamic-nuc-l", "BP43:sup-subthalamic-nuc-r"]),
    ("BP43:sup-red-nucleus", "Red nucleus", ["BP43:sup-red-nucleus-l", "BP43:sup-red-nucleus-r"]),
    ("BP43:sup-mammillothalamic-tract", "Mammillothalamic tract", ["BP43:sup-mammillothalamic-l", "BP43:sup-mammillothalamic-r"]),
    ("BP43:sup-olfactory-tract", "Olfactory tract", ["BP43:sup-olfactory-tract-l", "BP43:sup-olfactory-tract-r"]),
    ("BP43:sup-scn", "Suprachiasmatic nucleus", ["BP43:sup-scn-l", "BP43:sup-scn-r"]),
    ("BP43:sup-supraoptic", "Supraoptic nucleus", ["BP43:sup-supraoptic-l", "BP43:sup-supraoptic-r"]),
    ("BP43:sup-paraventricular", "Paraventricular nucleus of hypothalamus", ["BP43:sup-paraventricular-l", "BP43:sup-paraventricular-r"]),
    ("BP43:sup-vmh", "Ventromedial nucleus of hypothalamus", ["BP43:sup-vmh-l", "BP43:sup-vmh-r"]),
    ("BP43:sup-arcuate", "Arcuate nucleus of hypothalamus", ["BP43:sup-arcuate-l", "BP43:sup-arcuate-r"]),
]


def resolve_tree_paths(tree_json: Path) -> dict[str, str]:
    tree = json.loads(tree_json.read_text())["tree"]
    by_fj = {}
    for entry in tree:
        p = entry["path"]
        if p.startswith("meshes/") and p.endswith(".obj"):
            fj = Path(p).stem.split("_")[0]
            by_fj[fj] = p
    return by_fj


def main():
    cache = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("/tmp/batch_bc/bp43_cache")
    cache.mkdir(parents=True, exist_ok=True)
    tree_path = Path("/tmp/batch_bc/bp43_tree.json")
    by_fj = resolve_tree_paths(tree_path) if tree_path.exists() else {}

    atlas = json.loads(ATLAS_PATH.read_text())
    buf = bytearray()
    new_parts, new_concepts = [], []
    total_tris = 0

    def append(arr: np.ndarray) -> int:
        while len(buf) % 4 != 0:
            buf.append(0)
        off = len(buf)
        buf.extend(arr.tobytes())
        return off

    for pid, name, system, rel_path in TARGETS:
        fj = Path(rel_path).stem.split("_")[0]
        actual_rel = by_fj.get(fj, rel_path)
        local_file = cache / f"{fj}.obj"
        if not local_file.exists():
            urlretrieve(BASE_URL + quote(actual_rel), local_file)

        mesh = trimesh.load(local_file, force="mesh", process=False, skip_materials=True)
        # DBCLS millimetres, Z-up, to BodyParts3D atlas Y-up metres
        mesh.vertices = (mesh.vertices[:, [0, 2, 1]] * [1, 1, -1] + [0, 78.11, -100]) / 1000.0
        mesh.merge_vertices(merge_norm=True, merge_tex=True)
        mesh.update_faces(mesh.nondegenerate_faces() & mesh.unique_faces())
        mesh.remove_unreferenced_vertices()
        if not mesh.is_watertight:
            trimesh.repair.fill_holes(mesh)
        if len(mesh.faces) > MAX_TRIANGLES:
            mesh = mesh.simplify_quadric_decimation(face_count=MAX_TRIANGLES)
        mesh.fix_normals()
        if mesh.is_watertight and mesh.volume < 0:
            mesh.invert()

        # Verify laterality for explicitly sided parts
        cx = float(mesh.vertices[:, 0].mean())
        if pid.endswith("-l") and cx < 0:
            print(f"  WARNING {pid} ({name}) has negative X center ({cx*1000:.1f} mm) — check mirror!")
        if pid.endswith("-r") and cx > 0:
            print(f"  WARNING {pid} ({name}) has positive X center ({cx*1000:.1f} mm) — check mirror!")

        xyz = mesh.vertices.astype("<f4")
        nrm = np.rint(np.clip(mesh.vertex_normals, -1.0, 1.0) * 32767.0).astype("<i2")
        idx = mesh.faces.astype("<u4")

        pos_off = append(xyz)
        nrm_off = append(nrm)
        idx_off = append(idx)

        new_parts.append(
            {
                "id": pid,
                "name": name,
                "system": system,
                "conceptId": pid,
                "chunk": -1,
                "positions": pos_off,
                "normals": nrm_off,
                "indices": idx_off,
                "vertexCount": int(len(xyz)),
                "indexCount": int(idx.size),
                "bounds": [xyz.min(axis=0).tolist(), xyz.max(axis=0).tolist()],
            }
        )
        new_concepts.append({"id": pid, "name": name, "elements": [pid]})
        total_tris += int(len(idx))
        print(f"  {pid:32s} [{system:10s}] V={len(xyz):5d} T={len(idx):5d} wt={int(mesh.is_watertight)} cx={cx*1000:+6.1f}mm")

    for cid, cname, elems in GROUP_CONCEPTS:
        new_concepts.append({"id": cid, "name": cname, "elements": elems})

    raw_bytes = bytes(buf)
    gz_bytes = gzip.compress(raw_bytes, compresslevel=9, mtime=0)
    (MODELS_DIR / (CHUNK_FILENAME + ".gz")).write_bytes(gz_bytes)
    print(
        f"\nWrote {CHUNK_FILENAME}.gz: {len(raw_bytes):,} B raw, "
        f"{len(gz_bytes):,} B gzipped ({len(gz_bytes)/1024:.1f} KB), {total_tris:,} tris"
    )

    prev_tris = sum(p["indexCount"] // 3 for p in atlas["parts"] if p["id"].startswith(ID_PREFIX))
    atlas["parts"] = [p for p in atlas["parts"] if not p["id"].startswith(ID_PREFIX)]
    atlas["concepts"] = [c for c in atlas["concepts"] if not c["id"].startswith(ID_PREFIX)]

    chunk_idx = next((i for i, c in enumerate(atlas["chunks"]) if c["url"] == CHUNK_URL), None)
    chunk_entry = {
        "url": CHUNK_URL,
        "bytes": len(raw_bytes),
        "gzip": CHUNK_GZ_URL,
        "gzipBytes": len(gz_bytes),
    }
    if chunk_idx is None:
        chunk_idx = len(atlas["chunks"])
        atlas["chunks"].append(chunk_entry)
    else:
        atlas["chunks"][chunk_idx] = chunk_entry

    for p in new_parts:
        p["chunk"] = chunk_idx

    atlas["parts"].extend(new_parts)
    atlas["concepts"].extend(new_concepts)
    atlas["triangles"] = int(atlas["triangles"]) - prev_tris + total_tris

    ATLAS_PATH.write_text(json.dumps(atlas, ensure_ascii=False, separators=(",", ":")))
    print(f"Updated atlas.json: {len(atlas['parts'])} parts, {len(atlas['concepts'])} concepts, {atlas['triangles']:,} tris")


if __name__ == "__main__":
    main()
