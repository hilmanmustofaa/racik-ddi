"""
racik-ddi — API Interaksi Obat (Indonesia)

Open drug-drug interaction API, Bahasa Indonesia. Dataset kurasi mandiri (basis
pengetahuan klinis publik) — bukan turunan DDInter/DrugBank, jadi bebas dipakai
komersial. Dataset di-bundle sebagai JSON & dimuat ke memori → tanpa database,
cepat, scale-to-zero.

Docs interaktif: /docs
"""
import json
import os
from typing import Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
DRUGS = json.load(open(os.path.join(DATA, "drugs.json"), encoding="utf-8"))
INTER = json.load(open(os.path.join(DATA, "interactions.json"), encoding="utf-8"))
META = json.load(open(os.path.join(DATA, "meta.json"), encoding="utf-8"))

# Indexes (in-memory)
BY_RX = {d["rxcui"]: d for d in DRUGS}
NAME_IDX: dict[str, int] = {}
for d in DRUGS:
    for nm in (d["namaEn"], d["namaId"]):
        NAME_IDX[nm.lower().strip()] = d["rxcui"]
PAIR = {(p["rxcuiA"], p["rxcuiB"]): p for p in INTER}
RANK = {"MINOR": 1, "MODERATE": 2, "MAJOR": 3, "CONTRAINDICATED": 4}

app = FastAPI(
    title="racik-ddi — API Interaksi Obat (Indonesia)",
    description="API interaksi obat berbahasa Indonesia. Dataset kurasi mandiri, lisensi data CC BY 4.0. Bukan pengganti penilaian klinis apoteker/dokter.",
    version=META["versi"],
)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


def drug_brief(rx: int) -> dict:
    d = BY_RX.get(rx)
    return {"rxcui": rx, "nama": d["namaId"] if d else str(rx), "namaEn": d["namaEn"] if d else None}


def enrich(p: dict) -> dict:
    return {
        "tingkat": p["tingkat"], "mekanisme": p["mekanisme"], "deskripsi": p["deskripsi"], "manajemen": p["manajemen"],
        "obatA": drug_brief(p["rxcuiA"]), "obatB": drug_brief(p["rxcuiB"]),
    }


class CekRequest(BaseModel):
    rxcui: Optional[list[int]] = None
    nama: Optional[list[str]] = None


@app.get("/", tags=["info"])
def root():
    return {"nama": "racik-ddi", "deskripsi": "API Interaksi Obat (Indonesia)", "versi": META["versi"], "docs": "/docs", **META}


@app.get("/v1/meta", tags=["info"])
def meta():
    return {**META, "tingkat": {"CONTRAINDICATED": "Kontraindikasi", "MAJOR": "Mayor", "MODERATE": "Sedang", "MINOR": "Ringan"}}


@app.get("/v1/obat", tags=["obat"])
def cari_obat(q: str = Query("", description="cari nama (ID/EN)"), limit: int = 30):
    ql = q.lower().strip()
    res = [d for d in DRUGS if not ql or ql in d["namaId"].lower() or ql in d["namaEn"].lower()]
    return {"data": res[:limit], "total": len(res)}


@app.get("/v1/obat/{rxcui}", tags=["obat"])
def detail_obat(rxcui: int):
    d = BY_RX.get(rxcui)
    if not d:
        raise HTTPException(404, "Obat (rxcui) tidak ditemukan")
    pairs = [enrich(p) for p in INTER if p["rxcuiA"] == rxcui or p["rxcuiB"] == rxcui]
    pairs.sort(key=lambda x: -RANK[x["tingkat"]])
    return {"obat": d, "jumlahInteraksi": len(pairs), "interaksi": pairs}


@app.get("/v1/interaksi/{a}/{b}", tags=["interaksi"])
def pasangan(a: int, b: int):
    lo, hi = sorted((a, b))
    p = PAIR.get((lo, hi))
    return {"adaInteraksi": bool(p), "interaksi": enrich(p) if p else None}


@app.post("/v1/cek", tags=["interaksi"])
def cek(req: CekRequest):
    """Cek interaksi di antara daftar obat (boleh rxcui atau nama)."""
    rxset: list[int] = list(req.rxcui or [])
    tidakDikenal: list[str] = []
    for nm in req.nama or []:
        rx = NAME_IDX.get(nm.lower().strip())
        if rx:
            rxset.append(rx)
        else:
            tidakDikenal.append(nm)
    rxset = sorted(set(rxset))
    hits = []
    for i in range(len(rxset)):
        for j in range(i + 1, len(rxset)):
            p = PAIR.get((rxset[i], rxset[j]))
            if p:
                hits.append(enrich(p))
    hits.sort(key=lambda x: -RANK[x["tingkat"]])
    ringkasan = {"CONTRAINDICATED": 0, "MAJOR": 0, "MODERATE": 0, "MINOR": 0}
    for h in hits:
        ringkasan[h["tingkat"]] += 1
    return {
        "diperiksa": [drug_brief(r) for r in rxset],
        "tidakDikenal": tidakDikenal,
        "jumlahInteraksi": len(hits),
        "ringkasan": ringkasan,
        "interaksi": hits,
        "disclaimer": "Hasil bersifat pendukung keputusan, bukan pengganti penilaian apoteker/dokter.",
    }


@app.get("/health", tags=["info"])
def health():
    return {"status": "ok", "obat": len(DRUGS), "interaksi": len(INTER)}
