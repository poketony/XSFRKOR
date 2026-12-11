"""Build supported Freaks assets with paired resources and engine-specific fonts."""

import argparse
from contextlib import ExitStack
from importlib.metadata import version
import json
from pathlib import Path
import sys
from time import monotonic

import adv_text_tool as adv
import adv_resume
import database_text as db
import exp_batdat
import exp_ending_subtitles
import exp_ending_video
import exp_field
import exp_movie
import exp_executable
import exp_font
import exp_graphics
import exp_scripts
import exp_txd
from database_native import verify as verify_database
from font_tool import DEFAULT_FONT as DEFAULT_SHARED_FONT
from font_tool import font_container, missing_characters, original_font, validate_display_text, write_generated
from gothic import Gothic
import graphics_pipeline as graphics
import system_text as system
from system_native import verify as verify_system
import ui_labels
import mini_text
import mini_validation_cache
import mini_graphics
import prepare_originals
import save_assets
import gothic_punctuation as punctuation
import database_justify
from label_native import verify as verify_labels, verify_notice
from unpack_contents import digest
from unpack_disc import file_hash, safe_path

from build_paths import CAMPAIGN_MODULES, REPO, WORK
from adv_format import encode_text, require


DEFAULT_FONTS = {
    "shared": DEFAULT_SHARED_FONT,
    "mini": mini_text.mf.DEFAULT_FONT,
    "exp": exp_font.DEFAULT_FONT,
}
OUTPUT_FORMAT = "FREAKS-ASSET-OUTPUTS-v1"
UNIT_REPORTS = {
    "shared": ("adv", "database", "system", "labels", "font", "graphics"),
    "mini": ("mini",),
    "exp": ("exp",),
    "exp_graphics": ("exp_graphics",),
    exp_ending_video.UNIT: (exp_ending_video.UNIT,),
    "save_icon": ("save_icon",),
}


