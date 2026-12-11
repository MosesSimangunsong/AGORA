"""bkit: pustaka modeling prosedural Blender untuk aset buatan sendiri (Blender 5.x).

Pakai dari skrip aset:
    import bkit
    from bkit import core, shapes, mats

Modul:
    core     scene, koleksi, penamaan, parent, transform, warna
    shapes   primitif ber-bevel, lathe, sweep, extrude profil, teks, array, grille
    mats     material PBR realistis (procedural micro-detail) + preset bahan
    uv       unwrap, texel density
    bake     bake material ke atlas PBR (baseColor, ORM, normal) untuk glTF
    render   studio lighting, kamera auto-frame, render multi-sudut, clay/wire, contact sheet
    inspect  laporan kesehatan mesh (tris, ngon, non-manifold, normal, skala, UV, kontak lantai)
    lod      LOD dengan decimate
    export   ekspor GLB + impor ulang untuk verifikasi
    gn       Geometry Nodes kecil (scatter instance)
"""
from . import core, shapes, mats, uv, bake, render, inspect, lod, export, gn  # noqa: F401
