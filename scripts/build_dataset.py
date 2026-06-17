"""
Build the racik-ddi dataset (data/interactions.json + data/drugs.json).

Source = OUR OWN curated knowledge base: drug CLASSES x interaction RULES (ONC-style).
Interaction facts are public clinical knowledge; the wording/curation is ours, so the
dataset is commercial-clean (NOT derived from DDInter/DrugBank).

rxcui is resolved once via the public RxNav API (NLM) at build time, then committed to
JSON so the runtime API is fully self-contained (no DB, no external calls).

Run:  python3 scripts/build_dataset.py
"""
import json, os, time, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(HERE, "data")

# ── Drug classes (English RxNav names) + Indonesian display name ──────────────
CLS = {
    "warfarin": ["warfarin"],
    "aspirin": ["aspirin"],
    "clopidogrel": ["clopidogrel"],
    "antiplatelet": ["aspirin", "clopidogrel", "ticagrelor", "cilostazol"],
    "nsaid": ["ibuprofen", "naproxen", "diclofenac", "ketorolac", "meloxicam", "piroxicam", "mefenamic acid", "ketoprofen", "indomethacin", "celecoxib"],
    "statin3a4": ["simvastatin", "atorvastatin", "lovastatin"],
    "fibrate": ["gemfibrozil", "fenofibrate"],
    "macrolide": ["clarithromycin", "erythromycin"],
    "azole": ["ketoconazole", "itraconazole", "fluconazole", "voriconazole"],
    "quinolone": ["ciprofloxacin", "levofloxacin", "ofloxacin", "moxifloxacin"],
    "acei": ["captopril", "lisinopril", "ramipril", "enalapril", "perindopril"],
    "arb": ["losartan", "valsartan", "candesartan", "telmisartan", "irbesartan"],
    "ksparing": ["spironolactone", "amiloride", "eplerenone"],
    "ksupp": ["potassium chloride"],
    "diuretic": ["furosemide", "hydrochlorothiazide", "bumetanide"],
    "digoxin": ["digoxin"],
    "ccbnd": ["verapamil", "diltiazem"],
    "ssri": ["sertraline", "fluoxetine", "paroxetine", "citalopram", "escitalopram", "fluvoxamine"],
    "snri": ["venlafaxine", "duloxetine"],
    "serotonergic": ["tramadol"],
    "theophylline": ["theophylline", "aminophylline"],
    "methotrexate": ["methotrexate"],
    "antifolate": ["trimethoprim", "sulfamethoxazole"],
    "thiopurine": ["azathioprine", "mercaptopurine"],
    "allopurinol": ["allopurinol"],
    "nitrate": ["isosorbide dinitrate", "isosorbide mononitrate", "nitroglycerin"],
    "pde5": ["sildenafil", "tadalafil", "vardenafil"],
    "ppi": ["omeprazole", "esomeprazole"],
    "metronidazole": ["metronidazole"],
    "amiodarone": ["amiodarone"],
    "lithium": ["lithium"],
    "opioid": ["codeine", "morphine", "fentanyl", "tramadol", "oxycodone"],
    "benzo": ["diazepam", "alprazolam", "lorazepam", "clobazam", "midazolam"],
    "corticosteroid": ["prednisone", "methylprednisolone", "dexamethasone"],
    "sulfonylurea": ["glibenclamide", "glimepiride", "gliclazide"],
}