def plan_shared(adv_editors, database_editor, graphics_edits, font_path, system_editors, label_editors, progress):
    require(system_editors is None or set(system_editors) == set(system.COMPONENTS),
            "System editor set must contain exactly LNCH and ADV")
    require(label_editors is None or set(label_editors) == set(system.COMPONENTS),
            "Label editor set must contain exactly LNCH and ADV")
    progress("[2/9] ADV text and shared font")
    original = db.original_data()
    translations = db.parse_editor(database_editor, original)
    systems = {}
    for component in system.COMPONENTS:
        source = system.original_data(component)
        editor = system_editors[component] if system_editors is not None else system.export_text(source, component)
        systems[component] = source, system.parse_editor(editor, source, component)
    extra_characters = missing_characters(translations.values())
    if any(translations.values()):
        extra_characters.update(missing_characters(korean for _, _, korean in db.CATEGORY_HEADERS))
    extra_characters.update(missing_characters(text for _, texts in systems.values() for text in texts.values()))
    labels = {}
    for component, (source, _) in systems.items():
        editor = label_editors[component] if label_editors is not None else ui_labels.export_text(source, component)
        labels[component] = ui_labels.parse_editor(editor, source, component)
        extra_characters.update(missing_characters(labels[component].values()))
    prepared, adv_report, font_report = adv.plan_rebuild(
        adv_editors, DEFAULT_FONTS["shared"] if font_path is None else font_path,
        extra_characters=extra_characters, font_size=17 if font_path is None else 18,
        measure=punctuation.dialogue_width)
    mapping = {char: bytes.fromhex(code) for char, code in font_report["mapping"].items()} if font_report else {}
    font_data = next((data for path, data in prepared if path == WORK / "font/GOTHIC.bin"), None)
    if font_data is None:
        font_data = original_font()
    punctuation_font, punctuation_report = punctuation.adjust(font_data)
    dialogue_font, dialogue_report = punctuation.adjust(font_data, dialogue=True)
    translated_database = any(translations.values())
    narrow_fonts = {WORK / "rebuilt/ADV/DAT00/GOTHIC.DAT.new": font_container(dialogue_font)}
    if translated_database:
        narrow_fonts[WORK / "rebuilt/DTB/DAT00/GOTHIC.DAT.new"] = font_container(punctuation_font)
    prepared = [(path, narrow_fonts.get(path, raw)) for path, raw in prepared]
    if font_report is not None:
        font_report["punctuation"] = {**punctuation_report,
                                     "components": ["ADV", "DTB"] if translated_database else ["ADV"],
                                     "decoded_sha256": digest(punctuation_font),
                                     "adv_dialogue": {**dialogue_report, "decoded_sha256": digest(dialogue_font)}}
    progress("[3/9] Database and system text")
    database_font = punctuation_font if translated_database else font_data
    database_measure = punctuation.width if translated_database else db.width
    database_translations, database_mapping = translations, mapping
    justified = None
    if translated_database:
        justified = database_justify.prepare(translations, mapping, database_font, database_measure)
        database_font, database_measure = justified.font, justified.measure
        database_translations, database_mapping = justified.translations, justified.mapping
        database_container = font_container(database_font)
        prepared = [(path, database_container if path == WORK / "rebuilt/DTB/DAT00/GOTHIC.DAT.new" else raw)
                    for path, raw in prepared]
    patched, database_report = db.rebuild(original, database_translations, database_mapping,
                                         measure=database_measure, compact=translated_database)
    if translated_database:
        patched = db.patch_category_headers(patched, mapping)
        database_report["typography"] = punctuation_report
        database_report["justification"] = justified.report
    font = Gothic(font_data)
    for translations_by_component in labels.values():
        for text in translations_by_component.values():
            if text:
                validate_display_text(encode_text(text, mapping), font)
    database_face = Gothic(database_font)
    for entry in db.read_entries(patched, measure=database_measure):
        for raw in entry.texts:
            validate_display_text(raw, database_face)
    elf_overrides = {"DTB": patched}
    system_report = {}
    label_report = {}
    for component, (source, texts) in systems.items():
        measure = punctuation.dialogue_width if component == "ADV" else db.width
        output, info, label_report[component] = ui_labels.rebuild(source, texts, labels[component], mapping, component,
                                                               measure=measure)
        elf_overrides[component] = output
        for item in system.catalogue(source, component):
            if item.kind != "bios" and item.address in texts and texts[item.address]:
                validate_display_text(encode_text(texts[item.address], mapping), font)
        system_report[component] = info
    progress("[4/9] LNCH / ADV / DTB graphics")
    outputs, graphics_report = graphics.plan(graphics_edits, elf_overrides=elf_overrides, progress=progress,
                                             database_measure=database_measure)
    progress("[5/9] Final system, labels and database validation")
    adv_elf = system.COMPONENTS["ADV"]["file"]
    outputs[adv_elf] = adv_resume.install(outputs.get(adv_elf, systems["ADV"][0]))
    for component, (source, _) in systems.items():
        final = outputs.get(system.COMPONENTS[component]["file"], source)
        component_font = dialogue_font if component == "ADV" else font_data
        system_report[component]["native"] = verify_system(source, final, component, component_font)
        validator = verify_labels if component == "ADV" else verify_notice
        label_report[component]["native"] = validator(source, final, component_font)
    final_database = outputs.get("DTB/DTB.ELF", original)
    database_report["native"] = verify_database(final_database, database_font)
    auxiliary = graphics.previews(outputs, graphics_report)
    for path, data in prepared:
        if path.is_relative_to(WORK / "rebuilt"):
            name = path.relative_to(WORK / "rebuilt").as_posix().removesuffix(".new")
            require(name not in outputs, f"Conflicting pipeline output: {name}")
            outputs[name] = data
        else:
            auxiliary[path] = data
    return outputs, auxiliary, {"adv": adv_report, "database": database_report, "system": system_report,
                                "labels": label_report, "font": font_report, "graphics": graphics_report}


