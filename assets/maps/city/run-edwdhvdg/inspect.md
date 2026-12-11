
 OVERVIEW
 ────────────────────────────────────────────
| key                | value                            |
| ---                | ---                              |
| version            | 2.0                              |
| generator          | Khronos glTF Blender I/O v5.3.43 |
| extensionsUsed     | KHR_materials_emissive_strength  |
| extensionsRequired | none                             |



 SCENES
 ────────────────────────────────────────────
| #   | name  | rootName   | bboxMin         | bboxMax      | renderVertexCount¹ | uploadVertexCount | uploadNaiveVertexCount |
| --- | ---   | ---        | ---             | ---          | ---                | ---               | ---                    |
| 0   | Scene | angkot_0_0 | -36, -0.18, -32 | 36, 37.1, 32 | 348.249            | 111.501           | 111.501                |

¹ Expected number of vertices processed by the vertex shader for one render
  pass, without considering the vertex cache.

² Expected number of vertices uploaded to GPU, assuming each Accessor
  is uploaded only once. Actual number uploaded may be higher, 
  dependent on the implementation and vertex buffer layout.

³ Expected number of vertices uploaded to GPU, assuming each Primitive
  is uploaded once, duplicating vertex attributes shared among Primitives.



 MESHES
 ────────────────────────────────────────────
