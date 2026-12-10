"""Local, reproducible agronomic retrieval. Run this module to rebuild both indexes."""
import csv
import json
import math
import os
import re
import subprocess
from collections import Counter
from functools import lru_cache
from pathlib import Path

if __package__:
    from .data_paths import DATA, ARCHIVE_ROOT, REPO
else:
    from data_paths import DATA, ARCHIVE_ROOT, REPO
ROOT = REPO
EXT = DATA / "knowledge-extensions"
INDEX = DATA / "indexes"
CATALOG = ROOT / "fairy/scenarios/farm_world_fullseason_v2/FarmARE_L3_scenario_EN.md"
ORACLES = ARCHIVE_ROOT / "validation_runs/oracle_140_verification_20261116/execution_workflows"
FIELDS = ("crop", "cultivar", "spacing", "depth", "width")

# Title and stress column use compact names (e.g. dryr5r6, lowfertility).
FACTORS = {
    "Weed pressure": r"weed|herbicide", "Residue": r"residue|straw", "Organic": r"organic",
    "Establishment": r"establishment|emergence|stand gap|replant|crust|planter skip",
    "Cold": r"cold|chill|frost|cool", "Mechanical operations": r"mechanical|machinery",
    "Low fertility": r"low.?fertility|low nutrient|nutrient carryover", "Nutrition": r"nutrient|nutriti|fertili|potassium|rhizobi",
    "Wet soil": r"wet|waterlog|poor.?drain|rain delay", "Disease": r"disease|fungicid",
    "High density": r"high.?density|dense canopy", "Soil trafficability": r"trafficability|wet soil|compacted",
    "Water deficit": r"drought|dryr5r6|dry patch|dryr5|water.?limit|water.?stress|dry pod|heatdry",
    "Irrigation": r"irrigat|water.?limit|water budget|water demand|fertigation",
    "Insect pressure": r"insect|aphid|leaf.?feeder|defoliat", "Reproductive stages": r"r5|r6|pod.?fill|grain.?fill",
    "Flowering": r"flowering|bloom", "Harvest": r"harvest|shattering|late.?grain",
    "Storage": r"storage|aeration", "Drying": r"dryer|drying|grain moisture|high.?moisture",
    "Local variation": r"zone|patch|edge|strip|gradient|headland", "Spray limits": r"spray|chemical|fungicide budget",
    "Time window": r"window|delay|staggered|late.?plant", "Operating limits": r"capacity|quota|budget|limit|lowcarbon|low carbon",
    "Wet harvest": r"late.?rain", "Cropping history": r"soy.?after.?soy|soyhistory|rotation",
    "Heat": r"(?<!w)heat|hot spell", "Light": r"radiation|cloudy", "Diagnosis": r"diagnos|confus|false|masked|misapplication",
}


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as handle:
        yield from csv.DictReader(handle)


def scenario_ids(file):
    return [s for line in (ROOT / "scripts/fullseason" / file).read_text().splitlines()
            if (s := line.partition("#")[0].strip())]


@lru_cache(maxsize=1)
def scenarios():
    result = {}
    for line in CATALOG.read_text().splitlines():
        parts = [x.strip() for x in line.strip().strip("|").split("|")]
        if len(parts) != 9 or not parts[0].startswith("scenario_full_season_"):
            continue
        key, name, primary, secondary, seeds, _, stress, _, _ = parts
        text = (name + " " + stress).lower()
        factors = [tag for tag, pattern in FACTORS.items() if re.search(pattern, text)]
        result[key] = dict(scenario_id=key, title=scenario_title(name), crop="Soybean",
                           cultivars=[display_variety(s) for s in seeds.split(",")],
                           primary=primary, secondary=secondary, stress=stress, tags=factors)
    for key, entry in additional_scenarios().items():
        if key in result:
            raise ValueError("Duplicate L3 scenario ID: " + key)
        result[key] = entry
    return result


