import os
import csv
import processing
from qgis.core import QgsProject, QgsVectorLayer, QgsFillSymbol, QgsMarkerSymbol

# ==================================================
# 1. SETTING DASAR
# ==================================================

project = QgsProject.instance()

OUTPUT_DIR = r"C:\GIS_Task8_Python_Ciracas_Advance"
os.makedirs(OUTPUT_DIR, exist_ok=True)

# Radius analisis
radii = [350, 450, 500]

# Radius utama untuk dibandingkan dengan QGIS manual
main_radius = 500

# ==================================================
# 2. AMBIL LAYER DARI QGIS
# ==================================================

def get_layer(prefix):
    for lyr in project.mapLayers().values():
        if lyr.name().startswith(prefix):
            return lyr
    raise Exception(f"Layer tidak ditemukan: {prefix}")

sekolah = get_layer("Sekolah_Ciracas_SD")
bangunan = get_layer("Bangunan_Ciracas_Yes")
kecamatan = get_layer("Kecamatan_Ciracas_Clipped")

print("Layer input ditemukan:")
print("Sekolah:", sekolah.name(), "| CRS:", sekolah.crs().authid())
print("Bangunan:", bangunan.name(), "| CRS:", bangunan.crs().authid())
print("Kecamatan:", kecamatan.name(), "| CRS:", kecamatan.crs().authid())

# ==================================================
# 3. STYLE LAYER
# ==================================================

def style_buffer(layer, color):
    symbol = QgsFillSymbol.createSimple({
        "color": color,
        "outline_color": "30,90,140,180",
        "outline_width": "0.35"
    })
    layer.renderer().setSymbol(symbol)
    layer.triggerRepaint()

def style_polygon(layer, color):
    symbol = QgsFillSymbol.createSimple({
        "color": color,
        "outline_style": "no"
    })
    layer.renderer().setSymbol(symbol)
    layer.triggerRepaint()

def style_point(layer, color):
    symbol = QgsMarkerSymbol.createSimple({
        "name": "circle",
        "color": color,
        "outline_color": "white",
        "outline_width": "0.4",
        "size": "3.0"
    })
    layer.renderer().setSymbol(symbol)
    layer.triggerRepaint()

# Style titik sekolah
style_point(sekolah, "255,0,220,255")

# ==================================================
# 4. LOOP MULTI-RADIUS
# ==================================================

statistik = []
buffer_layers = {}

total_bangunan = bangunan.featureCount()