# English (RxNav) → Indonesian display name + RxNav search fix
NAMA_ID = {
    "warfarin": "Warfarin", "aspirin": "Asetosal (Aspirin)", "clopidogrel": "Clopidogrel", "ticagrelor": "Ticagrelor",
    "cilostazol": "Cilostazol", "ibuprofen": "Ibuprofen", "naproxen": "Naproxen", "diclofenac": "Natrium Diklofenak",
    "ketorolac": "Ketorolac", "meloxicam": "Meloxicam", "piroxicam": "Piroxicam", "mefenamic acid": "Asam Mefenamat",
    "ketoprofen": "Ketoprofen", "indomethacin": "Indometasin", "celecoxib": "Celecoxib", "simvastatin": "Simvastatin",
    "atorvastatin": "Atorvastatin", "lovastatin": "Lovastatin", "gemfibrozil": "Gemfibrozil", "fenofibrate": "Fenofibrat",
    "clarithromycin": "Klaritromisin", "erythromycin": "Eritromisin", "ketoconazole": "Ketokonazol", "itraconazole": "Itrakonazol",
    "fluconazole": "Flukonazol", "voriconazole": "Vorikonazol", "ciprofloxacin": "Siprofloksasin", "levofloxacin": "Levofloksasin",
    "ofloxacin": "Ofloksasin", "moxifloxacin": "Moksifloksasin", "captopril": "Kaptopril", "lisinopril": "Lisinopril",
    "ramipril": "Ramipril", "enalapril": "Enalapril", "perindopril": "Perindopril", "losartan": "Losartan", "valsartan": "Valsartan",
    "candesartan": "Kandesartan", "telmisartan": "Telmisartan", "irbesartan": "Irbesartan", "spironolactone": "Spironolakton",
    "amiloride": "Amilorid", "eplerenone": "Eplerenon", "potassium chloride": "Kalium Klorida (KSR)", "furosemide": "Furosemid",
    "hydrochlorothiazide": "Hidroklorotiazid (HCT)", "bumetanide": "Bumetanid", "digoxin": "Digoksin", "verapamil": "Verapamil",
    "diltiazem": "Diltiazem", "sertraline": "Sertralin", "fluoxetine": "Fluoxetin", "paroxetine": "Paroxetin",
    "citalopram": "Sitalopram", "escitalopram": "Escitalopram", "fluvoxamine": "Fluvoksamin", "venlafaxine": "Venlafaxin",
    "duloxetine": "Duloxetin", "tramadol": "Tramadol", "theophylline": "Teofilin", "aminophylline": "Aminofilin",
    "methotrexate": "Metotreksat", "trimethoprim": "Trimetoprim", "sulfamethoxazole": "Sulfametoksazol (Kotrimoksazol)",
    "azathioprine": "Azatioprin", "mercaptopurine": "Merkaptopurin", "allopurinol": "Alopurinol",
    "isosorbide dinitrate": "Isosorbid Dinitrat (ISDN)", "isosorbide mononitrate": "Isosorbid Mononitrat", "nitroglycerin": "Nitrogliserin",
    "sildenafil": "Sildenafil", "tadalafil": "Tadalafil", "vardenafil": "Vardenafil", "omeprazole": "Omeprazol",
    "esomeprazole": "Esomeprazol", "metronidazole": "Metronidazol", "amiodarone": "Amiodaron", "lithium": "Litium",
    "codeine": "Kodein", "morphine": "Morfin", "fentanyl": "Fentanil", "oxycodone": "Oksikodon", "diazepam": "Diazepam",
    "alprazolam": "Alprazolam", "lorazepam": "Lorazepam", "clobazam": "Klobazam", "midazolam": "Midazolam",
    "prednisone": "Prednison", "methylprednisolone": "Metilprednisolon", "dexamethasone": "Deksametason",
    "glibenclamide": "Glibenklamid", "glimepiride": "Glimepirid", "gliclazide": "Gliklazid",
}
NAME_FIX = {"glibenclamide": "glyburide", "rifampicin": "rifampin", "ciclosporin": "cyclosporine"}