def safe_member(directory, filename):
    if not isinstance(filename, str) or not filename or Path(filename).name != filename:
        raise ValueError("Expected a file name within " + str(directory))
    path = (directory / filename).resolve()
    if path.parent != directory.resolve() or not path.is_file():
        raise ValueError("Missing or unsafe source file: " + filename)
    return path


@lru_cache(maxsize=1)
def additional_scenarios():
    result = {}
    for path in sorted((EXT / "l3").glob("*.json")):
        r = json.loads(path.read_text())
        key = r["scenario_id"]
        if not re.fullmatch(r"[a-zA-Z0-9_-]+", key) or key != path.stem:
            raise ValueError("Extension ID must match its file name")
        if not r["cultivars"] or not isinstance(r["cultivars"], list) or not r["title"] or not r["stress"]:
            raise ValueError("Incomplete L3 extension: " + key)
        wf = safe_member(path.parent / "workflows", r["oracle_file"])
        raw = json.loads(wf.read_text())
        if not isinstance(raw, dict) or not any(isinstance(step, dict) and step.get("tool_name")
                and step.get("op_type") != "USER" and name != "briefing" for name, step in raw.items()):
            raise ValueError("Expected a native Oracle workflow with tool calls: " + key)
        context = dict(scenario_id=key, title=r["title"], crop=r.get("crop", "Soybean"),
                       cultivars=r["cultivars"], primary=r.get("primary", ""), secondary=r.get("secondary", ""),
                       stress=r["stress"], oracle_file=r["oracle_file"])
        text = (r["title"] + " " + r["stress"]).lower()
        context["tags"] = [t for t, pattern in FACTORS.items() if re.search(pattern, text) or t in r.get("tags", [])]
        result[key] = context
    return result


def extension_oracle_path(scenario_id):
    entry = additional_scenarios().get(scenario_id)
    if entry:
        return safe_member(EXT / "l3/workflows", entry["oracle_file"])
    return None


def scenario_title(name):
    phrases = {"wetcold":"wet, cold", "highdensity":"high-density", "poordrainage":"poor drainage",
               "coldspring":"cold spring", "wetjune":"wet June", "dryr5r6":"dry R5–R6",
               "laterain":"late rain", "coolwet":"cool, wet", "waterlimit":"water limit",
               "std":"standard", "fastdrain":"fast drainage",
               "lowfertility":"low fertility", "lowdensity":"low density", "wetdry":"wet/dry",
               "lowcarbon":"low carbon", "wetdisease":"wet-weather disease",
               "lategrain":"late grain", "highmoisture":"high moisture",
               "lowinput":"low input", "leafcolor":"leaf color", "lateplanting":"late planting",
               "soyhistory":"soybean history", "heatdry":"hot, dry", "limitedspray":"limited spray",
               "shortwindow":"short window", "waterlimited":"water-limited", "ndvi":"NDVI",
               "hn50":"Heihe 50", "ab":"A/B"}
    words = [phrases.get(w, re.sub(r"^(?:heinong|hn)([0-9]+)$", r"Heinong \1",
                      re.sub(r"^heihe([0-9]+)$", r"Heihe \1", w))) for w in name.lower().split()]
    title = " ".join(words)
    return title[:1].upper() + title[1:]


def display_variety(name):
    return re.sub(r"(?<=[a-z])(?=\d)", " ", name.strip().lower()).title()