for radius in radii:
    print(f"\n=== Memproses radius {radius} meter ===")

    buffer_path = os.path.join(
        OUTPUT_DIR,
        f"PY_Buffer_Sekolah_Ciracas_{radius}m.gpkg"
    )

    buffer_clip_path = os.path.join(
        OUTPUT_DIR,
        f"PY_Buffer_Sekolah_Ciracas_{radius}m_Clip.gpkg"
    )

    terjangkau_path = os.path.join(
        OUTPUT_DIR,
        f"PY_Bangunan_Terjangkau_{radius}m.gpkg"
    )

    # ----------------------------------------------
    # A. Buffer sekolah + dissolve
    # ----------------------------------------------

    processing.run(
        "native:buffer",
        {
            "INPUT": sekolah,
            "DISTANCE": radius,
            "SEGMENTS": 30,
            "END_CAP_STYLE": 0,
            "JOIN_STYLE": 0,
            "MITER_LIMIT": 2,
            "DISSOLVE": True,
            "OUTPUT": buffer_path
        }
    )

    # ----------------------------------------------
    # B. Clip buffer ke Kecamatan Ciracas
    # ----------------------------------------------

    processing.run(
        "native:clip",
        {
            "INPUT": buffer_path,
            "OVERLAY": kecamatan,
            "OUTPUT": buffer_clip_path
        }
    )

    buffer_clip_layer = QgsVectorLayer(
        buffer_clip_path,
        f"PY_Buffer_{radius}m_Clip",
        "ogr"
    )
    project.addMapLayer(buffer_clip_layer)
    buffer_layers[radius] = buffer_clip_layer

    # ----------------------------------------------
    # C. Extract bangunan terjangkau
    # ----------------------------------------------

    processing.run(
        "native:extractbylocation",
        {
            "INPUT": bangunan,
            "PREDICATE": [0],  # intersects
            "INTERSECT": buffer_clip_path,
            "OUTPUT": terjangkau_path
        }
    )

    terjangkau_layer = QgsVectorLayer(
        terjangkau_path,
        f"PY_Bangunan_Terjangkau_{radius}m",
        "ogr"
    )

    # Untuk radius utama, layer bangunan terjangkau ditampilkan
    if radius == main_radius:
        project.addMapLayer(terjangkau_layer)
        style_polygon(terjangkau_layer, "0,220,255,190")

    jumlah_terjangkau = terjangkau_layer.featureCount()
    jumlah_tidak_terjangkau = total_bangunan - jumlah_terjangkau

    persen_terjangkau = jumlah_terjangkau / total_bangunan * 100
    persen_tidak_terjangkau = jumlah_tidak_terjangkau / total_bangunan * 100

    luas_buffer_m2 = 0
    for f in buffer_clip_layer.getFeatures():
        luas_buffer_m2 += f.geometry().area()

    luas_buffer_ha = luas_buffer_m2 / 10000

    statistik.append({
        "radius": radius,
        "total": total_bangunan,
        "terjangkau": jumlah_terjangkau,
        "tidak_terjangkau": jumlah_tidak_terjangkau,
        "persen_terjangkau": round(persen_terjangkau, 2),
        "persen_tidak_terjangkau": round(persen_tidak_terjangkau, 2),
        "luas_buffer_ha": round(luas_buffer_ha, 2)
    })

    print("Radius:", radius, "m")
    print("Total bangunan:", total_bangunan)
    print("Bangunan terjangkau:", jumlah_terjangkau)
    print("Bangunan tidak terjangkau:", jumlah_tidak_terjangkau)
    print("Persentase terjangkau:", round(persen_terjangkau, 2), "%")
    print("Luas buffer:", round(luas_buffer_ha, 2), "ha")

# ==================================================
# 5. STYLE BUFFER MULTI-RADIUS
# ==================================================

# Dibuat transparan agar mirip visual advance multi-radius
if 350 in buffer_layers:
    style_buffer(buffer_layers[350], "0,255,120,80")

if 450 in buffer_layers:
    style_buffer(buffer_layers[450], "255,180,0,70")

if 500 in buffer_layers:
    style_buffer(buffer_layers[500], "0,120,255,60")

# ==================================================
# 6. BUAT LAYER TIDAK TERJANGKAU UNTUK RADIUS 500 M
# ==================================================

tidak_terjangkau_path = os.path.join(
    OUTPUT_DIR,
    f"PY_Bangunan_Tidak_Terjangkau_{main_radius}m.gpkg"
)

main_buffer_clip_path = os.path.join(
    OUTPUT_DIR,
    f"PY_Buffer_Sekolah_Ciracas_{main_radius}m_Clip.gpkg"
)

processing.run(
    "native:extractbylocation",
    {
        "INPUT": bangunan,
        "PREDICATE": [2],  # disjoint
        "INTERSECT": main_buffer_clip_path,
        "OUTPUT": tidak_terjangkau_path
    }
)

tidak_terjangkau_layer = QgsVectorLayer(
    tidak_terjangkau_path,
    f"PY_Bangunan_Tidak_Terjangkau_{main_radius}m",
    "ogr"
)

project.addMapLayer(tidak_terjangkau_layer)
style_polygon(tidak_terjangkau_layer, "255,0,0,150")

