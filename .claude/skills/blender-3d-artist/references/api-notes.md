# Catatan API Blender 4.x/5.x (diverifikasi di Blender 5.3.0, Des 2026)

Diverifikasi dengan probe headless (`bpy.app.version_string`, enum RNA, socket node), bukan dari ingatan.
Release notes resmi: https://developer.blender.org/docs/release_notes/ dan change log API
https://docs.blender.org/api/current/change_log.html. Jika versi berbeda, ulangi probe:

```python
import bpy
print(bpy.app.version_string)
print([i.identifier for i in bpy.types.BooleanModifier.bl_rna.properties["solver"].enum_items])
b = bpy.data.materials.new("t").node_tree.nodes  # 5.x: material baru sudah ber-node
print([s.name for s in next(n for n in b if n.type == "BSDF_PRINCIPLED").inputs])
```

## Fakta terverifikasi

- `Material.use_nodes` deprecated (akan dihapus di 6.0); material baru sudah memakai node tree.
- Engine: membaca enum `RenderSettings.engine` hanya memberi `BLENDER_EEVEE`; tetap set `CYCLES` di
  try/except TypeError (`core.set_engine`). `BLENDER_EEVEE_NEXT` hanya 4.2 sampai 4.4.
- Auto smooth lama (`mesh.use_auto_smooth`) sudah tidak ada sejak 4.1. Pakai `core.smooth_by_angle`
  (menulis atribut sharp edge, terbaca exporter) atau operator `object.shade_auto_smooth`.
- Input Principled BSDF: `Base Color, Metallic, Roughness, IOR, Alpha, Normal, Subsurface Weight,
  Subsurface Radius, Specular IOR Level, Anisotropic, Transmission Weight, Coat Weight, Coat Roughness,
  Sheen Weight, Emission Color, Emission Strength, Thin Film Thickness, Diffuse Roughness`.
- Node Mix (`ShaderNodeMix`): socket berdasarkan identifier `Factor_Float`, `A_Color`, `B_Color`,
  `Result_Color` (FLOAT: `A_Float`, `B_Float`, `Result_Float`). Gunakan `mats.sock()`.
- Cari node berdasarkan `type` (`BSDF_PRINCIPLED`, `OUTPUT_MATERIAL`), bukan nama (nama dilokalkan).
- Interface node group: `ng.interface.new_socket(name, in_out="INPUT", socket_type="NodeSocketFloat")`.
- Modifier Boolean solver tersedia `MANIFOLD` (paling cepat dan bersih untuk mesh manifold), `EXACT`, `FLOAT`.
- Bake: `bpy.ops.object.bake(type=..., uv_layer="atlas", margin=8, use_clear=True, target="IMAGE_TEXTURES")`,
  memerlukan Cycles, objek terpilih, node Image Texture aktif di tiap material.
- Gambar GENERATED: set `colorspace_settings.name` sebelum `pixels.foreach_set`, lalu `update()` dan `pack()`.
- Ekspor glTF: properti `export_*` (lihat `bpy.ops.export_scene.gltf.get_rna_type().properties`);
  bkit menyaring kwargs yang tidak tersedia agar tahan versi.
- Python 3.13 (Blender 5.1+). numpy tersedia di Python bawaan Blender.
- HDRI bawaan: `bpy.utils.system_resource("DATAFILES", path="studiolights/world")`.
- GPU: `preferences.addons["cycles"].preferences.compute_device_type = "OPTIX"` lalu `get_devices()`.