def plan_mini(mini_editors, font_path, graphics_edits, save_editor, progress, campaign_mode):
    require(mini_editors is None or set(mini_editors) == {"SYSTEM", "DICTIONARY"},
            "MINI editor set must contain exactly SYSTEM and DICTIONARY")
    progress("[6/9] MINI text, font and graphics")
    mini_outputs, mini_auxiliary, mini_report = mini_text.plan(
        system_editor=mini_editors["SYSTEM"] if mini_editors is not None else None,
        dictionary_editor=mini_editors["DICTIONARY"] if mini_editors is not None else None,
        font_path=DEFAULT_FONTS["mini"] if font_path is None else font_path,
        graphics_edits=graphics_edits, save_editor=save_editor)
    if campaign_mode is not None:
        require(campaign_mode in ("verify", "rebuild"), "Unknown MINI campaign build mode")
        progress("[6/9] MINI Korean campaign and versus stages")
        sys.path.insert(0, str(CAMPAIGN_MODULES))
        from build_958 import CAMPAIGN, plan as plan_campaign
        from boot_safety_958 import require_safe
        if mini_outputs:
            elf, rom = mini_outputs["MINI/MINI.ELF"], mini_outputs["MINI/WWROM.DAT"]
        else:
            from wwrom import originals
            elf, rom = originals()
        elf, rom, dictionary, stages, campaign = plan_campaign(CAMPAIGN, base=(elf, rom, mini_report))
        mini_outputs = {"MINI/MINI.ELF": elf, "MINI/WWROM.DAT": rom}
        versus_count = sum(p.get("mode") == "versus" for p in campaign["profiles"])
        summary = mini_report["campaign"] = {
            "solo": len(campaign["profiles"]) - versus_count, "versus": versus_count,
            "alphabet": campaign["alphabet_count"], "definitions": campaign["dictionary_layout"]["definitions"],
            "original_demo_stages": sorted(campaign["patch"]["demo_remaps"]),
            "korean_demo_stages": sorted(row["stage"] for row in campaign["patch"].get("korean_demos", ())),
            "inputs": campaign["source_sha256"],
            "definition_spacing": campaign["patch"]["definition_spacing"],
            "condition_spacing": campaign["patch"]["condition_spacing"],
            "random_personality": campaign["patch"]["random_personality"],
            "final_definition_layout": campaign["final_definition_layout"],
            "word_popup_layout": campaign["word_popup_layout"],
            "final_resource_heap": campaign["final_resource_heap"],
        }
        if campaign_mode == "verify":
            from verify_958 import verify as verify_campaign
            checked = verify_campaign(elf, rom, dictionary, stages, campaign)
            summary.update(route_moves=len(checked["native_route_steps"]), versus_openings=len(checked["versus"]),
                           native_dictionary_reads=checked["candidates"]["native_candidate_and_definition_reads"],
                           cursor_transfers=checked["cursor_transfers"])
            progress(f"[CHECK] {summary['route_moves']} MINI solo moves; {summary['versus_openings']} versus openings; "
                     f"{summary['cursor_transfers']} cursor transfers")
        else:
            require_safe(elf)
    return mini_outputs, mini_auxiliary, {"mini": mini_report}


def plan_exp(editors, font_path, *, txd_editors, field_editors, batdat_editor, movie_editors, executable_editor):
    require((editors is None) == (txd_editors is None), "EXP SB and TXD editors must be supplied together")
    require(editors is not None or all(value is None for value in
            (field_editors, batdat_editor, movie_editors, executable_editor)),
            "EXP field/battle/movie/executable text needs the EXP base editors")
    if editors is None:
        return {}, {}, {"exp": None}
    outputs, report = exp_scripts.plan_rebuild(
        editors, DEFAULT_FONTS["exp"] if font_path is None else font_path, txd_editors=txd_editors,
        field_editors=field_editors, batdat_editor=batdat_editor, movie_editors=movie_editors,
        executable_editor=executable_editor)
    return outputs, {}, {"exp": report}


def plan_exp_graphics(edits):
    outputs, report = exp_graphics.plan(edits or {})
    return outputs, {}, {"exp_graphics": report}


def plan_save_icon(edit):
    outputs, report = save_assets.plan_icon(edit)
    return outputs, {}, {"save_icon": report}