# ==================================================
# 7. SIMPAN TABEL STATISTIK CSV
# ==================================================

csv_path = os.path.join(
    OUTPUT_DIR,
    "PY_Statistik_Buffer_Ciracas_Advance.csv"
)

with open(csv_path, "w", newline="", encoding="utf-8") as file:
    writer = csv.writer(file)
    writer.writerow([
        "Radius Buffer (m)",
        "Total Bangunan",
        "Bangunan Terjangkau",
        "Bangunan Tidak Terjangkau",
        "Persentase Terjangkau (%)",
        "Persentase Tidak Terjangkau (%)",
        "Luas Buffer (ha)"
    ])

    for row in statistik:
        writer.writerow([
            row["radius"],
            row["total"],
            row["terjangkau"],
            row["tidak_terjangkau"],
            row["persen_terjangkau"],
            row["persen_tidak_terjangkau"],
            row["luas_buffer_ha"]
        ])

print("\nCSV statistik tersimpan di:")
print(csv_path)

# ==================================================
# 8. BUAT CHART PNG
# ==================================================

try:
    import matplotlib.pyplot as plt

    # Ambil data radius 500 m
    main_data = None
    for row in statistik:
        if row["radius"] == main_radius:
            main_data = row

    # --------------------------
    # Pie chart komposisi 500 m
    # --------------------------

    pie_path = os.path.join(
        OUTPUT_DIR,
        "PY_Pie_Komposisi_Bangunan_500m.png"
    )

    plt.figure(figsize=(6, 6))
    plt.pie(
        [main_data["terjangkau"], main_data["tidak_terjangkau"]],
        labels=[
            f"Terjangkau\n{main_data['terjangkau']} ({main_data['persen_terjangkau']}%)",
            f"Tidak terjangkau\n{main_data['tidak_terjangkau']} ({main_data['persen_tidak_terjangkau']}%)"
        ],
        autopct="%1.1f%%",
        startangle=90
    )
    plt.title("Komposisi Bangunan Terjangkau vs Tidak Terjangkau\nBuffer Sekolah 500 m")
    plt.tight_layout()
    plt.savefig(pie_path, dpi=300)
    plt.close()

    # --------------------------
    # Bar chart multi-radius
    # --------------------------

    bar_path = os.path.join(
        OUTPUT_DIR,
        "PY_Bar_Perbandingan_Radius.png"
    )

    radius_values = [row["radius"] for row in statistik]
    reachable_values = [row["terjangkau"] for row in statistik]

    plt.figure(figsize=(7, 5))
    plt.bar([str(r) + " m" for r in radius_values], reachable_values)
    plt.xlabel("Radius Buffer")
    plt.ylabel("Jumlah Bangunan Terjangkau")
    plt.title("Perbandingan Jumlah Bangunan Terjangkau per Radius")
    plt.tight_layout()
    plt.savefig(bar_path, dpi=300)
    plt.close()

    print("Pie chart tersimpan di:")
    print(pie_path)
    print("Bar chart tersimpan di:")
    print(bar_path)

except Exception as e:
    print("\nChart tidak berhasil dibuat, tapi analisis spasial tetap selesai.")
    print("Penyebab:", e)

# ==================================================
# 9. PRINT HASIL AKHIR
# ==================================================

print("\n=== RINGKASAN HASIL PYTHON ADVANCE ===")
print("Radius | Total | Terjangkau | Tidak Terjangkau | % Terjangkau | % Tidak | Luas ha")

for row in statistik:
    print(
        row["radius"], "m |",
        row["total"], "|",
        row["terjangkau"], "|",
        row["tidak_terjangkau"], "|",
        row["persen_terjangkau"], "% |",
        row["persen_tidak_terjangkau"], "% |",
        row["luas_buffer_ha"], "ha"
    )

print("\nSelesai. Layer Python sudah muncul di QGIS.")
print("Output folder:")
print(OUTPUT_DIR)