# ── Property dimension (pharmacological flags) → auto-expands coverage ──────────
PROPS = {
    "cyp3a4_substrat": ["simvastatin", "atorvastatin", "lovastatin", "amlodipine", "nifedipine", "felodipine", "midazolam", "alprazolam", "sildenafil", "tadalafil", "ciclosporin", "tacrolimus", "quetiapine", "domperidone", "carbamazepine"],
    "cyp3a4_inhibitor": ["clarithromycin", "erythromycin", "ketoconazole", "itraconazole", "fluconazole", "voriconazole", "verapamil", "diltiazem", "ritonavir"],
    "cyp3a4_induktor": ["rifampicin", "carbamazepine", "phenytoin", "phenobarbital"],
    "qt": ["amiodarone", "ciprofloxacin", "levofloxacin", "moxifloxacin", "clarithromycin", "erythromycin", "azithromycin", "haloperidol", "chlorpromazine", "ondansetron", "domperidone", "citalopram", "escitalopram", "quinine", "hydroxychloroquine"],
    "nefrotoksik": ["ibuprofen", "naproxen", "diclofenac", "ketorolac", "meloxicam", "mefenamic acid", "gentamicin", "amikacin", "ciclosporin", "tacrolimus"],
    "serotonergik": ["sertraline", "fluoxetine", "paroxetine", "citalopram", "escitalopram", "fluvoxamine", "venlafaxine", "duloxetine", "tramadol", "amitriptyline", "fentanyl"],
}
PROP_RULES = [
    ("cyp3a4_substrat", "cyp3a4_inhibitor", "MAJOR", "Inhibisi CYP3A4", "Kadar obat substrat meningkat → risiko toksisitas.", "Pantau efek samping; pertimbangkan turunkan dosis substrat."),
    ("cyp3a4_substrat", "cyp3a4_induktor", "MODERATE", "Induksi CYP3A4", "Kadar obat substrat menurun → efek berkurang.", "Pantau efikasi; mungkin perlu naikkan dosis."),
    ("qt", "qt", "MAJOR", "Perpanjangan interval QT aditif", "Risiko aritmia (torsades de pointes).", "Hindari kombinasi; bila perlu pantau EKG & elektrolit."),
    ("nefrotoksik", "nefrotoksik", "MODERATE", "Nefrotoksisitas aditif", "Risiko gangguan fungsi ginjal.", "Pantau fungsi ginjal & jaga hidrasi."),
    ("serotonergik", "serotonergik", "MAJOR", "Serotonergik aditif", "Risiko sindrom serotonin.", "Hindari; pantau agitasi, hipertermia, klonus."),
]
NAMA_ID.update({
    "nifedipine": "Nifedipin", "felodipine": "Felodipin", "carbamazepine": "Karbamazepin", "ciclosporin": "Siklosporin",
    "tacrolimus": "Takrolimus", "quetiapine": "Kuetiapin", "ritonavir": "Ritonavir", "rifampicin": "Rifampisin",
    "phenytoin": "Fenitoin", "phenobarbital": "Fenobarbital", "haloperidol": "Haloperidol", "chlorpromazine": "Klorpromazin",
    "ondansetron": "Ondansetron", "azithromycin": "Azitromisin", "quinine": "Kuinin", "hydroxychloroquine": "Hidroksiklorokuin",
    "gentamicin": "Gentamisin", "amikacin": "Amikasin", "amitriptyline": "Amitriptilin", "domperidone": "Domperidon",
})