def output_rows(outputs):
    return [{"path": name, "size": data.stat().st_size, "sha256": file_hash(data)}
            if isinstance(data, Path) else {"path": name, "size": len(data), "sha256": digest(data)}
            for name, data in sorted(outputs.items())]


def plan(adv_editors, database_editor, graphics_edits, font_path=None, *, system_editors=None, label_editors=None,
         mini_editors=None, mini_graphics_edits=None, exp_editors=None, exp_txd_editors=None,
         exp_field_editors=None, exp_batdat_editor=None, exp_movie_editors=None, exp_executable_editor=None,
         exp_graphics_edits=None, save_icon_edit=None, mini_save_editor=None, progress=None, mini_campaign=None):
    if progress is None:
        progress = lambda message: None
    jobs = (
        lambda: plan_shared(adv_editors, database_editor, graphics_edits, font_path, system_editors, label_editors, progress),
        lambda: plan_mini(mini_editors, font_path, mini_graphics_edits, mini_save_editor, progress, mini_campaign),
        lambda: plan_exp(exp_editors, font_path, txd_editors=exp_txd_editors, field_editors=exp_field_editors,
                         batdat_editor=exp_batdat_editor, movie_editors=exp_movie_editors,
                         executable_editor=exp_executable_editor),
        lambda: plan_exp_graphics(exp_graphics_edits), lambda: plan_save_icon(save_icon_edit),
    )
    outputs, auxiliary, report = {}, {}, {}
    for job in jobs:
        fresh, evidence, details = job()
        require(not outputs.keys() & fresh.keys() and not auxiliary.keys() & evidence.keys(),
                "Conflicting pipeline output")
        outputs.update(fresh)
        auxiliary.update(evidence)
        report.update(details)
    report["outputs"] = output_rows(outputs)
    return outputs, auxiliary, report


def current_inputs(workspace=REPO):
    editors = {name: (workspace / "text" / (Path(name).stem + ".txt")).read_text(encoding="utf-8") for name in adv.ORIGINALS}
    return editors, (workspace / "text/DATABASE.txt").read_text(encoding="utf-8"), graphics.load_edits(workspace / "graphics")


def input_fingerprints(workspace, font_path):
    tools = workspace / "tools"
    fixed = ("Rebuild.bat", "tools/rebuild_assets.py", "tools/requirements.txt")
    files = [workspace / name for name in fixed]
    files.extend((workspace / "text").rglob("*.txt"))
    for directory in (workspace / "graphics", workspace / "graphics/EXP"):
        files.extend(path for path in directory.glob("*") if path.name.casefold().endswith("_kor.png"))
    files.extend((tools / "freaks").rglob("*.py"))
    files.extend(path for path in (tools / "build_data").rglob("*") if path.is_file() and path.suffix != ".md")
    ending_input = workspace / exp_ending_video.INPUT
    if ending_input.is_file():
        files.append(ending_input)
    ending_subtitle = workspace / exp_ending_subtitles.INPUT
    if ending_subtitle.is_file():
        files.append(ending_subtitle)
        font_dir = workspace / exp_ending_subtitles.FONT_DIR
        files.extend(path for file in exp_ending_subtitles.FONT_FILES.values()
                     if (path := font_dir / file).is_file())
    icon = Path(save_assets.IMAGE).stem.casefold() + "_kor.png"

    def owners(name, path):
        if name in (exp_ending_video.INPUT, exp_ending_subtitles.INPUT, "tools/freaks/exp_ending_video.py",
                    "tools/freaks/exp_ending_subtitles.py") or name.startswith(exp_ending_subtitles.FONT_DIR + "/"):
            return (exp_ending_video.UNIT,)
        if name.startswith("text/EXP/"):
            return ("exp",)
        if name.startswith("text/"):
            return ("mini",) if path.name.upper().startswith("MINI_") else ("shared",)
        if name.startswith("graphics/EXP/"):
            return ("exp_graphics",)
        if name.startswith("graphics/"):
            if path.name.casefold() == icon:
                return ("save_icon",)
            return ("mini",) if path.name.upper().startswith("MINI") else ("shared",)
        if name.startswith(("tools/freaks/mini_", "tools/build_data/mini/")) or name == "tools/freaks/wwrom.py":
            return ("mini",)
        if name.startswith("tools/freaks/exp_graphics") or name == "tools/build_data/exp/graphics-selection.json":
            return ("exp_graphics",)
        if name.startswith(("tools/freaks/exp_", "tools/freaks/audit_exp_", "tools/build_data/exp/")):
            return ("exp",)
        # Shared or unclassified tools invalidate every unit conservatively.
        return UNIT_REPORTS

    by_unit = {unit: {} for unit in UNIT_REPORTS}
    for path in sorted(files):
        name = path.relative_to(workspace).as_posix()
        checksum = file_hash(path)
        for unit in owners(name, path):
            by_unit[unit][name] = checksum
    environment = (sys.version, sys.platform,
                   {name: version(name) for name in ("capstone", "fonttools", "numpy", "Pillow", "unicorn")})
    fonts = DEFAULT_FONTS if font_path is None else {"override": Path(font_path)}
    font_ids = {name: (str(path.resolve()), file_hash(path)) for name, path in fonts.items()}
    for unit in DEFAULT_FONTS:
        by_unit[unit]["font"] = (font_path is None, font_ids[unit if font_path is None else "override"])
    if ending_input.is_file():
        by_unit[exp_ending_video.UNIT]["tools"] = exp_ending_video.tool_stamp(WORK)
    dotum = exp_ending_subtitles.dotum_path()
    if ending_subtitle.is_file() and dotum.is_file():
        by_unit[exp_ending_video.UNIT]["dotum"] = file_hash(dotum)
    return {unit: digest(json.dumps((environment, entries), sort_keys=True).encode("utf-8"))
            for unit, entries in by_unit.items()}


