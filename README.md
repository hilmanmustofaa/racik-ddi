# racik-ddi — API Interaksi Obat (Indonesia) 💊

**🌐 Live:** https://racik-ddi-1016829836531.asia-southeast2.run.app · **Docs:** [/docs](https://racik-ddi-1016829836531.asia-southeast2.run.app/docs)

API interaksi obat **berbahasa Indonesia**, open & gratis. Dataset **kurasi mandiri**
berbasis pengetahuan klinis publik (CYP450, QT, serotonergik, hiperkalemia, dll) —
**bukan turunan DDInter/DrugBank**, jadi bebas dipakai komersial.

- ⚡ **Tanpa database** — dataset di-bundle JSON, dimuat ke memori. Cepat, scale-to-zero.
- 🇮🇩 Deskripsi & manajemen dalam Bahasa Indonesia.
- 🧩 Dibuat dari *class + property rule engine* (mudah ditambah, akurat > asal banyak).
- 📖 Docs interaktif (OpenAPI/Swagger) di `/docs`.

> ⚠️ **Disclaimer:** alat bantu pendukung keputusan, **bukan** pengganti penilaian
> apoteker/dokter. Selalu verifikasi secara klinis.

## Dataset
- Obat: lihat `data/meta.json`
- Interaksi: pasangan rxcui (RxNorm) + tingkat (Kontraindikasi/Mayor/Sedang/Ringan) + mekanisme + deskripsi + manajemen.
- Sumber: kurasi mandiri (fakta klinis publik). Lisensi data: **CC BY 4.0**. Kode: **MIT**.

## API

| Method | Endpoint | Fungsi |
|---|---|---|
| GET | `/v1/meta` | Versi & jumlah data |
| GET | `/v1/obat?q=...` | Cari obat (nama ID/EN) → rxcui |
| GET | `/v1/obat/{rxcui}` | Detail obat + semua interaksinya |
| GET | `/v1/interaksi/{a}/{b}` | Cek 1 pasangan rxcui |
| POST | `/v1/cek` | Cek interaksi di antara banyak obat |

### Contoh `POST /v1/cek`
```bash
curl -X POST https://<host>/v1/cek -H 'Content-Type: application/json' \
  -d '{"nama":["warfarin","aspirin","simvastatin","clarithromycin"]}'
# atau pakai rxcui:
curl -X POST https://<host>/v1/cek -H 'Content-Type: application/json' \
  -d '{"rxcui":[11289,1191]}'
```
Respons (ringkas):
```json
{
  "jumlahInteraksi": 2,
  "ringkasan": {"CONTRAINDICATED":1,"MAJOR":1,"MODERATE":0,"MINOR":0},
  "interaksi": [
    {"tingkat":"CONTRAINDICATED","deskripsi":"Risiko rhabdomiolisis...",
     "obatA":{"nama":"Simvastatin"},"obatB":{"nama":"Klaritromisin"}}
  ]
}
```

## Jalankan lokal
```bash
pip install -r requirements.txt
uvicorn app.main:app --reload     # buka http://localhost:8000/docs
```

## Build ulang dataset
```bash
python3 scripts/build_dataset.py  # resolve rxcui via RxNav → tulis data/*.json
```
Mau tambah interaksi? Edit `CLS`/`PROPS` (kelas obat) & `RULES`/`PROP_RULES` (aturan) di
`scripts/build_dataset.py` lalu jalankan ulang. Beberapa aturan → ratusan/ribuan pasangan.

## Deploy
Container siap (`Dockerfile`) — deploy ke Cloud Run / Render / Railway / Fly (gratis tier).
```bash
docker build -t racik-ddi . && docker run -p 8080:8080 racik-ddi
```

---
Dibuat untuk ekosistem apotek Indonesia. Kontribusi/koreksi interaksi sangat diterima 🙏