| #   | name                  | mode      | meshPrimitives | glPrimitives | vertices | indices | attributes                               | instances | size¹     |
| --- | ---                   | ---       | ---            | ---          | ---      | ---     | ---                                      | ---       | ---       |
| 0   | angkot.001            | TRIANGLES | 12             | 1.207        | 1.677    | u16     | NORMAL:f32, POSITION:f32, TEXCOORD_0:f32 | 1         | 60.91 KB  |
| 1   | apartemen.001         | TRIANGLES | 14             | 3.716        | 5.824    | u16     | NORMAL:f32, POSITION:f32, TEXCOORD_0:f32 | 1         | 208.59 KB |
| 2   | balai-kota.001        | TRIANGLES | 16             | 10.310       | 15.586   | u16     | NORMAL:f32, POSITION:f32, TEXCOORD_0:f32 | 1         | 560.61 KB |
| 3   | bangku-kota.001       | TRIANGLES | 2              | 572          | 832      | u16     | NORMAL:f32, POSITION:f32, TEXCOORD_0:f32 | 9         | 30.06 KB  |
| 4   | Floor                 | TRIANGLES | 12             | 1.134        | 1.925    | u16     | NORMAL:f32, POSITION:f32, TEXCOORD_0:f32 | 1         | 68.4 KB   |
| 5   | gedung-bank.001       | TRIANGLES | 11             | 3.372        | 4.902    | u16     | NORMAL:f32, POSITION:f32, TEXCOORD_0:f32 | 1         | 177.1 KB  |
| 6   | gerobak-bakso.001     | TRIANGLES | 9              | 1.416        | 2.048    | u16     | NORMAL:f32, POSITION:f32, TEXCOORD_0:f32 | 2         | 74.03 KB  |
| 7   | halte-bus.001         | TRIANGLES | 13             | 1.684        | 2.676    | u16     | NORMAL:f32, POSITION:f32, TEXCOORD_0:f32 | 1         | 95.38 KB  |
| 8   | kantor-pos.001        | TRIANGLES | 10             | 3.826        | 5.822    | u16     | NORMAL:f32, POSITION:f32, TEXCOORD_0:f32 | 1         | 209.26 KB |
| 9   | lampu-jalan.001       | TRIANGLES | 4              | 236          | 346      | u16     | NORMAL:f32, POSITION:f32, TEXCOORD_0:f32 | 15        | 12.49 KB  |
| 10  | lampu-lalulintas.001  | TRIANGLES | 7              | 676          | 940      | u16     | NORMAL:f32, POSITION:f32, TEXCOORD_0:f32 | 4         | 33.51 KB  |
| 11  | meja-kafe.001         | TRIANGLES | 4              | 856          | 1.376    | u16     | NORMAL:f32, POSITION:f32, TEXCOORD_0:f32 | 4         | 49.17 KB  |
| 12  | menara-kantor.001     | TRIANGLES | 13             | 4.704        | 6.940    | u16     | NORMAL:f32, POSITION:f32, TEXCOORD_0:f32 | 1         | 250.16 KB |
| 13  | mobil-mpv-hitam.001   | TRIANGLES | 9              | 1.208        | 1.667    | u16     | NORMAL:f32, POSITION:f32, TEXCOORD_0:f32 | 3         | 60.59 KB  |
| 14  | mobil-mpv-silver.001  | TRIANGLES | 9              | 1.140        | 1.585    | u16     | NORMAL:f32, POSITION:f32, TEXCOORD_0:f32 | 4         | 57.56 KB  |
| 15  | mobil-sedan-merah.001 | TRIANGLES | 9              | 1.218        | 1.681    | u16     | NORMAL:f32, POSITION:f32, TEXCOORD_0:f32 | 3         | 61.1 KB   |
| 16  | mobil-sedan-putih.001 | TRIANGLES | 9              | 1.156        | 1.599    | u16     | NORMAL:f32, POSITION:f32, TEXCOORD_0:f32 | 4         | 58.1 KB   |
| 17  | parkir-motor.001      | TRIANGLES | 9              | 2.012        | 2.899    | u16     | NORMAL:f32, POSITION:f32, TEXCOORD_0:f32 | 2         | 104.84 KB |
| 18  | pendopo.001           | TRIANGLES | 6              | 3.388        | 4.895    | u16     | NORMAL:f32, POSITION:f32, TEXCOORD_0:f32 | 1         | 176.97 KB |
| 19  | pohon-glodokan.001    | TRIANGLES | 4              | 664          | 1.003    | u16     | NORMAL:f32, POSITION:f32, TEXCOORD_0:f32 | 10        | 36.08 KB  |
| 20  | pohon-trembesi.001    | TRIANGLES | 3              | 1.324        | 1.660    | u16     | NORMAL:f32, POSITION:f32, TEXCOORD_0:f32 | 2         | 61.06 KB  |
| 21  | pot-bunga.001         | TRIANGLES | 6              | 316          | 482      | u16     | NORMAL:f32, POSITION:f32, TEXCOORD_0:f32 | 4         | 17.32 KB  |
| 22  | rambu-jalan.001       | TRIANGLES | 7              | 2.328        | 3.774    | u16     | NORMAL:f32, POSITION:f32, TEXCOORD_0:f32 | 3         | 134.74 KB |
| 23  | ruko-a.001            | TRIANGLES | 14             | 3.576        | 5.812    | u16     | NORMAL:f32, POSITION:f32, TEXCOORD_0:f32 | 1         | 207.44 KB |
| 24  | ruko-b.001            | TRIANGLES | 14             | 2.752        | 4.346    | u16     | NORMAL:f32, POSITION:f32, TEXCOORD_0:f32 | 1         | 155.58 KB |
| 25  | ruko-c.001            | TRIANGLES | 13             | 4.248        | 6.835    | u16     | NORMAL:f32, POSITION:f32, TEXCOORD_0:f32 | 1         | 244.21 KB |
| 26  | ruko-d.001            | TRIANGLES | 16             | 3.592        | 5.802    | u16     | NORMAL:f32, POSITION:f32, TEXCOORD_0:f32 | 1         | 206.95 KB |
| 27  | ruko-e.001            | TRIANGLES | 14             | 3.664        | 5.888    | u16     | NORMAL:f32, POSITION:f32, TEXCOORD_0:f32 | 1         | 210.4 KB  |
| 28  | ruko-f.001            | TRIANGLES | 17             | 3.096        | 4.908    | u16     | NORMAL:f32, POSITION:f32, TEXCOORD_0:f32 | 1         | 175.37 KB |
| 29  | taksi.001             | TRIANGLES | 11             | 1.334        | 1.845    | u16     | NORMAL:f32, POSITION:f32, TEXCOORD_0:f32 | 1         | 67.04 KB  |
| 30  | tempat-sampah.001     | TRIANGLES | 4              | 715          | 921      | u16     | NORMAL:f32, POSITION:f32, TEXCOORD_0:f32 | 4         | 33.76 KB  |
| 31  | tugu-kota.001         | TRIANGLES | 6              | 1.950        | 3.005    | u16     | NORMAL:f32, POSITION:f32, TEXCOORD_0:f32 | 1         | 107.6 KB  |