def last_success(workspace):
    try:
        saved = json.loads((workspace / "build.json").read_bytes())
        if saved["format"] != OUTPUT_FORMAT:
            return None
        report_bytes = (WORK / "evidence/pipeline-rebuild.json").read_bytes()
        if digest(report_bytes) != saved["report_sha256"]:
            return None
        report = json.loads(report_bytes)
        if report["outputs"] != saved["outputs"] or set(report["units"]) != set(UNIT_REPORTS):
            return None
        names = [row["path"] for row in report["outputs"]]
        owned = [name for record in report["units"].values() for name in record["outputs"]]
        if len(set(names)) != len(names) or sorted(owned) != sorted(names):
            return None
        return report
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return None


def reusable_rows(workspace, previous, unit, fingerprint):
    if previous is None:
        return None
    out_root = workspace / "rebuilt"
    try:
        record = previous["units"][unit]
        if record["inputs_sha256"] != fingerprint or not all(key in previous for key in UNIT_REPORTS[unit]):
            return None
        owned = set(record["outputs"])
        rows = [row for row in previous["outputs"] if row["path"] in owned]
        for row in rows:
            path = safe_path(out_root, row["path"])
            if (not row["path"].startswith(("SLPS_", "ADV/", "LNCH/", "DTB/", "MINI/", "EXP/"))
                    or not path.is_file() or path.stat().st_size != row["size"]
                    or path.with_name(path.name + ".partial").exists() or file_hash(path) != row["sha256"]):
                return None
        return rows
    except (OSError, ValueError, TypeError, KeyError):
        return None