def code(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


def features(s):
    vals = {("condition", t): 4 for t in s["tags"]}
    vals.update({("cultivar", t): 2.1 for t in s["cultivars"]})
    primary = re.search(r"Type \d+", s["primary"])
    if primary:
        vals["type", primary[0]] = 2
    for t in re.findall(r"Type \d+", s["secondary"]):
        vals.setdefault(("type", t), .8)
    return vals


def rank_neighbors(target, candidates, features_by_id, weights):
    q = features_by_id[target]
    result = []
    for key in candidates:
        other = extension_oracle_path(key)
        location = str(other.relative_to(DATA)) if other else str((ORACLES / (key + ".json")).relative_to(ARCHIVE_ROOT))
        c = features_by_id[key]
        common = q.keys() & c.keys()
        # Weighted Jaccard is symmetric, bounded and independent of run outcomes.
        numerator = sum(min(q.get(f, 0), c.get(f, 0)) * weights[f] for f in sorted(common))
        denominator = sum(max(q.get(f, 0), c.get(f, 0)) * weights[f] for f in sorted(q.keys() | c.keys()))
        score = round(numerator / denominator, 6)
        ranked = sorted(common, key=lambda f: (-min(q[f], c[f]) * weights[f], f))
        overlap = [f[1] for f in ranked if f[0] != "type"]
        reasons = overlap[:4] or [f[1] + " scenario family" for f in ranked]
        reason = "Shared " + ", ".join(reasons) + "." if reasons else "No shared indexed agronomic factors."
        result.append(dict(scenario_id=key, title=scenarios()[key]["title"], score=score,
                           tags=overlap[:3], shared_factors=[list(f) for f in ranked],
                           reason=reason, workflow_path=location))
    result.sort(key=lambda x: (-x["score"], x["scenario_id"]))
    for rank, entry in enumerate(result, 1):
        entry["rank"] = rank
    return result


@lru_cache(maxsize=1)
def documents():
    catalog = {}
    for r in rows(DATA / "pdfs/soybean_sources.csv"):
        key = r["id"].zfill(4)
        name = r["file"].strip()
        if not re.fullmatch(r"\d{4}", key) or Path(name).name != name or not name.lower().endswith(".pdf"):
            continue
        path = (DATA / "pdfs" / name).resolve()
        if path.parent == (DATA / "pdfs").resolve() and path.is_file():
            catalog[key] = dict(r, path=path)
    for manifest in sorted((EXT / "pdfs").glob("*.json")):
        meta = json.loads(manifest.read_text())
        key = meta["source_id"]
        if not re.fullmatch(r"[0-9]{4}", key) or key in catalog:
            raise ValueError("Invalid or duplicate PDF source ID: " + key)
        if not meta["title"].strip() or not meta["file"].lower().endswith(".pdf"):
            raise ValueError("PDF extensions require a title and local PDF")
        catalog[key] = dict(meta, path=safe_member(DATA / "pdfs", meta["file"]), date=meta.get("date", ""), manifest=manifest)
    return catalog


def document_path(source_id):
    return documents()[source_id]["path"]


def dump_lines(path, entries):
    INDEX.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    with temp.open("w", encoding="utf-8") as fh:
        for r in entries:
            fh.write(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n")
    os.replace(temp, path)


def rebuild():
    mini = scenario_ids("l3_mini_20_scenario_ids.txt")
    others = scenario_ids("formal_70_scenario_ids.txt")
    if set(mini) & set(others) or len(set(mini + others)) != len(mini) + len(others):
        raise ValueError("The scenario collections must be disjoint and unique")
    for s in others:
        if not (ORACLES / (s + ".json")).is_file():
            raise ValueError("Missing Oracle workflow for " + s)
    others += sorted(additional_scenarios())
    ff = {k: features(scenarios()[k]) for k in mini + others}
    counts = Counter(f for v in ff.values() for f in v)
    weights = {f: 1 + math.log((len(ff) + 1) / (n + 1)) for f, n in counts.items()}
    dump_lines(INDEX / "l3_neighbors.jsonl", (
        dict(scenario_id=s, context=scenarios()[s], method="agronomic-weighted-jaccard-v1",
             neighbors=rank_neighbors(s, others, ff, weights)) for s in mini))
    pool = source_records()
    dump_lines(INDEX / "agronomic_evidence.jsonl", (
        rank_evidence(scenarios()[s], field, pool) for s in mini for field in FIELDS))
    library_data.cache_clear()


@lru_cache(maxsize=1)
def library_data():
    def records(filename):
        with (INDEX / filename).open() as fh:
            yield from map(json.loads, fh)
    data = {r["scenario_id"]: dict(context=r["context"], neighbors=r["neighbors"],
                                    evidence={field: [] for field in FIELDS})
            for r in records("l3_neighbors.jsonl")}
    for r in records("agronomic_evidence.jsonl"):
        data[r["scenario_id"]]["evidence"][r["field"]] = r["sources"]
    return data


def get_library(scenario_id):
    if scenario_id in library_data():
        return library_data()[scenario_id]
    # Other batches may reference additional L3s. Preserve replay and edit access.
    return dict(context={}, neighbors=[], evidence={f: [] for f in FIELDS})


TITLES = {
    "0002": "Straw return and planting density in Acheng", "0004": "Climate and soybean yield in Fujin",
    "0022": "Plant spacing in a dense soybean trial", "0025": "Tillage, straw return and soybean yield",
    "0027": "Soybean yield improvement handbook", "0034": "Four-row ridge planting trial",
    "0037": "Planting density across soybean cultivars", "0052": "Long-term phosphorus inputs in black soil",
    "0054": "Potassium inputs in black-soil soybean", "0065": "Seedling drought tolerance after rewatering",
    "0075": "Drought resistance in spring soybean seedlings", "0081": "Warming and drought in Hailun",
    "0084": "Fujin soybean geographical indication", "0091": "National crop cultivar catalogue",
    "0096": "Heilongjiang crop production systems", "0131": "Heilongjiang cultivar zoning",
    "0139": "Heilongjiang soybean production standard", "0188": "Sclerotinia stem rot management in soybean",
}


def record(source_id, record_id, field, value, conditions, kind, page, *, cultivars=(), tags=(), region="", locator="", origin="", priority=0):
    doc = documents()[source_id]
    return dict(source_id=source_id, record_id=record_id, field=field, value=value,
                title=TITLES.get(source_id, doc["title"]), year=doc["date"][:4],
                conditions=conditions, kind=kind, page=page, locator=locator, region=region,
                cultivars=list(cultivars), tags=list(tags), origin=origin,
                document=doc["file"], priority=priority)


def source_records():
    pool = []
    for src, doc in documents().items():
        path = DATA / "extractions" / (src + ".csv")
        if not path.exists():
            continue
        for r in rows(path):
            if not r["record_id"] or not r["locator"]:
                continue
            pool.extend(extracted(src, r))
    for src, doc in documents().items():
        if "manifest" in doc:
            if not doc.get("records"):
                raise ValueError("Missing PDF evidence records: " + src)
            seen = set()
            for item in doc["records"]:
                if (item["field"] not in FIELDS or not item["record_id"] or item["record_id"] in seen
                        or not isinstance(item["page"], int) or item["page"] < 1
                        or not all(isinstance(item[k], str) and item[k].strip() for k in ("kind","value","conditions"))):
                    raise ValueError("Invalid evidence record for " + src)
                seen.add(item["record_id"])
                pool.append(record(src, **item, origin=str(doc["manifest"].relative_to(DATA))))
    for r in json.loads((DATA / "agronomic_supplement.json").read_text()):
        if r["source_id"] not in documents():
            raise ValueError("Missing PDF for " + r["record_id"])
        pool.append(record(**r, origin="agronomic_supplement.json"))
    return pool


def extracted(src, r):
    """Index only the measured field. Row gaps, stand density and tillage are different quantities."""
    rid = r["record_id"]
    actions = json.loads(r["action_parameters_json"] or "{}")
    if not isinstance(actions, dict):
        actions = {}
    loc = r["locator"]
    page_match = re.search(r"PDF\s+pp?\.\s*(\d+)", loc, re.I)
    page = int(page_match[1]) if page_match else None
    # First physical pages were checked against the printed folios of these local PDFs.
    first_printed = {"0005":1,"0018":57,"0021":119,"0046":148,"0048":71,"0052":116,
                     "0054":17,"0058":31,"0062":22,"0064":111,"0065":1,"0067":1,"0068":526}
    if page is None and src in first_printed:
        printed = re.search(r"\bpp?\.\s*(\d+)", loc, re.I)
        if printed and int(printed[1]) >= first_printed[src]:
            page = int(printed[1]) - first_printed[src] + 1
    if page is None:
        # Methods or abstract cited by the corresponding extraction (physical PDF page).
        page = {"0032":1, "0037":3, "0038":1, "0074":2, "0075":1, "0080":2,"0081":1}.get(src)
    if src == "0084":
        match = re.search(r"p\.\s*(54[01])", loc)
        page = int(match[1]) if match else None
    if src == "0022":
        page = 10
    elif src == "0034":
        page = 3
    elif src == "0002":
        page = 3
    elif src == "0004":
        page = 3
    elif rid == "0065-cultivar-55":
        page = 3
    region = (r["location"] or r["applies_to_region"] or r["site_name"]).split(";")[0]
    cvs = [re.sub(r"\s*\([^)]*\)", "", x).strip() for x in r["cultivar"].split(";") if x.strip()]
    text = " ".join([r["decision"], r["treatment"], r["planting_system"], r["recommendation"], doc_title(src)]).lower()
    tags = [t for t, pattern in FACTORS.items() if re.search(pattern, text)]
    kind = {"0027": "Regional guidance", "0084": "Regional standard",
            "0065": "Pot trial", "0004": "Study setting"}.get(src, "Study setting")
    def make(f, value, conditions, priority=0):
        if rid == "0084-narrow-45cm":
            conditions = "Double-row precision sowing on a 45 cm ridge in Fujin, with plants 10 cm apart. A separate flat-sown branch is also described."
        return record(src, rid, f, value, conditions, kind, page, region=region, tags=tags,
                      cultivars=cvs, locator=loc, origin="extractions/" + src + ".csv", priority=priority)
    def cm(v):
        return ("–".join(str(x) for x in v) if isinstance(v, list) else str(v)) + " cm"
    # The crop supplied the study population; this alone does not recommend sowing it.
    if re.search(r"soybean|glycine max", r["crop"], re.I):
        if rid == "0027-NE-001":
            yield make("crop", "Spring soybean", "Northeast guidance on soybean rotation after maize, sorghum, potato or wheat.", 12)
        elif rid == "0084-eligible-cultivars":
            yield make("crop", "Soybean", "Protected-origin production in the specified Fujin area.", 5)
        elif src not in {"0027", "0084"}:
            yield make("crop", "Soybean", r["decision"].rstrip(".") + (". Cultivar: " + ", ".join(cvs[:2]) if cvs else "") + ".", 0)
    if rid == "0027-NE-010":
        yield make("cultivar", "Locally adapted", "Select high-yielding, stress-tolerant cultivars suited to the local heat zone and market.", 8)
    elif cvs and src not in {"0027", "0084"}:
        if len(cvs) == 1 and len(cvs[0]) < 48 and cvs[0].isascii():
            note = r["decision"].rstrip(".") + "."
            if rid == "0065-cultivar-55":
                note = "Classified as sensitive after two seedling drought and rewatering cycles. Pot experiment."
            yield make("cultivar", cvs[0], note)
    elif rid == "0084-eligible-cultivars":
        yield make("cultivar", "Heinong 35 and others", "One of six examples named in the Fujin protected-origin standard.", 2)
    for key in ("plant_spacing_cm", "average_plant_spacing_cm"):
        if key in actions:
            cond = r["recommendation"] or "Within-row spacing at " + r["planting_density_plants_ha"] + " plants/ha for " + ", ".join(cvs) + "."
            yield make("spacing", cm(actions[key]), cond, 3 if rid in {"0084-longsan", "0022-wild-250000"} else 0)
    width = r["ridge_width_cm"] or actions.get("ridge_width_cm") or actions.get("ridge_width_cm_for_ridged_option")
    if width and re.fullmatch(r"\d+(\.\d+)?", str(width)):
        cond = r["recommendation"] or "Ridge width in " + str(r["treatment"] or r["decision"]).strip(".") + "."
        yield make("width", cm(float(width) if float(width) % 1 else int(float(width))), cond, 2 if rid in {"0084-narrow-45cm","0034-pooled-D"} else 0)
    if rid == "0084-depth":
        yield make("depth", "4–6 cm", "General sowing depth in Fujin. Uplands 4–5 cm, low-lying fields 2–3 cm.", 5)
    elif "sowing_depth_cm" in actions and (src != "0004" or rid == "0004-baseline"):
        cond = r["recommendation"] or "Historical rain-fed practice for Kenong 30 in the Fujin model."
        yield make("depth", cm(actions["sowing_depth_cm"]), cond, 5)
    elif "sowing_depth_cm_max" in actions:
        yield make("depth", "Up to " + cm(actions["sowing_depth_cm_max"]), r["recommendation"] + " Root rot management.", 1)


def doc_title(src):
    return TITLES.get(src, documents()[src]["title"])


def rank_evidence(context, field, pool):
    target = {code(c) for c in context["cultivars"]}
    result = {}
    for e in pool:
        if e["field"] != field:
            continue
        matched = sorted(c for c in e["cultivars"] if code(c) in target)
        overlaps = sorted(set(context["tags"]) & set(e["tags"]))
        guidance = ("guidance" in e["kind"].lower() or "standard" in e["kind"].lower()
                    or "catalogue" in e["kind"].lower())
        if e.get("exact_only") and not matched:
            continue
        if field == "cultivar":
            scope = "Exact cultivar" if matched else ("Regional selection" if not e["cultivars"] else "Other cultivar")
        else:
            scope = "Exact cultivar" if matched else ("Crop-level evidence" if field == "crop" else "Conditional transfer")
        region_score = (3 if "harbin" in e["region"].lower() else
                        2 if "heilongjiang" in e["region"].lower() else 1 if "northeast" in e["region"].lower() else 0)
        score = (45 if matched else 0) + min(4, len(overlaps))*6 + (12 if guidance else 0) + region_score + e["priority"]
        entry = dict(e, score=score, scope=scope, matched_cultivars=matched, matched_factors=overlaps)
        entry.pop("priority")
        best = result.get(e["source_id"])
        if best is None or (-score, e["record_id"]) < (-best["score"], best["record_id"]):
            result[e["source_id"]] = entry
    sources = sorted(result.values(), key=lambda r: (-r["score"], r["source_id"]))
    for i, entry in enumerate(sources, 1):
        entry["rank"] = i
    return dict(scenario_id=context["scenario_id"], field=field,
                method="field-applicability-v1", sources=sources)


def render_covers():
    dest = DATA / "covers"
    dest.mkdir(exist_ok=True)
    source_ids = {e["source_id"] for lib in library_data().values()
                  for group in lib["evidence"].values() for e in group}
    for source_id in sorted(source_ids):
        pdf = document_path(source_id)
        base = dest / ("source-" + source_id)
        if not base.with_suffix(".jpg").exists() or base.with_suffix(".jpg").stat().st_mtime < pdf.stat().st_mtime:
            try:
                import pypdfium2 as pdfium
            except ImportError:
                pdfium = None
            if pdfium is not None:
                with pdfium.PdfDocument(str(pdf)) as source:
                    page = source[0]
                    scale = 250 / max(page.get_size())
                    bitmap = page.render(scale=scale)
                    bitmap.to_pil().convert("RGB").save(base.with_suffix(".jpg"), quality=88)
                    bitmap.close()
                    page.close()
                continue
            subprocess.run(["pdftoppm", "-f", "1", "-l", "1", "-scale-to", "250", "-jpeg",
                            "-singlefile", str(pdf), str(base)], check=True, stderr=subprocess.DEVNULL)


if __name__ == "__main__":
    rebuild()
    render_covers()
    print("Indexed", len(library_data()), "scenarios and their agronomic evidence.")
