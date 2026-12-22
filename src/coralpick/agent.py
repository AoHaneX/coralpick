"""What an AI assistant may ask CoralPick (`CoralPick.exe --api`), independently of where it runs.

``state_op`` reads or changes the favorites and palettes, on the open window or on the saved preferences.
``handle`` answers a whole request: what needs no state (images, contrast, export) is computed here, the
rest goes through ``call_state``. Anything that would replace existing content asks for ``confirm`` first.
"""

from __future__ import annotations

import os
from collections.abc import Callable
from pathlib import Path
from typing import Any, NamedTuple

from . import __version__, analysis, export, images
from .color import RGB, parse_hex, to_hex
from .favorites import SLOTS, Favorites, normalize_slots
from .harmonies import harmonies
from .palettes import Palettes, clean_name

API_VERSION = 1
READ_OPS = frozenset({"state", "get_palette"})
WRITE_OPS = frozenset({"save_palette", "add_favorite", "load_palette"})

ASK = "Montrez ce changement à l'utilisateur ; rappelez avec confirm=true seulement après son accord."

Result = dict[str, Any]
CallState = Callable[[str, dict[str, Any], bool], Result]  # (op, args, dry_run)


class AgentError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code, self.message = code, message


class Library(NamedTuple):
    color: str
    favorites: Favorites
    palettes: Palettes
    history: list[str]


def _rgb(value: object) -> RGB:
    rgb = parse_hex(value) if isinstance(value, str) else None
    if rgb is None:
        raise AgentError("invalid_input", f"Couleur invalide : {value!r} (attendu : #RRGGBB).")
    return rgb


def _color(value: object) -> str:
    return to_hex(_rgb(value))


def describe(color: str) -> Result:
    rgb = _rgb(color)
    return {"hex": to_hex(rgb), "rgb": list(rgb)}


def _name(value: object) -> str:
    name = clean_name(value) if isinstance(value, str) else ""
    if not name:
        raise AgentError("invalid_input", "Le nom de la palette est vide.")
    return name


def _colors(value: object) -> list[str]:
    if not isinstance(value, list) or not 1 <= len(value) <= SLOTS:
        raise AgentError("invalid_input", f"Une palette contient de 1 à {SLOTS} couleurs.")
    return [_color(item) for item in value]


def _find(palettes: Palettes, name: str) -> str | None:
    """The saved name: exact, else the only one that differs by case."""
    if name in palettes:
        return name
    same = [other for other in palettes.names() if other.casefold() == name.casefold()]
    return same[0] if len(same) == 1 else None


def _existing(palettes: Palettes, value: object) -> str:
    found = _find(palettes, _name(value))
    if found is None:
        names = ", ".join(palettes.names()) or "aucune"
        raise AgentError("not_found", f"Palette inconnue : {value}. Palettes enregistrées : {names}.")
    return found


def _filled(slots: list[str | None]) -> list[Result]:
    return [describe(color) for color in slots if color]


def state_op(op: str, args: dict[str, Any], library: Library, dry_run: bool) -> tuple[Result, str | None]:
    """(answer, message for the window); the message is None when nothing changed."""
    favorites, palettes = library.favorites, library.palettes
    if op == "state":
        return {
            "color": describe(library.color),
            "favorites": favorites.slots,
            "history": list(library.history),
            "palettes": palettes.names(),
            "loaded_palette": palettes.current,
            "unsaved_changes": palettes.unsaved(favorites.slots),
        }, None

    if op == "get_palette":
        name = _existing(palettes, args.get("name"))
        return {"name": name, "colors": _filled(palettes.slots(name))}, None

    if op == "save_palette":
        name, colors = _name(args.get("name")), _colors(args.get("colors"))
        found = _find(palettes, name)
        name, slots = found or name, normalize_slots(colors)
        answer: Result = {"name": name, "colors": [describe(color) for color in colors]}
        if found is not None and palettes.slots(found) == slots:
            return {"saved": True, "unchanged": True, **answer}, None
        if found is not None and (dry_run or not args.get("confirm")):
            return {
                "saved": False,
                "needs_confirmation": True,
                **answer,
                "replaces": _filled(palettes.slots(found)),
                "next": ASK,
            }, None
        if dry_run:
            return {"saved": False, "dry_run": True, **answer}, None
        # The window follows the palette it shows, unless the user has changes that are not saved yet.
        shown = palettes.current == name and not palettes.unsaved(favorites.slots)
        palettes.put(name, slots)
        if shown:
            favorites.replace(slots)
        message = f"Assistant : palette « {name} » {'modifiée' if found else 'enregistrée'}"
        return {"saved": True, "replaced": found is not None, **answer}, message

    if op == "add_favorite":
        color = _color(args.get("color") or library.color)
        if color in favorites.slots:
            return {"added": False, "already_in_slot": favorites.slots.index(color) + 1, **describe(color)}, None
        if None not in favorites.slots:
            raise AgentError("full", f"Les {SLOTS} cases de favoris sont pleines ; libérez-en une dans CoralPick.")
        if dry_run:
            return {"added": False, "dry_run": True, **describe(color)}, None
        slot = favorites.slots.index(None)
        favorites.add(color)
        return {"added": True, "slot": slot + 1, **describe(color)}, f"Assistant : {color} ajoutée aux favoris"

    if op == "load_palette":
        name = _existing(palettes, args.get("name"))
        answer = {"name": name, "colors": _filled(palettes.slots(name))}
        unsaved = palettes.unsaved(favorites.slots)
        if palettes.current == name and not unsaved:
            return {"loaded": True, "unchanged": True, **answer}, None
        if unsaved and (dry_run or not args.get("confirm")):
            return {
                "loaded": False,
                "needs_confirmation": True,
                **answer,
                "unsaved_colors_that_would_be_lost": _filled(favorites.slots),
                "next": ASK,
            }, None
        if dry_run:
            return {"loaded": False, "dry_run": True, **answer}, None
        favorites.replace(palettes.load(name))
        return {"loaded": True, **answer}, f"Assistant : palette « {name} » chargée"

    raise AgentError("invalid_input", f"Opération inconnue : {op}")