def workspace_jobs(workspace, font_path, mode, progress, scratch):
    def read(name):
        return (workspace / "text" / name).read_text(encoding="utf-8")

    def exp_editors(names):
        return {name: read(exp_scripts.editor_name(name)) for name in names}

    def shared():
        return plan_shared(*current_inputs(workspace), font_path,
                           {c: read(system.editor_path(c).name) for c in system.COMPONENTS},
                           {c: read(ui_labels.editor_path(c).name) for c in system.COMPONENTS}, progress)

    def mini():
        with mini_validation_cache.reuse(mode == "rebuild", progress) as checks:
            outputs, auxiliary, report = plan_mini(
                {key: read("MINI_" + key + ".txt") for key in ("SYSTEM", "DICTIONARY")},
                font_path, mini_graphics.load_edits(workspace / "graphics"), read(save_assets.EDITOR), progress, mode)
        if checks is not None:
            report["mini"]["validation_cache"] = {"reused": checks.hits, "fresh": checks.misses}
        return outputs, auxiliary, report

    def exp():
        return plan_exp(exp_editors(exp_scripts.editors()), font_path, txd_editors=exp_editors(exp_txd.TABLES),
                        field_editors=exp_editors(exp_field.PROFILES), movie_editors=exp_editors(exp_movie.editors()),
                        batdat_editor=read(exp_scripts.editor_name(exp_batdat.NAME)),
                        executable_editor=read(exp_executable.EDITOR))

    def ending():
        source = workspace / exp_ending_video.INPUT
        subtitle = workspace / exp_ending_subtitles.INPUT
        if not source.is_file():
            require(not subtitle.is_file(), "EXP ending SRT requires video/EXP/t010700_KOR.mp4")
            return {}, {}, {exp_ending_video.UNIT: None}
        path, details = scratch.enter_context(exp_ending_video.encode(
            source, WORK, progress, subtitle=subtitle if subtitle.is_file() else None))
        return {exp_ending_video.OUTPUT: path}, {}, {exp_ending_video.UNIT: details}

    return {"shared": shared, "mini": mini, "exp": exp,
            "exp_graphics": lambda: plan_exp_graphics(exp_graphics.load_edits(workspace / "graphics")),
            "save_icon": lambda: plan_save_icon(save_assets.load_edit(workspace / "graphics")),
            exp_ending_video.UNIT: ending}


def execute(mode, font_path=None, *, workspace=REPO):
    with ExitStack() as scratch:
        return execute_with_scratch(mode, font_path, workspace, scratch)