# ── Interaction rules: (classA, classB, tingkat, mekanisme, deskripsi, manajemen) ──
RULES = [
    ("warfarin", "nsaid", "MAJOR", "NSAID + antikoagulan", "Risiko perdarahan saluran cerna meningkat.", "Gunakan parasetamol; pantau INR & tanda perdarahan."),
    ("warfarin", "antiplatelet", "MAJOR", "Antikoagulan + antiplatelet aditif", "Risiko perdarahan serius.", "Hindari bila bisa; pantau INR."),
    ("warfarin", "quinolone", "MAJOR", "Inhibisi metabolisme warfarin", "INR meningkat, risiko perdarahan.", "Pantau INR; sesuaikan dosis."),
    ("warfarin", "macrolide", "MAJOR", "Inhibisi metabolisme warfarin", "INR meningkat.", "Pantau INR."),
    ("warfarin", "azole", "MAJOR", "Inhibisi CYP2C9", "INR meningkat tajam.", "Pantau INR; turunkan dosis warfarin."),
    ("warfarin", "metronidazole", "MAJOR", "Inhibisi CYP2C9", "INR meningkat tajam.", "Pantau INR; turunkan dosis."),
    ("warfarin", "amiodarone", "MAJOR", "Inhibisi metabolisme warfarin", "INR meningkat bertahap.", "Turunkan dosis warfarin 30-50%; pantau INR."),
    ("warfarin", "ssri", "MODERATE", "SSRI menambah risiko perdarahan", "Risiko perdarahan meningkat.", "Pantau tanda perdarahan."),
    ("warfarin", "corticosteroid", "MODERATE", "Risiko perdarahan/ulkus GI", "Perdarahan GI & perubahan INR.", "Pantau INR & keluhan GI."),
    ("clopidogrel", "ppi", "MODERATE", "Inhibisi CYP2C19", "Menurunkan efektivitas clopidogrel.", "Gunakan pantoprazol."),
    ("antiplatelet", "nsaid", "MODERATE", "Antiplatelet + NSAID", "Risiko perdarahan GI; ibuprofen menurunkan efek antiplatelet aspirin.", "Beri jeda; hindari pemakaian rutin bersama."),
    ("statin3a4", "macrolide", "MAJOR", "Inhibisi CYP3A4", "Risiko miopati/rhabdomiolisis (klaritromisin + simvastatin = kontraindikasi).", "Hentikan statin selama terapi atau ganti statin non-3A4."),
    ("statin3a4", "azole", "MAJOR", "Inhibisi CYP3A4", "Risiko rhabdomiolisis.", "Hindari; pertimbangkan rosuvastatin/pravastatin."),
    ("statin3a4", "ccbnd", "MODERATE", "Inhibisi CYP3A4", "Risiko miopati.", "Batasi dosis simvastatin (≤10-20mg)."),
    ("statin3a4", "amiodarone", "MAJOR", "Inhibisi CYP3A4", "Risiko miopati.", "Batasi simvastatin ≤20mg/hari."),
    ("statin3a4", "fibrate", "MAJOR", "Gangguan metabolisme statin", "Risiko rhabdomiolisis (gemfibrozil terburuk).", "Hindari gemfibrozil; fenofibrat lebih aman + pantau."),
    ("acei", "ksparing", "MAJOR", "Retensi kalium aditif", "Risiko hiperkalemia.", "Pantau kalium serum & fungsi ginjal."),
    ("arb", "ksparing", "MAJOR", "Retensi kalium aditif", "Risiko hiperkalemia.", "Pantau kalium serum & fungsi ginjal."),
    ("acei", "ksupp", "MAJOR", "Beban kalium", "Risiko hiperkalemia.", "Pantau kalium."),
    ("arb", "ksupp", "MAJOR", "Beban kalium", "Risiko hiperkalemia.", "Pantau kalium."),
    ("acei", "nsaid", "MODERATE", "NSAID menurunkan efek ACEi", "Tekanan darah naik & risiko ginjal (triple whammy bila + diuretik).", "Pantau TD & fungsi ginjal."),
    ("arb", "nsaid", "MODERATE", "NSAID menurunkan efek ARB", "Tekanan darah naik & risiko ginjal.", "Pantau TD & fungsi ginjal."),
    ("acei", "lithium", "MAJOR", "Menurunkan klirens litium", "Toksisitas litium.", "Pantau kadar litium."),
    ("digoxin", "diuretic", "MODERATE", "Hipokalemia akibat diuretik", "Hipokalemia memicu toksisitas digoksin.", "Pantau kalium & kadar digoksin."),
    ("digoxin", "amiodarone", "MAJOR", "Menurunkan klirens digoksin", "Toksisitas digoksin.", "Turunkan dosis digoksin ~50%; pantau kadar."),
    ("digoxin", "ccbnd", "MAJOR", "Meningkatkan kadar digoksin", "Toksisitas digoksin.", "Pantau kadar digoksin."),
    ("digoxin", "macrolide", "MAJOR", "Meningkatkan kadar digoksin", "Toksisitas digoksin.", "Pantau kadar digoksin."),
    ("digoxin", "ksparing", "MODERATE", "Meningkatkan kadar digoksin", "Toksisitas digoksin.", "Pantau kadar digoksin."),
    ("theophylline", "quinolone", "MAJOR", "Inhibisi CYP1A2", "Toksisitas teofilin.", "Pantau kadar teofilin."),
    ("theophylline", "macrolide", "MAJOR", "Inhibisi metabolisme teofilin", "Toksisitas teofilin.", "Pantau kadar; sesuaikan dosis."),
    ("methotrexate", "nsaid", "MAJOR", "Menurunkan ekskresi MTX", "Toksisitas metotreksat.", "Hindari NSAID pada dosis MTX tinggi; pantau."),
    ("methotrexate", "antifolate", "MAJOR", "Antifolat aditif", "Risiko mielosupresi berat.", "Hindari kombinasi."),
    ("allopurinol", "thiopurine", "MAJOR", "Inhibisi xanthine oxidase", "Risiko mielosupresi berat.", "Turunkan dosis azatioprin/6-MP 25-33%."),
    ("ssri", "serotonergic", "MAJOR", "Serotonergik aditif", "Risiko sindrom serotonin.", "Hindari; pantau gejala."),
    ("snri", "serotonergic", "MAJOR", "Serotonergik aditif", "Risiko sindrom serotonin.", "Hindari kombinasi."),
    ("ssri", "snri", "MAJOR", "Serotonergik aditif", "Risiko sindrom serotonin.", "Hindari kombinasi."),
    ("nitrate", "pde5", "CONTRAINDICATED", "Vasodilatasi aditif", "Hipotensi berat.", "Kontraindikasi; jeda minimal 24-48 jam."),
    ("nsaid", "corticosteroid", "MODERATE", "Iritasi GI aditif", "Risiko ulkus/perdarahan GI.", "Tambahkan gastroprotektor; pantau."),
    ("nsaid", "ksparing", "MODERATE", "Gangguan ginjal & kalium", "Risiko hiperkalemia & penurunan fungsi ginjal.", "Pantau kalium & ginjal."),
    ("nsaid", "diuretic", "MODERATE", "NSAID menurunkan efek diuretik", "Penurunan efek & risiko ginjal.", "Pantau TD, edema, fungsi ginjal."),
    ("opioid", "benzo", "MAJOR", "Depresi SSP/napas aditif", "Risiko sedasi berat & depresi napas.", "Hindari; bila perlu dosis minimal & pantau."),
    ("sulfonylurea", "azole", "MODERATE", "Inhibisi metabolisme sulfonilurea", "Risiko hipoglikemia.", "Pantau gula darah."),
    ("sulfonylurea", "quinolone", "MODERATE", "Gangguan glikemik", "Hipo/hiperglikemia.", "Pantau gula darah."),
]