def _absolute(value: object) -> Path:
    path = Path(value) if isinstance(value, str) and value and "\0" not in value else None
    if path is None or not path.is_absolute():
        raise AgentError("invalid_input", f"Chemin absolu attendu : {value!r}.")
    return path


def _extract(args: dict[str, Any], dry_run: bool, call_state: CallState) -> Result:
    path = _absolute(args.get("image"))
    count = args.get("count", SLOTS)
    if not isinstance(count, int) or not 1 <= count <= SLOTS:
        raise AgentError("invalid_input", f"Le nombre de couleurs va de 1 à {SLOTS}.")
    if not path.is_file():
        raise AgentError("not_found", f"Image introuvable : {path}")
    try:
        found = analysis.dominant_colors(images.opaque_pixels(path), count)
    except images.ImageError as error:
        raise AgentError("invalid_input", str(error)) from error
    colors = [{**describe(to_hex(rgb)), "proportion": round(share, 4)} for rgb, share in found]
    answer: Result = {"image": str(path), "colors": colors}
    if args.get("save_as"):
        answer["palette"] = call_state(
            "save_palette",
            {"name": args["save_as"], "colors": [c["hex"] for c in colors], "confirm": args.get("confirm")},
            dry_run,
        )
    return answer


def _export(args: dict[str, Any], dry_run: bool, call_state: CallState) -> Result:
    fmt = args.get("format")
    if fmt not in export.EXTENSIONS:
        raise AgentError("invalid_input", f"Format inconnu : {fmt}. Formats : {', '.join(export.EXTENSIONS)}.")
    if args.get("colors") is not None:
        name, colors = clean_name(str(args.get("name") or "")) or "Palette", _colors(args["colors"])
    else:
        saved = call_state("get_palette", {"name": args.get("name")}, False)
        name, colors = saved["name"], [color["hex"] for color in saved["colors"]]
    if not colors:
        raise AgentError("invalid_input", f"La palette « {name} » est vide.")

    answer: Result = {"name": name, "format": fmt}
    if args.get("output_path") is None:
        if fmt == "png":
            raise AgentError("invalid_input", "Un export PNG demande un chemin de sortie.")
        return {**answer, "content": export.render(fmt, name, colors)}

    path = _absolute(args["output_path"])
    if path.suffix.lower() != export.EXTENSIONS[fmt]:
        raise AgentError("invalid_input", f"Un export {fmt} se termine par {export.EXTENSIONS[fmt]}.")
    if not path.parent.is_dir():
        raise AgentError("not_found", f"Dossier introuvable : {path.parent}")
    answer["path"] = str(path)
    exists = path.exists()
    if exists and not args.get("confirm"):
        return {**answer, "written": False, "needs_confirmation": True, "next": "Le fichier existe déjà. " + ASK}
    if dry_run:
        return {**answer, "written": False, "dry_run": True, "replaces_existing_file": exists}
    temporary = path.with_name(f".{path.stem}.{os.getpid()}.tmp{path.suffix}")  # Qt reads the format from it
    try:
        if fmt == "png":
            if not images.swatch(name, colors).save(str(temporary)):
                raise OSError("PNG")
        else:
            temporary.write_text(export.render(fmt, name, colors), encoding="utf-8", newline="\n")
        os.replace(temporary, path)
    except OSError as error:
        raise AgentError("write_failed", f"Écriture impossible : {path} ({error.strerror or error})") from error
    finally:
        temporary.unlink(missing_ok=True)
    return {**answer, "written": True, "replaced_existing_file": exists}


def handle(op: str, args: dict[str, Any], dry_run: bool, call_state: CallState) -> Result:
    if op == "info":
        return {"api": API_VERSION, "version": __version__}
    if op in READ_OPS or op in WRITE_OPS:
        return call_state(op, args, dry_run)
    if op == "extract":
        return _extract(args, dry_run, call_state)
    if op == "export":
        return _export(args, dry_run, call_state)
    if op == "harmonies":
        color = _color(args["color"]) if args.get("color") else call_state("state", {}, False)["color"]["hex"]
        return {
            "color": describe(color),
            "harmonies": [{**describe(value), "kind": kind} for value, kind in harmonies(_rgb(color))],
        }
    if op in ("compare", "contrast"):
        first, second = (
            (args.get("first"), args.get("second"))
            if op == "compare"
            else (args.get("foreground"), args.get("background"))
        )
        a, b = _rgb(first), _rgb(second)
        if op == "compare":
            distance = analysis.delta_e2000(analysis.to_lab(a), analysis.to_lab(b))
            meaning = (
                "identiques à l'œil" if distance < 1
                else "très proches" if distance < 2
                else "proches" if distance < 10
                else "nettement différentes"
            )  # fmt: skip
            return {"first": describe(_color(first)), "second": describe(_color(second)),
                    "delta_e_2000": round(distance, 2), "meaning": meaning}  # fmt: skip
        ratio = analysis.contrast_ratio(a, b)
        return {
            "foreground": describe(_color(first)),
            "background": describe(_color(second)),
            "ratio": int(ratio * 100) / 100,
            "wcag": analysis.wcag(ratio),
        }  # fmt: skip  (never rounded up)
    raise AgentError("invalid_input", f"Opération inconnue : {op}")