⁴ size estimates GPU memory required by a mesh, in isolation. If accessors are
  shared by other mesh primitives, but the meshes themselves are not reused, then
  the sum of all mesh sizes will overestimate the asset's total size. See "dedup".



 MATERIALS
 ────────────────────────────────────────────
| #   | name              | instances | textures                        | alphaMode | doubleSided |
| --- | ---               | ---       | ---                             | ---       | ---         |
| 0   | CTY_Angkot        | 1         |                                 | OPAQUE    | ✓           |
| 1   | CTY_GlassDark     | 16        |                                 | OPAQUE    | ✓           |
| 2   | CTY_White         | 19        |                                 | OPAQUE    | ✓           |
| 3   | CTY_Charcoal      | 25        |                                 | OPAQUE    | ✓           |
| 4   | CTY_Navy          | 2         |                                 | OPAQUE    | ✓           |
| 5   | CTY_Rubber        | 8         |                                 | OPAQUE    | ✓           |
| 6   | CTY_Chrome        | 6         |                                 | OPAQUE    | ✓           |
| 7   | CTY_Headlight     | 7         |                                 | OPAQUE    | ✓           |
| 8   | CTY_Taillight     | 6         |                                 | OPAQUE    | ✓           |
| 9   | CTY_Yellow        | 13        |                                 | OPAQUE    | ✓           |
| 10  | CTY_Black         | 11        |                                 | OPAQUE    | ✓           |
| 11  | CTY_Steel         | 17        |                                 | OPAQUE    | ✓           |
| 12  | CTY_PlasterWhite  | 6         | baseColorTexture, normalTexture | OPAQUE    | ✓           |
| 13  | CTY_ShopGlass     | 7         |                                 | OPAQUE    | ✓           |
| 14  | CTY_Red           | 10        |                                 | OPAQUE    | ✓           |
| 15  | CTY_SignText      | 6         |                                 | OPAQUE    | ✓           |
| 16  | CTY_Gold          | 6         |                                 | OPAQUE    | ✓           |
| 17  | CTY_Apartment     | 1         | baseColorTexture, normalTexture | OPAQUE    | ✓           |
| 18  | CTY_Glass         | 5         |                                 | BLEND     | ✓           |
| 19  | CTY_Pink          | 2         |                                 | OPAQUE    | ✓           |
| 20  | CTY_Plant         | 3         |                                 | OPAQUE    | ✓           |
| 21  | CTY_SignBlue      | 11        |                                 | OPAQUE    | ✓           |
| 22  | CTY_ConcreteDark  | 8         | baseColorTexture, normalTexture | OPAQUE    | ✓           |
| 23  | CTY_Andesite      | 5         | baseColorTexture, normalTexture | OPAQUE    | ✓           |
| 24  | CTY_Tile          | 3         | baseColorTexture, normalTexture | OPAQUE    | ✓           |
| 25  | CTY_Trim          | 9         |                                 | OPAQUE    | ✓           |
| 26  | CTY_SignGreen     | 2         |                                 | OPAQUE    | ✓           |
| 27  | CTY_Teak          | 6         | baseColorTexture, normalTexture | OPAQUE    | ✓           |
| 28  | CTY_Concrete      | 15        | baseColorTexture, normalTexture | OPAQUE    | ✓           |
| 29  | CTY_Roof          | 2         | baseColorTexture, normalTexture | OPAQUE    | ✓           |
| 30  | CTY_Flag          | 1         |                                 | OPAQUE    | ✓           |
| 31  | CTY_Lamp          | 3         |                                 | OPAQUE    | ✓           |
| 32  | FloorSidewalk     | 1         | baseColorTexture, normalTexture | OPAQUE    | ✓           |
| 33  | FloorPlaza        | 1         | baseColorTexture                | OPAQUE    | ✓           |
| 34  | FloorTerracotta   | 1         | baseColorTexture, normalTexture | OPAQUE    | ✓           |
| 35  | FloorGrass        | 1         | baseColorTexture, normalTexture | OPAQUE    | ✓           |
| 36  | FloorParkPath     | 1         | baseColorTexture, normalTexture | OPAQUE    | ✓           |
| 37  | FloorTransit      | 1         | baseColorTexture, normalTexture | OPAQUE    | ✓           |
| 38  | FloorAsphalt      | 1         | baseColorTexture, normalTexture | OPAQUE    | ✓           |
| 39  | MarkWhite         | 1         |                                 | OPAQUE    | ✓           |
| 40  | MarkYellow        | 1         |                                 | OPAQUE    | ✓           |
| 41  | MarkBlack         | 1         |                                 | OPAQUE    | ✓           |
| 42  | CTY_Granite       | 3         | baseColorTexture, normalTexture | OPAQUE    | ✓           |
| 43  | CTY_Alu           | 4         |                                 | OPAQUE    | ✓           |
| 44  | CTY_Paper         | 7         |                                 | OPAQUE    | ✓           |
| 45  | CTY_Green         | 4         |                                 | OPAQUE    | ✓           |
| 46  | CTY_Orange        | 5         |                                 | OPAQUE    | ✓           |
| 47  | CTY_TrafficGreen  | 1         |                                 | OPAQUE    | ✓           |
| 48  | CTY_TrafficAmber  | 1         |                                 | OPAQUE    | ✓           |
| 49  | CTY_TrafficRed    | 2         |                                 | OPAQUE    | ✓           |
| 50  | CTY_AwningCream   | 2         |                                 | OPAQUE    | ✓           |
| 51  | CTY_Curtain       | 1         | baseColorTexture, normalTexture | OPAQUE    | ✓           |
| 52  | CTY_CarBlack      | 1         |                                 | OPAQUE    | ✓           |
| 53  | CTY_CarSilver     | 1         |                                 | OPAQUE    | ✓           |
| 54  | CTY_CarRed        | 1         |                                 | OPAQUE    | ✓           |
| 55  | CTY_CarWhite      | 1         |                                 | OPAQUE    | ✓           |
| 56  | CTY_Sirap         | 1         | baseColorTexture, normalTexture | OPAQUE    | ✓           |
| 57  | CTY_AwningRed     | 3         |                                 | OPAQUE    | ✓           |
| 58  | CTY_Soil          | 2         |                                 | OPAQUE    | ✓           |
| 59  | CTY_Bark          | 2         | baseColorTexture, normalTexture | OPAQUE    | ✓           |
| 60  | CTY_Leaf          | 2         | baseColorTexture, normalTexture | OPAQUE    | ✓           |
| 61  | CTY_PlasterCream  | 2         | baseColorTexture, normalTexture | OPAQUE    | ✓           |
| 62  | CTY_PlasterSalmon | 1         | baseColorTexture, normalTexture | OPAQUE    | ✓           |
| 63  | CTY_AwningGreen   | 2         |                                 | OPAQUE    | ✓           |
| 64  | CTY_PlasterTeal   | 1         | baseColorTexture, normalTexture | OPAQUE    | ✓           |
| 65  | CTY_PlasterSky    | 1         | baseColorTexture, normalTexture | OPAQUE    | ✓           |
| 66  | CTY_Shutter       | 2         | baseColorTexture, normalTexture | OPAQUE    | ✓           |
| 67  | CTY_AwningBlue    | 1         |                                 | OPAQUE    | ✓           |
| 68  | CTY_CarBlue       | 1         |                                 | OPAQUE    | ✓           |



 TEXTURES
 ────────────────────────────────────────────