RANK = {"MINOR": 1, "MODERATE": 2, "MAJOR": 3, "CONTRAINDICATED": 4}


CACHE_FILE = os.path.join(DATA, "_rxcui_cache.json")
UA = {"User-Agent": "racik-ddi/1.0 (+https://github.com/hilmanmustofaa/racik-ddi)"}


def rxcui_of(name, cache):
    key = NAME_FIX.get(name.lower(), name).lower().strip()
    if key in cache and cache[key] is not None:
        return cache[key]
    rx = None
    for search in (1, 2):
        for attempt in range(3):
            try:
                url = f"https://rxnav.nlm.nih.gov/REST/rxcui.json?name={urllib.parse.quote(key)}&search={search}"
                req = urllib.request.Request(url, headers=UA)
                with urllib.request.urlopen(req, timeout=15) as r:
                    ids = json.load(r).get("idGroup", {}).get("rxnormId")
                    if ids:
                        rx = int(ids[0]); break
                break  # got a valid (possibly empty) response → try next search mode
            except Exception:
                time.sleep(0.4 * (attempt + 1))
        if rx:
            break
    cache[key] = rx
    return rx


def main():
    os.makedirs(DATA, exist_ok=True)
    cache = json.load(open(CACHE_FILE)) if os.path.exists(CACHE_FILE) else {}
    names = sorted({n for v in CLS.values() for n in v} | {n for v in PROPS.values() for n in v})
    rx = {}
    for n in names:
        r = rxcui_of(n, cache)
        if r:
            rx[n] = r
    json.dump(cache, open(CACHE_FILE, "w"), ensure_ascii=False, indent=1)
    print(f"resolved {len(rx)}/{len(names)} drugs")
    if len(rx) < len(names) * 0.8:
        print("ABORT: too few resolved (RxNav issue) — not overwriting dataset. Rerun."); return

    # drug dictionary
    kelas_of = {}
    for cname, members in list(CLS.items()) + list(PROPS.items()):
        for m in members:
            kelas_of.setdefault(m, []).append(cname)
    drugs = []
    seen = set()
    for n in names:
        if n in rx and rx[n] not in seen:
            seen.add(rx[n])
            drugs.append({"rxcui": rx[n], "namaEn": n, "namaId": NAMA_ID.get(n, n.title()), "kelas": kelas_of.get(n, [])})

    # interactions (dedup by sorted rxcui pair, keep most severe)
    best = {}
    def apply(rules, groups):
        for ca, cb, sev, mek, desc, man in rules:
            for da in groups.get(ca, []):
                for db in groups.get(cb, []):
                    ra, rb = rx.get(da), rx.get(db)
                    if not ra or not rb or ra == rb:
                        continue
                    lo, hi = sorted((ra, rb))
                    key = (lo, hi)
                    cur = best.get(key)
                    if not cur or RANK[sev] > RANK[cur["tingkat"]]:
                        best[key] = {"rxcuiA": lo, "rxcuiB": hi, "tingkat": sev, "mekanisme": mek, "deskripsi": desc, "manajemen": man}
    apply(RULES, CLS)
    apply(PROP_RULES, PROPS)
    interactions = sorted(best.values(), key=lambda x: -RANK[x["tingkat"]])

    os.makedirs(DATA, exist_ok=True)
    meta = {"versi": "1.0.0", "sumber": "racik-ddi (kurasi mandiri, basis pengetahuan klinis publik)", "lisensi_data": "CC BY 4.0", "jumlahObat": len(drugs), "jumlahInteraksi": len(interactions)}
    json.dump(drugs, open(os.path.join(DATA, "drugs.json"), "w"), ensure_ascii=False, indent=1)
    json.dump(interactions, open(os.path.join(DATA, "interactions.json"), "w"), ensure_ascii=False, indent=1)
    json.dump(meta, open(os.path.join(DATA, "meta.json"), "w"), ensure_ascii=False, indent=1)
    print(f"wrote {len(drugs)} drugs, {len(interactions)} interactions")


if __name__ == "__main__":
    main()