def execute_with_scratch(mode, font_path, workspace, scratch):
    require(mode in ("verify", "rebuild"), "Unknown pipeline mode")
    workspace = Path(workspace).resolve()
    require(workspace == REPO.resolve(), "Asset workspace must be this repository")
    started = monotonic()

    def progress(message):
        print(f"[{monotonic() - started:7.1f}s] {message}", flush=True)

    progress(f"[START] {mode.upper()}: {workspace}")
    prepare_originals.check()
    rebuilding = mode == "rebuild"
    inputs = input_fingerprints(workspace, font_path) if rebuilding else {}
    previous = last_success(workspace) if rebuilding else None
    ending_output = safe_path(workspace / "rebuilt", exp_ending_video.OUTPUT)
    require(ending_output == workspace / "rebuilt" / exp_ending_video.OUTPUT,
            "EXP ending output must not be redirected")
    remove_ending = rebuilding and ending_output.exists() and not (workspace / exp_ending_video.INPUT).is_file()
    if remove_ending:
        old = next((row for row in (previous or {}).get("outputs", ()) if row["path"] == exp_ending_video.OUTPUT), None)
        require(old is not None and ending_output.is_file() and ending_output.stat().st_size == old["size"]
                and file_hash(ending_output) == old["sha256"],
                "An untracked EXP ending SFD exists in rebuilt; move it aside before rebuilding without the MP4")
    outputs, rows, units, report = {}, {}, {}, {}
    rebuilt_units = []
    for unit, build in workspace_jobs(workspace, font_path, mode, progress, scratch).items():
        known = reusable_rows(workspace, previous, unit, inputs[unit]) if rebuilding else None
        if known is not None:
            progress(f"[CACHE] {unit}: reused {len(known)} verified outputs")
            details = {key: previous[key] for key in UNIT_REPORTS[unit]}
        else:
            progress(f"[BUILD] {unit}")
            fresh, _, details = build()
            outputs.update(fresh)
            known = output_rows(fresh)
            rebuilt_units.append(unit)
        names = [row["path"] for row in known]
        require(not rows.keys() & set(names), "Conflicting incremental pipeline output")
        rows.update((row["path"], row) for row in known)
        units[unit] = {"inputs_sha256": inputs.get(unit), "outputs": names}
        report.update(details)
    if not rebuilt_units:
        progress(f"[PASS] All {len(rows)} outputs unchanged; no files written")
        return previous
    report.update({"units": units, "outputs": [rows[name] for name in sorted(rows)]})
    if mode == "rebuild":
        require(inputs == input_fingerprints(workspace, font_path),
                "Build inputs changed during rebuild; rerun with the final TXT/PNG files")
        progress("[9/9] Writing verified files and reports")
        for index, (name, data) in enumerate(outputs.items(), 1):
            if name == exp_ending_video.OUTPUT:
                exp_ending_video.publish(data, ending_output, rows[name])
            else:
                write_generated(workspace / "rebuilt" / name, data)
            progress(f"[WRITE {index}/{len(outputs)}] {name}")
        if remove_ending:
            ending_output.unlink()
            progress("[EXP ENDING] Removed the previous generated replacement; use the original")
        report_bytes = (json.dumps(report, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
        write_generated(WORK / "evidence/pipeline-rebuild.json", report_bytes)
        write_generated(workspace / "build.json",
                        (json.dumps({"format": OUTPUT_FORMAT, "report_sha256": digest(report_bytes),
                                     "outputs": report["outputs"]},
                                    ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    else:
        progress("[9/9] Verification complete; no files written")
    print(f"[ADV] {sum(row['changed'] for row in report['adv'])} changed texts")
    print(f"[DATABASE] {len(report['database']['changed'])} changed texts; {len(report['database']['moved'])} relocated")
    print(f"[SYSTEM] {sum(len(row['changed']) for row in report['system'].values())} changed texts")
    print(f"[LABELS] {sum(len(row['changed']) for row in report['labels'].values())} changed texts")
    print(f"[GRAPHICS] {sum(len(row['changed']) for row in report['graphics'])} changed images")
    print(f"[MINI] {len(report['mini']['system']['changed'])} UI texts; "
          f"{len(report['mini']['dictionary']['changed'])} definitions; "
          f"{report['mini']['font']['characters']}/{report['mini']['font'].get('safe_code_budget', 2350)} Hangul glyphs used")
    print(f"[MINI GRAPHICS] {len(report['mini']['graphics']['rebuild']['changed'])} changed images")
    campaign = report["mini"]["campaign"]
    print(f"[MINI PUZZLES] {campaign['solo']} solo and {campaign['versus']} versus stages; "
          f"{campaign['alphabet']} available Hangul tile IDs")
    print(f"[EXP] {len(report['exp']['scripts'])} changed scripts; "
          f"{sum(len(row['changed']) for row in report['exp']['txd'])} changed menu texts; "
          f"slot writer patched: {report['exp']['slot_writer_patched']}")
    print(f"[EXP FIELD] {sum(len(row['changed']) for row in report['exp']['fields'])} changed fields; "
          "ASCII spaces converted to fullwidth in changed fields")
    print(f"[EXP BATDAT] {len(report['exp']['batdat']['changed'])} changed name/description/message fields")
    print(f"[EXP MOVIE] {sum(len(row['changed']) for row in report['exp']['movies'])} changed captions; "
          f"movie allocation patched: {report['exp']['movie_loader_patched']}")
    print(f"[EXP EXECUTABLE] {len(report['exp']['executable']['changed'])} changed texts; "
          f"paired OV02: {report['exp']['executable']['paired_ov02']}")
    print(f"[EXP GRAPHICS] {len(report.get('exp_graphics', {}).get('changed', []))} changed images")
    print(f"[SAVE] Shared icon changed: {report.get('save_icon', {}).get('changed', False)}; "
          f"MINI browser title changed: {report['mini'].get('save', {}).get('changed', False)}")
    print(f"[PASS] {len(rows)} outputs ({len(outputs)} in rebuilt units)")
    print("[NOTE] Apply the listed outputs manually, then use the independent ROM builder.")
    if mode == "verify":
        print("[NO OUTPUT]")
    progress("[DONE] All stages completed")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("verify", "rebuild"))
    parser.add_argument("--font", type=Path)
    args = parser.parse_args()
    execute(args.mode, args.font)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError) as error:
        raise SystemExit(f"[ERROR] {error}")