| #   | name                  | uri | slots            | instances | mimeType   | compression | resolution | size      | gpuSize⁵ |
| --- | ---                   | --- | ---              | ---       | ---        | ---         | ---        | ---       | ---      |
| 0   | CTY_PlasterWhite_nrm  |     | normalTexture    | 1         | image/jpeg |             | 512x512    | 45.49 KB  | 1.4 MB   |
| 1   | CTY_PlasterWhite_col  |     | baseColorTexture | 1         | image/jpeg |             | 512x512    | 10.43 KB  | 1.4 MB   |
| 2   | CTY_Apartment_nrm     |     | normalTexture    | 1         | image/jpeg |             | 512x512    | 7.71 KB   | 1.4 MB   |
| 3   | CTY_Apartment_col     |     | baseColorTexture | 1         | image/jpeg |             | 512x512    | 15.04 KB  | 1.4 MB   |
| 4   | CTY_ConcreteDark_nrm  |     | normalTexture    | 1         | image/jpeg |             | 512x512    | 76.54 KB  | 1.4 MB   |
| 5   | CTY_ConcreteDark_col  |     | baseColorTexture | 1         | image/jpeg |             | 512x512    | 10.69 KB  | 1.4 MB   |
| 6   | CTY_Andesite_nrm      |     | normalTexture    | 1         | image/jpeg |             | 512x512    | 9.97 KB   | 1.4 MB   |
| 7   | CTY_Andesite_col      |     | baseColorTexture | 1         | image/jpeg |             | 512x512    | 41.37 KB  | 1.4 MB   |
| 8   | CTY_Tile_nrm          |     | normalTexture    | 1         | image/jpeg |             | 512x512    | 9.72 KB   | 1.4 MB   |
| 9   | CTY_Tile_col          |     | baseColorTexture | 1         | image/jpeg |             | 512x512    | 15.2 KB   | 1.4 MB   |
| 10  | CTY_Teak_nrm          |     | normalTexture    | 1         | image/jpeg |             | 512x512    | 51.39 KB  | 1.4 MB   |
| 11  | CTY_Teak_col          |     | baseColorTexture | 1         | image/jpeg |             | 512x512    | 24.89 KB  | 1.4 MB   |
| 12  | CTY_Concrete_nrm      |     | normalTexture    | 1         | image/jpeg |             | 512x512    | 82.47 KB  | 1.4 MB   |
| 13  | CTY_Concrete_col      |     | baseColorTexture | 1         | image/jpeg |             | 512x512    | 14.31 KB  | 1.4 MB   |
| 14  | CTY_Roof_nrm          |     | normalTexture    | 1         | image/jpeg |             | 512x512    | 15.78 KB  | 1.4 MB   |
| 15  | CTY_Roof_col          |     | baseColorTexture | 1         | image/jpeg |             | 512x512    | 10.29 KB  | 1.4 MB   |
| 16  | FloorSidewalk_nrm     |     | normalTexture    | 1         | image/jpeg |             | 512x512    | 10.32 KB  | 1.4 MB   |
| 17  | FloorSidewalk_col     |     | baseColorTexture | 1         | image/jpeg |             | 512x512    | 17.32 KB  | 1.4 MB   |
| 18  | FloorPlaza_col        |     | baseColorTexture | 1         | image/jpeg |             | 1024x2048  | 214.17 KB | 11.18 MB |
| 19  | FloorTerracotta_nrm   |     | normalTexture    | 1         | image/jpeg |             | 512x512    | 9.33 KB   | 1.4 MB   |
| 20  | FloorTerracotta_col   |     | baseColorTexture | 1         | image/jpeg |             | 512x512    | 13.91 KB  | 1.4 MB   |
| 21  | FloorGrass_nrm        |     | normalTexture    | 1         | image/jpeg |             | 512x512    | 58.62 KB  | 1.4 MB   |
| 22  | FloorGrass_col        |     | baseColorTexture | 1         | image/jpeg |             | 512x512    | 20.57 KB  | 1.4 MB   |
| 23  | FloorParkPath_nrm     |     | normalTexture    | 1         | image/jpeg |             | 512x512    | 14.26 KB  | 1.4 MB   |
| 24  | FloorParkPath_col     |     | baseColorTexture | 1         | image/jpeg |             | 512x512    | 14.78 KB  | 1.4 MB   |
| 25  | FloorTransit_nrm      |     | normalTexture    | 1         | image/jpeg |             | 512x512    | 14.26 KB  | 1.4 MB   |
| 26  | FloorTransit_col      |     | baseColorTexture | 1         | image/jpeg |             | 512x512    | 16.41 KB  | 1.4 MB   |
| 27  | FloorAsphalt_nrm      |     | normalTexture    | 1         | image/jpeg |             | 512x512    | 92.72 KB  | 1.4 MB   |
| 28  | FloorAsphalt_col      |     | baseColorTexture | 1         | image/jpeg |             | 512x512    | 20.15 KB  | 1.4 MB   |
| 29  | CTY_Granite_nrm       |     | normalTexture    | 1         | image/jpeg |             | 512x512    | 9.46 KB   | 1.4 MB   |
| 30  | CTY_Granite_col       |     | baseColorTexture | 1         | image/jpeg |             | 512x512    | 31.46 KB  | 1.4 MB   |
| 31  | CTY_Curtain_nrm       |     | normalTexture    | 1         | image/jpeg |             | 512x512    | 9.24 KB   | 1.4 MB   |
| 32  | CTY_Curtain_col       |     | baseColorTexture | 1         | image/jpeg |             | 512x512    | 14.49 KB  | 1.4 MB   |
| 33  | CTY_Sirap_nrm         |     | normalTexture    | 1         | image/jpeg |             | 512x512    | 15.78 KB  | 1.4 MB   |
| 34  | CTY_Sirap_col         |     | baseColorTexture | 1         | image/jpeg |             | 512x512    | 8.64 KB   | 1.4 MB   |
| 35  | CTY_Bark_nrm          |     | normalTexture    | 1         | image/jpeg |             | 512x512    | 42.1 KB   | 1.4 MB   |
| 36  | CTY_Bark_col          |     | baseColorTexture | 1         | image/jpeg |             | 512x512    | 19.23 KB  | 1.4 MB   |
| 37  | CTY_Leaf_nrm          |     | normalTexture    | 1         | image/jpeg |             | 512x512    | 73.89 KB  | 1.4 MB   |
| 38  | CTY_Leaf_col          |     | baseColorTexture | 1         | image/jpeg |             | 512x512    | 22.22 KB  | 1.4 MB   |
| 39  | CTY_PlasterCream_nrm  |     | normalTexture    | 1         | image/jpeg |             | 512x512    | 47.13 KB  | 1.4 MB   |
| 40  | CTY_PlasterCream_col  |     | baseColorTexture | 1         | image/jpeg |             | 512x512    | 9.89 KB   | 1.4 MB   |
| 41  | CTY_PlasterSalmon_nrm |     | normalTexture    | 1         | image/jpeg |             | 512x512    | 46.02 KB  | 1.4 MB   |
| 42  | CTY_PlasterSalmon_col |     | baseColorTexture | 1         | image/jpeg |             | 512x512    | 8.72 KB   | 1.4 MB   |
| 43  | CTY_PlasterTeal_nrm   |     | normalTexture    | 1         | image/jpeg |             | 512x512    | 47.49 KB  | 1.4 MB   |
| 44  | CTY_PlasterTeal_col   |     | baseColorTexture | 1         | image/jpeg |             | 512x512    | 8.27 KB   | 1.4 MB   |
| 45  | CTY_PlasterSky_nrm    |     | normalTexture    | 1         | image/jpeg |             | 512x512    | 47.42 KB  | 1.4 MB   |
| 46  | CTY_PlasterSky_col    |     | baseColorTexture | 1         | image/jpeg |             | 512x512    | 8.97 KB   | 1.4 MB   |
| 47  | CTY_Shutter_nrm       |     | normalTexture    | 1         | image/jpeg |             | 512x512    | 15.88 KB  | 1.4 MB   |
| 48  | CTY_Shutter_col       |     | baseColorTexture | 1         | image/jpeg |             | 512x512    | 17.29 KB  | 1.4 MB   |

⁵ gpuSize estimates minimum VRAM memory allocation. Older devices may require
  additional memory for GPU compression formats.



 ANIMATIONS
 ────────────────────────────────────────────
No animations found.

