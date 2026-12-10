"""Build, install and check the private AGL data pack using the standard library."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import tempfile
import zipfile

from data_paths import ACTIVE, ARCHIVE_ROOT, DATA, HERE, INSTALLS, REPO

FORMAT = "fairy-agl-data-v1"
MANIFEST = "manifest.json"
DEFAULT_OUTPUT = HERE / "dist" / (FORMAT + ".zip")
RUNTIME_OUTPUT = HERE / "dist" / "fairy-agl-runtime-v1.zip"
LIBRARY_FILES = (
    "indexes/*.jsonl", "pdfs/*.pdf", "pdfs/soybean_sources.csv", "extractions/*.csv",
    "agronomic_supplement.json", "knowledge-extensions/**/*.json", "knowledge-extensions/**/*.jsonl",
    "covers/*.jpg", "covers/*.png", "pics/*.png", "crop-stages/*.png", "crop-stages/*.svg",
    "crop-stages/*.json",
)
REQUIRED = {"library/indexes/" + f + ".jsonl" for f in ("runs", "l3_neighbors", "agronomic_evidence")}
REQUIRED.update(("library/pics/star.png", "library/pics/Fairy.png", "library/pdfs/soybean_sources.csv",
                 "library/agronomic_supplement.json"))


def archived_name(name):
    p = PurePosixPath(name)
    if p.is_absolute() or ".." in p.parts or not p.parts or p.parts[0] != "validation_runs":
        raise ValueError(f"Invalid archived artifact path: {name}")
    return p.as_posix()


def rows(path):
    return [json.loads(line) for line in path.read_text(encoding="utf8").splitlines() if line.strip()]


def check_catalog(library, archive):
    runs = rows(library / "indexes/runs.jsonl")
    scenarios = [s.strip() for s in (REPO / "scripts/fullseason/l3_mini_20_scenario_ids.txt").read_text().splitlines()
                 if s.strip() and not s.lstrip().startswith("#")]
    if [r["scenario_id"] for r in runs] != scenarios or len(scenarios) != 20:
        raise ValueError("The pack must cover the canonical 20 L3-mini scenarios.")
    neighbors = rows(library / "indexes/l3_neighbors.jsonl")
    evidence = rows(library / "indexes/agronomic_evidence.jsonl")
    if {r["scenario_id"] for r in neighbors} != set(scenarios) or len(neighbors) != len(scenarios):
        raise ValueError("The L3 library has missing or duplicate scenario rankings.")
    fields = {"crop", "cultivar", "spacing", "depth", "width"}
    if {(r["scenario_id"], r["field"]) for r in evidence} != {(s, f) for s in scenarios for f in fields} or len(evidence) != 100:
        raise ValueError("Expected five distinct agronomic evidence rankings for each L3-mini scenario.")
    for group in evidence:
        for item in group["sources"]:
            name = item["document"]
            if PurePosixPath(name).name != name or not name.lower().endswith(".pdf"):
                raise ValueError("Invalid PDF filename in the evidence index.")
            src = item["source_id"]
            if not re.fullmatch(r"[0-9]{4}", src):
                raise ValueError("Invalid PDF source ID.")
            if not (library / "pdfs" / name).is_file() or not (library / "covers" / f"source-{src}.jpg").is_file():
                raise ValueError(f"Missing PDF or cover for {src}.")
    archives = set()
    for r in runs:
        archives.update(archived_name(name) for name in r["sources"].values())
        config = PurePosixPath("validation_runs") / r["batch"] / "config.json"
        archives.add(archived_name(config.as_posix()))
        path = archive / archived_name(r["sources"]["workflow"])
        if file_hash(path) != r["workflow_sha256"]:
            raise ValueError(f"Workflow digest mismatch for {r['scenario_id']}")
    for r in neighbors:
        for peer in r["neighbors"]:
            name = peer["workflow_path"]
            if name.startswith("validation_runs/"):
                archives.add(archived_name(name))
            else:
                p = PurePosixPath(name)
                if p.parent != PurePosixPath("knowledge-extensions/l3/workflows") or not (library / p).is_file():
                    raise ValueError("Missing or invalid extension workflow: " + name)
    for name in archives:
        if not (archive / name).is_file():
            raise ValueError(f"Missing archived input: {name}")
    return archives


def file_hash(path):
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for part in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(part)
    return digest.hexdigest()


def inputs():
    sources = {"archive/" + name: ARCHIVE_ROOT / name for name in check_catalog(DATA, ARCHIVE_ROOT)}
    for pattern in LIBRARY_FILES:
        for path in DATA.glob(pattern):
            if path.is_file() and not path.is_symlink():
                sources["library/" + path.relative_to(DATA).as_posix()] = path
    if REQUIRED - sources.keys():
        raise ValueError("Missing required inputs: " + ", ".join(sorted(REQUIRED - sources.keys())))
    return sources


def runtime_inputs():
    files = inputs()
    names = REQUIRED | {name for name in files if name.startswith(("archive/", "library/crop-stages/"))}
    sources = {}
    for group in rows(DATA / "indexes/agronomic_evidence.jsonl"):
        for entry in group["sources"]:
            sources[entry["source_id"]] = entry["document"]
            if entry.get("origin", "").startswith("extractions/"):
                names.add("library/" + entry["origin"])

    for source_id, document in sources.items():
        names.add("library/pdfs/" + document)
        names.add(f"library/covers/source-{source_id}.jpg")
        extraction = f"library/extractions/{source_id}.csv"
        if extraction in files:
            names.add(extraction)

    # Extension descriptors are read alongside the document or execution they identify.
    for descriptor in (DATA / "knowledge-extensions/pdfs").glob("*.json"):
        if json.loads(descriptor.read_text(encoding="utf-8"))["source_id"] in sources:
            names.add("library/" + descriptor.relative_to(DATA).as_posix())
    for group in rows(DATA / "indexes/l3_neighbors.jsonl"):
        for peer in group["neighbors"]:
            if peer["workflow_path"].startswith("knowledge-extensions/"):
                names.add("library/" + peer["workflow_path"])
                names.add(f"library/knowledge-extensions/l3/{peer['scenario_id']}.json")

    missing = names - files.keys()
    if missing:
        raise ValueError("Missing runtime data: " + ", ".join(sorted(missing)))
    return {name: files[name] for name in names}


def build(target, *, runtime=False):
    target = target.resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        raise ValueError("Choose a new output filename to preserve the existing package.")
    files = runtime_inputs() if runtime else inputs()
    entries = {}
    # Publish a complete archive only after ZipFile writes its central directory.
    with tempfile.NamedTemporaryFile(dir=target.parent, prefix=".packing-", delete=False) as temp:
        with zipfile.ZipFile(temp, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=3) as pack:
            for name, path in sorted(files.items()):
                digest = hashlib.sha256()
                with path.open("rb") as src, pack.open(name, "w") as dst:
                    size = 0
                    for part in iter(lambda: src.read(1024 * 1024), b""):
                        digest.update(part)
                        dst.write(part)
                        size += len(part)
                entries[name] = {"size": size, "sha256": digest.hexdigest()}
            pack.writestr(MANIFEST, json.dumps({"format": FORMAT, "files": entries}, sort_keys=True))
    os.rename(temp.name, target)
    print(f"{target}\n{len(entries)} files · {target.stat().st_size / (1024**2):.1f} MiB · SHA-256 {file_hash(target)}")


def manifest(pack):
    infos = pack.infolist()
    names = {i.filename for i in infos}
    if len(names) != len(infos) or MANIFEST not in names or pack.getinfo(MANIFEST).file_size > 32 * 1024**2:
        raise ValueError("Invalid or duplicate archive entries.")
    payload = pack.read(MANIFEST)
    spec = json.loads(payload)
    files = spec["files"]
    if spec["format"] != FORMAT or not isinstance(files, dict) or names != set(files) | {MANIFEST} or REQUIRED - files.keys():
        raise ValueError("Invalid or incomplete AGL data manifest.")
    for name, entry in files.items():
        p = PurePosixPath(name)
        if (p.as_posix() != name or p.is_absolute() or len(p.parts) < 2 or p.parts[0] not in {"library", "archive"}
                or any(x.startswith(".") or "\\" in x or ":" in x or not x.isprintable() for x in p.parts)
                or not re.fullmatch(r"[0-9a-f]{64}", entry["sha256"])
                or pack.getinfo(name).is_dir() or pack.getinfo(name).file_size != entry["size"]):
            raise ValueError(f"Invalid package entry: {name}")
    return files, hashlib.sha256(payload).hexdigest()


def unpack(pack, files, directory):
    if sum(e["size"] for e in files.values()) > shutil.disk_usage(directory).free:
        raise ValueError("Insufficient free space for the data pack.")
    for name, entry in files.items():
        path = directory / name
        path.parent.mkdir(parents=True, exist_ok=True)
        digest = hashlib.sha256()
        with pack.open(name) as src, path.open("xb") as dst:
            for part in iter(lambda: src.read(1024 * 1024), b""):
                digest.update(part)
                dst.write(part)
        if digest.hexdigest() != entry["sha256"]:
            raise ValueError(f"Integrity check failed: {name}")


def install(path):
    with zipfile.ZipFile(path) as pack:
        files, key = manifest(pack)
        INSTALLS.mkdir(exist_ok=True, parents=True)
        ACTIVE.parent.mkdir(exist_ok=True, parents=True)
        target = INSTALLS / key
        with (ACTIVE.parent / ".import-lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            if not target.exists():
                staging = Path(tempfile.mkdtemp(prefix=".import-", dir=INSTALLS))
                unpack(pack, files, staging)
                check_catalog(staging / "library", staging / "archive")
                staging.rename(target)
            else:
                for name, entry in files.items():
                    if file_hash(target / name) != entry["sha256"]:
                        raise ValueError("Previously installed content differs from this pack: " + name)
            with tempfile.NamedTemporaryFile(dir=ACTIVE.parent, mode="w", delete=False) as pointer:
                pointer.write(key + "\n")
            os.replace(pointer.name, ACTIVE)
    print(f"Installed {len(files)} files. Restart the local Web app to use this pack.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    cmds = parser.add_subparsers(dest="command", required=True)
    build_cmd = cmds.add_parser("build")
    build_cmd.add_argument("output", nargs="?", type=Path)
    build_cmd.add_argument("--runtime", action="store_true", help="Package the sources used by the indexed UI scenarios")
    cmds.add_parser("install").add_argument("zipfile", type=Path)
    cmds.add_parser("check")
    cmds.add_parser("paths")
    args = parser.parse_args()
    if args.command == "build":
        build(args.output or (RUNTIME_OUTPUT if args.runtime else DEFAULT_OUTPUT), runtime=args.runtime)
    elif args.command == "install":
        install(args.zipfile)
    elif args.command == "check":
        print(f"20 scenarios and 100 evidence rankings verified · {len(inputs())} package files available")
    else:
        print(f"Library: {DATA}\nArchived inputs: {ARCHIVE_ROOT / 'validation_runs'}")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, zipfile.BadZipFile) as exc:
        raise SystemExit(f"Data pack: {exc}") from None
