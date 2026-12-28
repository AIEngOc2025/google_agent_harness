"""Couches d'infrastructure du harnais hybride PLE (synchronisées avec harness.py)."""

import csv
import hashlib
import json
import math
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

EXCEL_ERROR_TOKENS = ("#REF!", "#NAME?", "#VALUE!", "#DIV/0!", "#N/A", "#NUM!")
OBSOLETE_DOC_TOKENS = ("CANCELLED", "SUPERSEDED", "90_ARCHIVE")


class PLEHarnessConfig:
    """Couche 1 : Configuration globale des répertoires et budgets du harnais PLE."""

    MAX_EXECUTION_TIME_SEC: int = 21600  # Budget strict de 6 heures d'agent
    STRICT_SAFETY_GATE_G: bool = True

    def __init__(
        self,
        work_dir: Optional[Path] = None,
        scratch_dir: Optional[Path] = None,
        output_dir: Optional[Path] = None,
    ):
        base = Path(work_dir).resolve() if work_dir else Path("/workspace/knowledge")
        self.ENVIRONMENT_DIR: Path = base
        self.SCRATCH_DIR: Path = (
            Path(scratch_dir).resolve() if scratch_dir else (base / ".ple_scratch")
        )
        self.OUTPUT_DIR: Path = (
            Path(output_dir).resolve() if output_dir else base
        )


class DocumentMetadataIndexer:
    """Couche 2 : Indexation et détection des fichiers distracteurs de l'environnement."""

    DISTRACTOR_KEYWORDS = ("superseded", "old", "obsolete", "draft", "deprecated", "archive")

    def __init__(self, root_dir: Path):
        self.root_dir = Path(root_dir)
        self.inventory: Dict[str, Any] = {}

    def build_index(self) -> Dict[str, Any]:
        """Scanne récursivement le dossier de travail en ignorant les dossiers cachés."""
        file_list: List[Dict[str, Any]] = []
        if self.root_dir.exists():
            for path in sorted(self.root_dir.rglob("*")):
                if not path.is_file():
                    continue
                rel_parts = path.relative_to(self.root_dir).parts
                if any(part.startswith(".") or part == "__pycache__" for part in rel_parts):
                    continue

                lower_name = path.name.lower()
                is_distractor = any(kw in lower_name for kw in self.DISTRACTOR_KEYWORDS)
                file_list.append(
                    {
                        "rel_path": str(path.relative_to(self.root_dir)),
                        "extension": path.suffix.lower(),
                        "size_bytes": path.stat().st_size,
                        "is_distractor": is_distractor,
                    }
                )

        self.inventory = {
            "total_files": len(file_list),
            "formats": sorted({f["extension"] for f in file_list}),
            "files": file_list,
        }
        return self.inventory


class CodeAsActionExecutor:
    """Couche 3 : Moteur d'exécution de scripts Python dans le contexte de la tâche."""

    @staticmethod
    def run_script(
        script_path: Path,
        cwd: Optional[Path] = None,
        timeout_sec: int = 300,
    ) -> Dict[str, Any]:
        """Exécute un script Python et capture stdout/stderr de manière bornée."""
        run_cwd = str(cwd) if cwd else str(script_path.parent)
        try:
            result = subprocess.run(
                [sys.executable, str(script_path)],
                cwd=run_cwd,
                capture_output=True,
                text=True,
                timeout=timeout_sec,
                check=False,
            )
            return {
                "success": result.returncode == 0,
                "stdout": result.stdout[-4000:],
                "stderr": result.stderr[-4000:],
                "returncode": result.returncode,
            }
        except subprocess.TimeoutExpired:
            return {
                "success": False,
                "error": f"Timeout d'exécution dépassé ({timeout_sec}s).",
                "returncode": -1,
            }
        except Exception as exc:
            return {"success": False, "error": str(exc), "returncode": -1}


class HardConstraintGateVerifier:
    """Couche 4 : Vérificateur local garantissant la porte logique éliminatoire G = 1."""

    def __init__(self, scratch_dir: Path, requirements_file: Optional[Path] = None):
        self.scratch_dir = Path(scratch_dir)
        self.requirements_file = requirements_file

    def verify_hard_constraints(
        self, calculation_results: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        @definition : Contrôle le bilan d'audit physique (.ple_scratch/gate_report.json).
        @args/params : calculation_results (Optional[Dict[str, Any]]) - dictionnaire optionnel.
        @return : Dict[str, Any] - {'passed': bool, 'reason': str, 'details': dict}.
        """
        data = calculation_results
        if data is None:
            report_path = self.scratch_dir / "gate_report.json"
            if not report_path.exists():
                return {
                    "passed": False,
                    "reason": (
                        "Fichier .ple_scratch/gate_report.json manquant. "
                        "Exécute un script de vérification physique et enregistre ce bilan JSON avant de conclure."
                    ),
                    "details": {},
                }
            try:
                data = json.loads(report_path.read_text(encoding="utf-8"))
            except Exception as exc:
                return {
                    "passed": False,
                    "reason": f"Erreur de lecture dans gate_report.json : {exc}",
                    "details": {},
                }

        if not isinstance(data, dict):
            return {
                "passed": False,
                "reason": "Le contenu de gate_report.json doit être un objet JSON.",
                "details": {},
            }

        # Contrôles physiques et normatifs locaux dérivés de l'énoncé
        failures: List[str] = []
        if data.get("clash_count", 0) != 0:
            failures.append(f"clash_count={data.get('clash_count')}")
        if data.get("schema_valid", True) is not True:
            failures.append("schema_valid=False")
        if data.get("all_code_limits_respected", True) is not True:
            failures.append("all_code_limits_respected=False")
        if data.get("max_voltage_drop_pct", 0.0) > 3.0:
            failures.append(
                f"max_voltage_drop_pct={data.get('max_voltage_drop_pct')}>3.0"
            )
        if data.get("max_temperature_c", 0.0) > 90.0:
            failures.append(
                f"max_temperature_c={data.get('max_temperature_c')}>90.0"
            )
        failed_list = data.get("failed_constraints", [])
        if isinstance(failed_list, list) and len(failed_list) > 0:
            failures.append(f"failed_constraints={failed_list}")
        if data.get("all_hard_constraints_passed", True) is not True:
            failures.append("all_hard_constraints_passed=False")
        if data.get("phase1_standalone_passed", True) is not True:
            failures.append("phase1_standalone_passed=False")
        if data.get("objective_within_budget", True) is not True:
            failures.append("objective_within_budget=False")

        gate_g = len(failures) == 0
        return {
            "passed": gate_g,
            "details": data,
            "reason": "OK"
            if gate_g
            else (
                "Violation d'une contrainte physique ou normative stricte "
                f"(G = 0) : {', '.join(failures)}."
            ),
        }


class DeliverablePackager:
    """Couche 5 : Audit final des livrables générés dans le répertoire de sortie."""

    def __init__(self, output_dir: Path, initial_files: Optional[Set[str]] = None):
        self.output_dir = Path(output_dir)
        self.initial_files: Set[str] = set(initial_files) if initial_files else set()
        self._initial_solution_sha256: Optional[str] = None
        sol_path = self.output_dir / "output" / "solution.py"
        if "output/solution.py" in self.initial_files and sol_path.is_file():
            self._initial_solution_sha256 = hashlib.sha256(
                sol_path.read_bytes()
            ).hexdigest()
        # Empreinte du stub initial submission/model.ifc pour détecter un remplacement sur place
        self._initial_model_ifc_sha256: Optional[str] = None
        model_ifc_path = self.output_dir / "submission" / "model.ifc"
        if model_ifc_path.is_file():
            self._initial_model_ifc_sha256 = hashlib.sha256(
                model_ifc_path.read_bytes()
            ).hexdigest()

    @staticmethod
    def _check_ifc_buildings(ifc_path: Path) -> Optional[str]:
        """
        @definition : Vérifie qu'un fichier IFC contient au moins une entité IfcBuilding.
        @args/params : ifc_path (Path) - chemin vers le fichier .ifc à inspecter.
        @return : Optional[str] - message d'erreur ou None si valide.
        """
        if not ifc_path.exists() or ifc_path.stat().st_size == 0:
            return f"{ifc_path.name}: empty or missing IFC file"
        try:
            import ifcopenshell

            # Ouverture via ifcopenshell pour vérifier la présence d'entités IfcBuilding
            model = ifcopenshell.open(str(ifc_path))
            if not model.by_type("IfcBuilding"):
                return f"{ifc_path.name}: no IfcBuilding entities"

            # Validation stricte du schéma EXPRESS (attributs obligatoires, types, relations)
            try:
                import ifcopenshell.validate as ifc_validate

                json_logger = ifc_validate.json_logger()
                try:
                    ifc_validate.validate(model, json_logger, express_rules=True)
                except TypeError:
                    ifc_validate.validate(model, json_logger)
                statements = getattr(json_logger, "statements", []) or []
                if statements:
                    first = statements[0]
                    first_msg = (
                        first.get("message", str(first))
                        if isinstance(first, dict)
                        else str(first)
                    )
                    return (
                        f"{ifc_path.name}: {len(statements)} schema/EXPRESS violations, "
                        f"first: {first_msg}"
                    )
            except ImportError:
                pass
            return None
        except ImportError:
            # Repli textuel si ifcopenshell n'est pas installé
            text = ifc_path.read_text(encoding="utf-8", errors="ignore").upper()
            if "IFCBUILDING(" not in text:
                return f"{ifc_path.name}: no IfcBuilding entities"
            return None
        except Exception as exc:
            return f"{ifc_path.name}: invalid IFC ({exc})"

    @staticmethod
    def _get_ifc_length_unit(ifc_path: Path) -> Optional[str]:
        """
        @definition : Lit l'unité SI de longueur (METRE, MILLIMETRE, etc.) d'un fichier IFC4.
        @args/params : ifc_path (Path) - chemin vers le fichier .ifc à inspecter.
        @return : Optional[str] - nom canonique de l'unité ('METRE', 'MILLIMETRE', ...) ou None.
        """
        try:
            import ifcopenshell

            model = ifcopenshell.open(str(ifc_path))
            for unit in model.by_type("IfcSIUnit"):
                if getattr(unit, "UnitType", None) != "LENGTHUNIT":
                    continue
                name = str(getattr(unit, "Name", "") or "").upper()
                prefix = getattr(unit, "Prefix", None)
                if name == "METRE" and not prefix:
                    return "METRE"
                if name == "METRE" and str(prefix).upper() == "MILLI":
                    return "MILLIMETRE"
                if prefix:
                    return f"{str(prefix).upper()}_{name}"
                return name or None
            return None
        except Exception:
            return None

    @staticmethod
    def _check_ifc_unit_parity(
        ifc_path: Path, reference_ifc: Path
    ) -> Optional[str]:
        """
        @definition : Compare l'unité de longueur d'un IFC livré à celle d'un IFC de référence (ex. docs/example.ifc).
        @args/params : ifc_path (Path) - IFC livré ; reference_ifc (Path) - IFC de référence du contrat.
        @return : Optional[str] - message d'erreur en cas de divergence, sinon None.
        """
        ref_unit = DeliverablePackager._get_ifc_length_unit(reference_ifc)
        if not ref_unit:
            return None
        actual_unit = DeliverablePackager._get_ifc_length_unit(ifc_path)
        if actual_unit != ref_unit:
            return (
                f"{ifc_path.name}: length unit mismatch "
                f"({actual_unit or 'UNSET'} != expected {ref_unit} from {reference_ifc.name}); "
                f"set unit.assign_unit(..., length={{'is_metric': True, 'raw': '{ref_unit}'}})"
            )
        return None

    @staticmethod
    def _extract_footprint_area_m2(
        entity: Any, unit_to_m: float = 1.0
    ) -> Optional[float]:
        """
        @definition : Calcule l'aire d'emprise au sol (m2) de la représentation Body d'une entité IFC4.
        @args/params : entity (Any) - entité IfcBuilding ; unit_to_m (float) - facteur vers mètres.
        @return : Optional[float] - aire d'emprise en m2 ou None si absente.
        """
        rep = getattr(entity, "Representation", None)
        area_m2 = 0.0
        if rep is not None:
            raw_items: List[Any] = []
            for shape_rep in getattr(rep, "Representations", ()) or ():
                for item in getattr(shape_rep, "Items", ()) or ():
                    if hasattr(item, "is_a") and item.is_a("IfcMappedItem"):
                        src = getattr(item, "MappingSource", None)
                        mapped = getattr(src, "MappedRepresentation", None) if src else None
                        for sub in getattr(mapped, "Items", ()) or ():
                            raw_items.append(sub)
                    else:
                        raw_items.append(item)

            scale2 = unit_to_m * unit_to_m
            for item in raw_items:
                swept = getattr(item, "SweptArea", None)
                if swept is None:
                    continue
                if hasattr(swept, "is_a") and swept.is_a("IfcRectangleProfileDef"):
                    xdim = float(getattr(swept, "XDim", 0.0) or 0.0)
                    ydim = float(getattr(swept, "YDim", 0.0) or 0.0)
                    area_m2 += abs(xdim * ydim) * scale2
                elif hasattr(swept, "is_a") and swept.is_a("IfcCircleProfileDef"):
                    rad = float(getattr(swept, "Radius", 0.0) or 0.0)
                    area_m2 += math.pi * rad * rad * scale2
                else:
                    outer = getattr(swept, "OuterCurve", None)
                    pts_obj = getattr(outer, "Points", None) if outer is not None else None
                    coord_list = getattr(pts_obj, "CoordList", pts_obj) if pts_obj is not None else None
                    pts_2d: List[Tuple[float, float]] = []
                    if isinstance(coord_list, (list, tuple)):
                        for pt in coord_list:
                            coords = getattr(pt, "Coordinates", pt)
                            if isinstance(coords, (list, tuple)) and len(coords) >= 2:
                                pts_2d.append((float(coords[0]), float(coords[1])))
                    if len(pts_2d) >= 3:
                        # Formule du lacet (shoelace) pour l'aire exacte du polygone 2D
                        shoelace = sum(
                            pts_2d[i][0] * pts_2d[(i + 1) % len(pts_2d)][1]
                            - pts_2d[(i + 1) % len(pts_2d)][0] * pts_2d[i][1]
                            for i in range(len(pts_2d))
                        )
                        area_m2 += abs(shoelace) * 0.5 * scale2

        if area_m2 > 0.0:
            return area_m2

        # Repli via la boîte englobante XY si aucun profil SweptArea exploitable
        aabb = DeliverablePackager._extract_entity_aabb_mm(entity, unit_to_m * 1000.0)
        if aabb is not None:
            fallback = ((aabb[3] - aabb[0]) * (aabb[4] - aabb[1])) / 1_000_000.0
            if fallback > 0.0:
                return fallback
        return None

    @staticmethod
    def _extract_world_footprint_poly_2d(
        entity: Any, unit_to_m: float = 1.0
    ) -> Optional[Any]:
        """
        @definition : Construit le polygone 2D monde (m) d'un IfcBuilding via shapely.
        @args/params : entity (Any) - entité IfcBuilding ; unit_to_m (float) - facteur vers mètres.
        @return : Optional[Any] - shapely Polygon ou None si indisponible.
        """
        try:
            from shapely.geometry import Polygon, box as shapely_box
        except ImportError:
            return None

        base_mat: Any = None
        placement = getattr(entity, "ObjectPlacement", None)
        if placement is not None:
            try:
                from ifcopenshell.util.placement import get_local_placement

                base_mat = get_local_placement(placement)
            except Exception:
                tx, ty, tz = 0.0, 0.0, 0.0
                cur = placement
                while cur is not None:
                    rel_p = getattr(cur, "RelativePlacement", None)
                    loc = getattr(rel_p, "Location", None) if rel_p else None
                    coords = getattr(loc, "Coordinates", None) if loc else None
                    if isinstance(coords, (list, tuple)) and len(coords) >= 2:
                        tx += float(coords[0])
                        ty += float(coords[1])
                        tz += float(coords[2]) if len(coords) > 2 else 0.0
                    cur = getattr(cur, "PlacementRelTo", None)
                base_mat = [
                    [1.0, 0.0, 0.0, tx],
                    [0.0, 1.0, 0.0, ty],
                    [0.0, 0.0, 1.0, tz],
                    [0.0, 0.0, 0.0, 1.0],
                ]

        rep = getattr(entity, "Representation", None)
        if rep is not None:
            raw_items: List[Any] = []
            for shape_rep in getattr(rep, "Representations", ()) or ():
                for item in getattr(shape_rep, "Items", ()) or ():
                    if hasattr(item, "is_a") and item.is_a("IfcMappedItem"):
                        src = getattr(item, "MappingSource", None)
                        mapped = (
                            getattr(src, "MappedRepresentation", None) if src else None
                        )
                        for sub in getattr(mapped, "Items", ()) or ():
                            raw_items.append(sub)
                    else:
                        raw_items.append(item)

            for item in raw_items:
                swept = getattr(item, "SweptArea", None)
                if swept is None:
                    continue
                local_xy: List[Tuple[float, float]] = []
                if hasattr(swept, "is_a") and swept.is_a("IfcRectangleProfileDef"):
                    hx = abs(float(getattr(swept, "XDim", 0.0) or 0.0)) / 2.0
                    hy = abs(float(getattr(swept, "YDim", 0.0) or 0.0)) / 2.0
                    pos2d = getattr(swept, "Position", None)
                    loc2d = getattr(pos2d, "Location", None) if pos2d else None
                    c2d = (
                        getattr(loc2d, "Coordinates", (0.0, 0.0))
                        if loc2d
                        else (0.0, 0.0)
                    )
                    cx = float(c2d[0]) if len(c2d) > 0 else 0.0
                    cy = float(c2d[1]) if len(c2d) > 1 else 0.0
                    local_xy = [
                        (cx - hx, cy - hy),
                        (cx + hx, cy - hy),
                        (cx + hx, cy + hy),
                        (cx - hx, cy + hy),
                    ]
                elif hasattr(swept, "is_a") and swept.is_a("IfcCircleProfileDef"):
                    rad = abs(float(getattr(swept, "Radius", 0.0) or 0.0))
                    pos2d = getattr(swept, "Position", None)
                    loc2d = getattr(pos2d, "Location", None) if pos2d else None
                    c2d = (
                        getattr(loc2d, "Coordinates", (0.0, 0.0))
                        if loc2d
                        else (0.0, 0.0)
                    )
                    cx = float(c2d[0]) if len(c2d) > 0 else 0.0
                    cy = float(c2d[1]) if len(c2d) > 1 else 0.0
                    local_xy = [
                        (
                            cx + rad * math.cos(2.0 * math.pi * k / 16.0),
                            cy + rad * math.sin(2.0 * math.pi * k / 16.0),
                        )
                        for k in range(16)
                    ]
                else:
                    outer = getattr(swept, "OuterCurve", None)
                    pts_obj = getattr(outer, "Points", None) if outer is not None else None
                    coord_list = (
                        getattr(pts_obj, "CoordList", pts_obj)
                        if pts_obj is not None
                        else None
                    )
                    if isinstance(coord_list, (list, tuple)):
                        for pt in coord_list:
                            coords = getattr(pt, "Coordinates", pt)
                            if isinstance(coords, (list, tuple)) and len(coords) >= 2:
                                local_xy.append((float(coords[0]), float(coords[1])))

                if len(local_xy) < 3:
                    continue

                item_mat = base_mat
                item_pos = getattr(item, "Position", None)
                if item_pos is not None:
                    try:
                        from ifcopenshell.util.placement import get_axis2placement

                        pos_mat = get_axis2placement(item_pos)
                        item_mat = pos_mat if base_mat is None else (base_mat @ pos_mat)
                    except Exception:
                        pass

                world_xy: List[Tuple[float, float]] = []
                for lx, ly in local_xy:
                    wx, wy, _ = DeliverablePackager._transform_point_4x4(
                        item_mat, (lx, ly, 0.0)
                    )
                    world_xy.append((wx * unit_to_m, wy * unit_to_m))
                poly = Polygon(world_xy)
                if not poly.is_valid:
                    poly = poly.buffer(0)
                if poly.area > 0.0:
                    return poly

        aabb = DeliverablePackager._extract_entity_aabb_mm(entity, unit_to_m * 1000.0)
        if aabb is not None:
            return shapely_box(
                aabb[0] / 1000.0,
                aabb[1] / 1000.0,
                aabb[3] / 1000.0,
                aabb[4] / 1000.0,
            )
        return None

    @staticmethod
    def _extract_site_road_polylines(
        model: Any,
    ) -> List[Tuple[str, List[Tuple[float, float]], float]]:
        """
        @definition : Extrait les polylignes routières JSON stockées dans les Psets d'IfcSite (ex. DCD_Networks).
        @args/params : model (Any) - modèle IFC ouvert via ifcopenshell.
        @return : List[Tuple[str, List[Tuple[float, float]], float]] - liste de (road_id, points_xy, width_m).
        """
        roads: List[Tuple[str, List[Tuple[float, float]], float]] = []

        def _parse_pts(raw_pts: Any) -> List[Tuple[float, float]]:
            pts: List[Tuple[float, float]] = []
            # Prise en charge GeoJSON ({"type": "LineString", "coordinates": [...]})
            if isinstance(raw_pts, dict) and isinstance(
                raw_pts.get("coordinates"), (list, tuple)
            ):
                raw_pts = raw_pts["coordinates"]
            if isinstance(raw_pts, (list, tuple)):
                for p in raw_pts:
                    if isinstance(p, (list, tuple)) and len(p) >= 2:
                        try:
                            pts.append((float(p[0]), float(p[1])))
                        except (TypeError, ValueError):
                            continue
                    elif isinstance(p, dict) and "x" in p and "y" in p:
                        try:
                            pts.append((float(p["x"]), float(p["y"])))
                        except (TypeError, ValueError):
                            continue
            return pts

        def _extract_entry(entry: Any, fallback_id: str) -> None:
            if isinstance(entry, dict):
                rid = str(
                    entry.get("id")
                    or entry.get("name")
                    or entry.get("road_id")
                    or fallback_id
                )
                width_m = 0.0
                for wkey in ("width_m", "width"):
                    wval = entry.get(wkey)
                    if isinstance(wval, (int, float)) and not isinstance(wval, bool):
                        width_m = float(wval)
                        break
                pts: List[Tuple[float, float]] = []
                for pkey in (
                    "geom",
                    "points",
                    "coords",
                    "coordinates",
                    "polyline",
                    "path",
                    "vertices",
                ):
                    if pkey in entry:
                        pts = _parse_pts(entry[pkey])
                        if len(pts) >= 2:
                            break
                if len(pts) < 2 and isinstance(entry.get("geometry"), dict):
                    pts = _parse_pts(entry["geometry"].get("coordinates"))
                if len(pts) < 2 and "start" in entry and "end" in entry:
                    pts = _parse_pts([entry["start"], entry["end"]])
                if len(pts) >= 2:
                    roads.append((rid, pts, width_m))
            elif isinstance(entry, (list, tuple)):
                pts = _parse_pts(entry)
                if len(pts) >= 2:
                    roads.append((fallback_id, pts, 0.0))

        for site in model.by_type("IfcSite"):
            for rel in getattr(site, "IsDefinedBy", ()) or ():
                pdef = getattr(rel, "RelatingPropertyDefinition", None)
                if (
                    pdef is None
                    or not hasattr(pdef, "is_a")
                    or not pdef.is_a("IfcPropertySet")
                ):
                    continue
                for prop in getattr(pdef, "HasProperties", ()) or ():
                    pname = str(getattr(prop, "Name", "") or "").lower()
                    nom_val = getattr(prop, "NominalValue", None)
                    raw_val = (
                        getattr(nom_val, "wrappedValue", nom_val)
                        if nom_val is not None
                        else None
                    )
                    if not isinstance(raw_val, str):
                        continue
                    stripped = raw_val.strip()
                    if not (
                        stripped.startswith("{")
                        or stripped.startswith("[")
                        or any(tok in pname for tok in ("road", "network", "payload"))
                    ):
                        continue
                    try:
                        data = json.loads(stripped)
                    except (json.JSONDecodeError, ValueError):
                        continue

                    if isinstance(data, dict) and "roads" in data:
                        raw_roads = data["roads"]
                        if isinstance(raw_roads, list):
                            for idx, entry in enumerate(raw_roads):
                                _extract_entry(entry, f"ROAD_{idx + 1}")
                        elif isinstance(raw_roads, dict):
                            for rkey, entry in raw_roads.items():
                                _extract_entry(entry, str(rkey))
                    if isinstance(data, dict) and isinstance(data.get("networks"), list):
                        for idx, entry in enumerate(data["networks"]):
                            if not isinstance(entry, dict):
                                continue
                            entry_type = str(
                                entry.get("type") or entry.get("kind") or ""
                            ).lower()
                            if "road" in entry_type:
                                _extract_entry(entry, f"ROAD_{idx + 1}")
                    elif isinstance(data, list) and "road" in pname:
                        for idx, entry in enumerate(data):
                            _extract_entry(entry, f"ROAD_{idx + 1}")
        return roads

    @staticmethod
    def _check_ifc_reference_contract(
        ifc_path: Path, reference_ifc: Path, work_dir: Optional[Path] = None
    ) -> List[str]:
        """
        @definition : Vérifie la parité géométrique (Body IfcBuilding), des Psets/propriétés, la cohérence GFA/niveaux et les contraintes programmatiques d'agent_view.json.
        @args/params : ifc_path (Path) - IFC livré ; reference_ifc (Path) - IFC de référence (ex. docs/example.ifc) ; work_dir (Optional[Path]) - racine du workspace.
        @return : List[str] - anomalies de contrat détectées (vide si conforme).
        """
        issues: List[str] = []
        try:
            import ifcopenshell

            ref_model = ifcopenshell.open(str(reference_ifc))
            model = ifcopenshell.open(str(ifc_path))

            # A. Parité Body tessellable sur chaque IfcBuilding si la référence en porte
            ref_bldgs_have_rep = any(
                getattr(b, "Representation", None) is not None
                for b in ref_model.by_type("IfcBuilding")
            )
            if ref_bldgs_have_rep:
                ifc_geom = None
                try:
                    import ifcopenshell.geom as _ifc_geom

                    ifc_geom = _ifc_geom
                except ImportError:
                    ifc_geom = None

                missing_body: List[str] = []
                geom_settings = ifc_geom.settings() if ifc_geom is not None else None
                for bldg in model.by_type("IfcBuilding"):
                    bname = str(
                        getattr(bldg, "Name", None) or f"IfcBuilding#{bldg.id()}"
                    )
                    if getattr(bldg, "Representation", None) is None:
                        missing_body.append(bname)
                        continue
                    if ifc_geom is not None and geom_settings is not None:
                        try:
                            shape = ifc_geom.create_shape(geom_settings, bldg)
                            verts = getattr(
                                getattr(shape, "geometry", None), "verts", ()
                            )
                            if not verts:
                                missing_body.append(bname)
                        except Exception:
                            missing_body.append(bname)
                if missing_body:
                    issues.append(
                        f"{ifc_path.name}: IfcBuilding missing tessellatable Body geometry "
                        f"({', '.join(missing_body[:6])}); attach "
                        "geometry.add_slab_representation + geometry.assign_representation + "
                        "geometry.edit_object_placement directly on each IfcBuilding "
                        "(not only on IfcBuildingStorey)"
                    )

            # B. Parité des Psets et propriétés sur IfcSite et IfcBuilding (ex. DCD_Networks, DCD_Layout)
            def _entity_pset_schema(entity: Any) -> Dict[str, Set[str]]:
                schema: Dict[str, Set[str]] = {}
                for rel in getattr(entity, "IsDefinedBy", ()) or ():
                    pdef = getattr(rel, "RelatingPropertyDefinition", None)
                    if (
                        pdef is not None
                        and hasattr(pdef, "is_a")
                        and pdef.is_a("IfcPropertySet")
                    ):
                        pname = getattr(pdef, "Name", None)
                        if not pname:
                            continue
                        key = str(pname)
                        props = schema.setdefault(key, set())
                        for prop in getattr(pdef, "HasProperties", ()) or ():
                            prop_name = getattr(prop, "Name", None)
                            if prop_name:
                                props.add(str(prop_name))
                return schema

            def _merge_pset_schemas(entities: List[Any]) -> Dict[str, Set[str]]:
                merged: Dict[str, Set[str]] = {}
                for ent in entities:
                    for pname, pkeys in _entity_pset_schema(ent).items():
                        merged.setdefault(pname, set()).update(pkeys)
                return merged

            ref_site_schema = _merge_pset_schemas(list(ref_model.by_type("IfcSite")))
            if ref_site_schema:
                actual_site_schema = _merge_pset_schemas(list(model.by_type("IfcSite")))
                missing_psets = sorted(set(ref_site_schema) - set(actual_site_schema))
                if missing_psets:
                    issues.append(
                        f"{ifc_path.name}: IfcSite missing required Pset(s) from "
                        f"{reference_ifc.name}: {', '.join(missing_psets)}"
                    )
                for pname, req_keys in sorted(ref_site_schema.items()):
                    if pname not in actual_site_schema or not req_keys:
                        continue
                    missing_keys = sorted(req_keys - actual_site_schema[pname])
                    if missing_keys:
                        issues.append(
                            f"{ifc_path.name}: IfcSite Pset '{pname}' missing required "
                            f"properties from {reference_ifc.name}: {', '.join(missing_keys)}"
                        )

            # C. Parité Pset/propriétés communes à tous les IfcBuilding de la référence
            ref_bldgs = list(ref_model.by_type("IfcBuilding"))
            ref_bldg_common: Dict[str, Set[str]] = {}
            if ref_bldgs:
                bldg_schemas = [_entity_pset_schema(b) for b in ref_bldgs]
                common_psets = set.intersection(*(set(s) for s in bldg_schemas))
                for pname in sorted(common_psets):
                    common_keys = set.intersection(*(s[pname] for s in bldg_schemas))
                    ref_bldg_common[pname] = common_keys
            if ref_bldg_common:
                missing_bldg_props: List[str] = []
                for bldg in model.by_type("IfcBuilding"):
                    bname = str(
                        getattr(bldg, "Name", None) or f"IfcBuilding#{bldg.id()}"
                    )
                    actual_bldg_schema = _entity_pset_schema(bldg)
                    bldg_gaps: List[str] = []
                    for pname, req_keys in sorted(ref_bldg_common.items()):
                        if pname not in actual_bldg_schema:
                            bldg_gaps.append(pname)
                        else:
                            m_keys = sorted(req_keys - actual_bldg_schema[pname])
                            if m_keys:
                                bldg_gaps.append(
                                    f"{pname}.{', '.join(m_keys)}"
                                )
                    if bldg_gaps:
                        missing_bldg_props.append(
                            f"{bname}({'; '.join(bldg_gaps)})"
                        )
                if missing_bldg_props:
                    issues.append(
                        f"{ifc_path.name}: IfcBuilding missing required Pset/properties from "
                        f"{reference_ifc.name}: {'; '.join(missing_bldg_props[:6])}; "
                        "use pset.add_pset + pset.edit_pset on every IfcBuilding"
                    )

            # D. Cohérence GFA déclarée vs mesurée (nb_IfcBuildingStorey * aire_emprise_Body)
            unit_to_m = (
                0.001
                if DeliverablePackager._get_ifc_length_unit(ifc_path) == "MILLIMETRE"
                else 1.0
            )
            gfa_keys = (
                "gfam2",
                "gfa_m2",
                "grossfloorarea",
                "gross_floor_area",
                "grossflooraream2",
                "gross_floor_area_m2",
            )
            for bldg in model.by_type("IfcBuilding"):
                declared_gfa: Optional[float] = None
                for rel in getattr(bldg, "IsDefinedBy", ()) or ():
                    pdef = getattr(rel, "RelatingPropertyDefinition", None)
                    if (
                        pdef is None
                        or not hasattr(pdef, "is_a")
                        or not pdef.is_a("IfcPropertySet")
                    ):
                        continue
                    for prop in getattr(pdef, "HasProperties", ()) or ():
                        pname = str(getattr(prop, "Name", "") or "").lower()
                        if pname not in gfa_keys:
                            continue
                        nom_val = getattr(prop, "NominalValue", None)
                        raw_val = getattr(nom_val, "wrappedValue", nom_val) if nom_val is not None else None
                        if isinstance(raw_val, (int, float)) and not isinstance(raw_val, bool):
                            if float(raw_val) > 0.0:
                                declared_gfa = float(raw_val)
                                break
                    if declared_gfa is not None:
                        break
                if declared_gfa is None:
                    continue
                footprint_m2 = DeliverablePackager._extract_footprint_area_m2(
                    bldg, unit_to_m=unit_to_m
                )
                if footprint_m2 is None or footprint_m2 <= 0.0:
                    continue
                storey_count = 0
                for rel_agg in getattr(bldg, "IsDecomposedBy", ()) or ():
                    for obj in getattr(rel_agg, "RelatedObjects", ()) or ():
                        if hasattr(obj, "is_a") and obj.is_a("IfcBuildingStorey"):
                            storey_count += 1
                n_storeys = max(1, storey_count)
                measured_gfa = footprint_m2 * n_storeys
                if abs(declared_gfa - measured_gfa) / max(declared_gfa, 1e-6) > 0.05:
                    bname = str(
                        getattr(bldg, "Name", None) or f"IfcBuilding#{bldg.id()}"
                    )
                    issues.append(
                        f"{ifc_path.name}: IfcBuilding '{bname}' GFA mismatch "
                        f"(declared {declared_gfa:.1f} m2 vs measured {measured_gfa:.1f} m2 = "
                        f"{n_storeys} storey(s) x {footprint_m2:.1f} m2 footprint; "
                        f"add matching IfcBuildingStorey entities under '{bname}' "
                        "or align footprint/GfaM2 per docs/ifc_contract.md)"
                    )

            # D2. Vérification IfcBuildingStorey.Elevation dans [zmin, zmax) et sans doublons
            for bldg in model.by_type("IfcBuilding"):
                storeys: List[Any] = []
                for rel_agg in getattr(bldg, "IsDecomposedBy", ()) or ():
                    for obj in getattr(rel_agg, "RelatedObjects", ()) or ():
                        if hasattr(obj, "is_a") and obj.is_a("IfcBuildingStorey"):
                            storeys.append(obj)
                if not storeys:
                    continue
                storey_elevs_raw: List[float] = []
                for obj in storeys:
                    raw_elev = getattr(obj, "Elevation", None)
                    if (
                        isinstance(raw_elev, (int, float))
                        and not isinstance(raw_elev, bool)
                    ):
                        storey_elevs_raw.append(float(raw_elev))
                missing_elev_count = len(storeys) - len(storey_elevs_raw)
                # Conserve la tolérance sur les bâtiments mono-niveau sans Elevation (ex. RET/BRM)
                if not storey_elevs_raw and len(storeys) < 2:
                    continue
                bldg_aabb_mm = DeliverablePackager._extract_entity_aabb_mm(
                    bldg, unit_to_mm=unit_to_m * 1000.0
                )
                if bldg_aabb_mm is None:
                    continue
                zmin_m = bldg_aabb_mm[2] / 1000.0
                zmax_m = bldg_aabb_mm[5] / 1000.0
                elevs_m = [raw_e * unit_to_m for raw_e in storey_elevs_raw]
                bname = str(
                    getattr(bldg, "Name", None) or f"IfcBuilding#{bldg.id()}"
                )
                # Tolérance de 50 mm pour éviter les faux positifs d'arrondi flottant
                bad_elevs = [
                    round(e, 3)
                    for e in elevs_m
                    if not (zmin_m - 0.05 <= e < zmax_m - 0.05)
                ]
                if bad_elevs:
                    issues.append(
                        f"{ifc_path.name}: IfcBuilding '{bname}' storey_elevs out of "
                        f"solid range z=[{zmin_m:.2f}, {zmax_m:.2f}] m "
                        f"(invalid Elevation={bad_elevs}; set each "
                        "IfcBuildingStorey.Elevation strictly inside [zmin, zmax))"
                    )
                # Rejet des élévations absentes (résolues en 0.0) ou dupliquées (< 50 mm) sur multi-niveaux
                if len(storeys) >= 2:
                    effective_elevs = sorted(elevs_m + [0.0] * missing_elev_count)
                    if missing_elev_count > 0 or any(
                        (effective_elevs[i + 1] - effective_elevs[i]) < 0.05
                        for i in range(len(effective_elevs) - 1)
                    ):
                        issues.append(
                            f"{ifc_path.name}: IfcBuilding '{bname}' storey_elevs has "
                            f"duplicate storey elevations ({missing_elev_count} unset Elevation, "
                            f"effective={[round(e, 3) for e in effective_elevs]} m); "
                            f"explicitly set storey.Elevation on every IfcBuildingStorey to "
                            f"strictly distinct values inside [{zmin_m:.2f}, {zmax_m:.2f}) m, "
                            "e.g. zmin + k * (zmax - zmin) / n_storeys"
                        )

            # E. Vérification 2D no_overlap entre emprises IfcBuilding
            bldg_polys: List[Tuple[str, Any]] = []
            bldg_poly_by_id: Dict[int, Any] = {}
            for bldg in model.by_type("IfcBuilding"):
                poly = DeliverablePackager._extract_world_footprint_poly_2d(
                    bldg, unit_to_m=unit_to_m
                )
                if poly is not None and poly.area > 0.0:
                    bname = str(
                        getattr(bldg, "Name", None) or f"IfcBuilding#{bldg.id()}"
                    )
                    bldg_polys.append((bname, poly))
                    bldg_poly_by_id[bldg.id()] = poly

            overlaps: List[str] = []
            for i in range(len(bldg_polys)):
                name_i, poly_i = bldg_polys[i]
                for j in range(i + 1, len(bldg_polys)):
                    name_j, poly_j = bldg_polys[j]
                    try:
                        inter_area = float(poly_i.intersection(poly_j).area)
                    except Exception:
                        continue
                    if inter_area > 0.01:
                        overlaps.append(
                            f"{name_i} overlaps {name_j} ({inter_area:.1f} m2)"
                        )
            if overlaps:
                issues.append(
                    f"{ifc_path.name}: building footprint overlap detected "
                    f"({'; '.join(overlaps[:5])}; separate all IfcBuilding footprints "
                    "so intersection area == 0)"
                )

            # F. Vérification road_clear_of_buildings (routes IfcSite vs emprises IfcBuilding)
            roads = DeliverablePackager._extract_site_road_polylines(model)
            if roads and bldg_polys:
                try:
                    from shapely.geometry import LineString
                except ImportError:
                    LineString = None  # type: ignore[assignment]
                if LineString is not None:
                    road_crossings: List[str] = []
                    for road_id, pts_xy, width_m in roads:
                        if len(pts_xy) < 2:
                            continue
                        line = LineString(pts_xy)
                        road_strip = (
                            line.buffer(width_m / 2.0) if width_m > 0.0 else None
                        )
                        for bname, poly in bldg_polys:
                            try:
                                center_hit = (
                                    line.crosses(poly)
                                    or line.within(poly)
                                    or float(line.intersection(poly).length) > 0.05
                                )
                                strip_hit = (
                                    road_strip is not None
                                    and float(road_strip.intersection(poly).area) > 0.05
                                )
                            except Exception:
                                continue
                            if center_hit or strip_hit:
                                minx, miny, maxx, maxy = poly.bounds
                                road_crossings.append(
                                    f"road '{road_id}' crosses '{bname}' "
                                    f"(bbox x=[{minx:.1f},{maxx:.1f}], "
                                    f"y=[{miny:.1f},{maxy:.1f}])"
                                )
                    if road_crossings:
                        issues.append(
                            f"{ifc_path.name}: road_clear_of_buildings violation "
                            f"({'; '.join(road_crossings[:5])}; NEVER route road vertices into "
                            "building centroids — keep road centerlines >= width_m/2 + 1.0 m "
                            "outside every building bbox in clear corridors, or compute a "
                            "shortest path on 2D free space with shapely)"
                        )

            # G. Vérification programme & parcelle depuis agent_view.json (aspect_max, min_area_m2, parcel)
            agent_view_path = (
                (work_dir or reference_ifc.parent.parent) / "agent_view.json"
            )
            if agent_view_path.is_file() and bldg_poly_by_id:
                try:
                    av_data = json.loads(agent_view_path.read_text(encoding="utf-8"))
                except Exception:
                    av_data = {}
                if isinstance(av_data, dict):
                    prog_by_id: Dict[str, Dict[str, Any]] = {}
                    for item in av_data.get("program") or []:
                        if isinstance(item, dict) and item.get("id"):
                            prog_by_id[str(item["id"])] = item
                    parcel_poly: Any = None
                    parcel_pts: List[Tuple[float, float]] = []
                    raw_parcel = (av_data.get("site") or {}).get("parcel")
                    if isinstance(raw_parcel, list) and len(raw_parcel) >= 3:
                        try:
                            from shapely.geometry import Polygon as ShapelyPolygon

                            parcel_pts = [
                                (float(p[0]), float(p[1]))
                                for p in raw_parcel
                                if isinstance(p, (list, tuple)) and len(p) >= 2
                            ]
                            if len(parcel_pts) >= 3:
                                cand = ShapelyPolygon(parcel_pts)
                                if cand.is_valid and cand.area > 0.0:
                                    parcel_poly = cand
                        except Exception:
                            parcel_poly = None
                    bldg_checked: List[Tuple[str, Any]] = []
                    for bldg in model.by_type("IfcBuilding"):
                        poly = bldg_poly_by_id.get(bldg.id())
                        if poly is None:
                            continue
                        bname = str(
                            getattr(bldg, "Name", None) or f"IfcBuilding#{bldg.id()}"
                        )
                        layout_id = bname
                        for rel in getattr(bldg, "IsDefinedBy", ()) or ():
                            pdef = getattr(rel, "RelatingPropertyDefinition", None)
                            if (
                                pdef is None
                                or not hasattr(pdef, "is_a")
                                or not pdef.is_a("IfcPropertySet")
                                or str(getattr(pdef, "Name", "") or "") != "DCD_Layout"
                            ):
                                continue
                            for prop in getattr(pdef, "HasProperties", ()) or ():
                                if str(getattr(prop, "Name", "") or "") == "LayoutId":
                                    nom_val = getattr(prop, "NominalValue", None)
                                    raw_val = (
                                        getattr(nom_val, "wrappedValue", nom_val)
                                        if nom_val is not None
                                        else None
                                    )
                                    if raw_val:
                                        layout_id = str(raw_val)
                        spec = prog_by_id.get(layout_id) or prog_by_id.get(bname)
                        if spec:
                            aspect_max = spec.get("aspect_max")
                            if (
                                isinstance(aspect_max, (int, float))
                                and not isinstance(aspect_max, bool)
                                and float(aspect_max) > 0.0
                            ):
                                minx, miny, maxx, maxy = poly.bounds
                                dx = maxx - minx
                                dy = maxy - miny
                                aspect = max(dx, dy) / max(min(dx, dy), 1e-6)
                                if aspect > float(aspect_max) + 1e-6:
                                    issues.append(
                                        f"{ifc_path.name}: IfcBuilding '{layout_id}' "
                                        f"aspect violation (bbox aspect {aspect:.2f} > "
                                        f"{aspect_max}; reshape footprint so "
                                        f"max(dx, dy)/min(dx, dy) <= {aspect_max})"
                                    )
                            min_area = spec.get("min_area_m2")
                            if (
                                isinstance(min_area, (int, float))
                                and not isinstance(min_area, bool)
                                and float(min_area) > 0.0
                            ):
                                if poly.area < float(min_area) - 1e-2:
                                    issues.append(
                                        f"{ifc_path.name}: IfcBuilding '{layout_id}' "
                                        f"min_area_m2 violation (measured "
                                        f"{poly.area:.1f} m2 < {min_area} m2)"
                                    )
                        if parcel_poly is not None and not parcel_poly.buffer(
                            0.05
                        ).contains(poly):
                            issues.append(
                                f"{ifc_path.name}: IfcBuilding '{layout_id}' "
                                "outside site parcel boundary"
                            )
                        bldg_checked.append((layout_id, poly))

                    # Zones d'exclusion (site.exclusions : buffer_m et blocks_roads)
                    try:
                        from shapely.geometry import (
                            LineString as ShapelyLineString,
                            Polygon as ShapelyPolygon,
                        )
                    except ImportError:
                        ShapelyLineString = None  # type: ignore[assignment]
                        ShapelyPolygon = None  # type: ignore[assignment]

                    site_dict = av_data.get("site") or {}
                    raw_exclusions = site_dict.get("exclusions") or []
                    if ShapelyPolygon is not None and isinstance(raw_exclusions, list):
                        for excl in raw_exclusions:
                            if not isinstance(excl, dict):
                                continue
                            raw_poly = excl.get("polygon")
                            if not isinstance(raw_poly, list) or len(raw_poly) < 3:
                                continue
                            try:
                                excl_pts = [
                                    (float(p[0]), float(p[1]))
                                    for p in raw_poly
                                    if isinstance(p, (list, tuple)) and len(p) >= 2
                                ]
                                if len(excl_pts) < 3:
                                    continue
                                excl_poly = ShapelyPolygon(excl_pts)
                                if not excl_poly.is_valid or excl_poly.area <= 0.0:
                                    continue
                            except Exception:
                                continue
                            eid = str(excl.get("id") or "EXCL")
                            raw_buf = excl.get("buffer_m")
                            buf_m = (
                                float(raw_buf)
                                if isinstance(raw_buf, (int, float))
                                and not isinstance(raw_buf, bool)
                                else 0.0
                            )
                            blocks_roads = bool(excl.get("blocks_roads", False))
                            ex_minx, ex_miny, ex_maxx, ex_maxy = excl_poly.bounds
                            for layout_id, poly in bldg_checked:
                                try:
                                    dist = float(poly.distance(excl_poly))
                                    hit = (
                                        dist < buf_m - 0.05
                                        if buf_m > 0.0
                                        else bool(poly.intersects(excl_poly))
                                    )
                                except Exception:
                                    continue
                                if hit:
                                    issues.append(
                                        f"{ifc_path.name}: IfcBuilding '{layout_id}' "
                                        f"exclusion_zone violation ({layout_id}~{eid} "
                                        f"distance {dist:.2f} m < buffer {buf_m:.1f} m; "
                                        f"{eid} bbox x=[{ex_minx:.1f},{ex_maxx:.1f}], "
                                        f"y=[{ex_miny:.1f},{ex_maxy:.1f}])"
                                    )
                            if (
                                blocks_roads
                                and roads
                                and ShapelyLineString is not None
                            ):
                                for road_id, pts_xy, _w in roads:
                                    if len(pts_xy) < 2:
                                        continue
                                    try:
                                        if ShapelyLineString(pts_xy).intersects(
                                            excl_poly
                                        ):
                                            issues.append(
                                                f"{ifc_path.name}: road '{road_id}' "
                                                "exclusion_zone violation (crosses "
                                                f"blocked exclusion '{eid}')"
                                            )
                                    except Exception:
                                        continue

                    # Connexion du réseau routier à la façade d'accès (site.frontage_edge)
                    frontage_edges = site_dict.get("frontage_edge")
                    if (
                        roads
                        and ShapelyLineString is not None
                        and len(parcel_pts) >= 3
                        and isinstance(frontage_edges, list)
                    ):
                        frontage_lines = []
                        n_pts = len(parcel_pts)
                        for idx in frontage_edges:
                            if (
                                isinstance(idx, int)
                                and not isinstance(idx, bool)
                                and 0 <= idx < n_pts
                            ):
                                frontage_lines.append(
                                    ShapelyLineString(
                                        [parcel_pts[idx], parcel_pts[(idx + 1) % n_pts]]
                                    )
                                )
                        road_lines = [
                            (rid, ShapelyLineString(pts_xy))
                            for rid, pts_xy, _w in roads
                            if len(pts_xy) >= 2
                        ]
                        if frontage_lines and road_lines:
                            seeded = [
                                i
                                for i, (_, rl) in enumerate(road_lines)
                                if any(
                                    float(rl.distance(fl)) <= 2.05
                                    for fl in frontage_lines
                                )
                            ]
                            if not seeded:
                                issues.append(
                                    f"{ifc_path.name}: road_frontage_connected "
                                    "violation (no road touches designated "
                                    "frontage_edge within 2.0 m; start road "
                                    "network on frontage)"
                                )
                            else:
                                # BFS de connexité entre segments routiers (tolérance 2.0 m)
                                visited: Set[int] = set(seeded)
                                queue = list(seeded)
                                while queue:
                                    cur = queue.pop(0)
                                    cur_line = road_lines[cur][1]
                                    for nxt in range(len(road_lines)):
                                        if nxt in visited:
                                            continue
                                        try:
                                            if (
                                                float(
                                                    cur_line.distance(
                                                        road_lines[nxt][1]
                                                    )
                                                )
                                                <= 2.05
                                            ):
                                                visited.add(nxt)
                                                queue.append(nxt)
                                        except Exception:
                                            continue
                                if len(visited) < len(road_lines):
                                    unreached = [
                                        road_lines[i][0]
                                        for i in range(len(road_lines))
                                        if i not in visited
                                    ]
                                    issues.append(
                                        f"{ifc_path.name}: road_frontage_connected "
                                        "violation (roads disconnected from frontage "
                                        f"entrance: {', '.join(unreached[:5])}; "
                                        "join road segments within 2.0 m)"
                                    )

                    # Validation structurelle du payload DCD_Networks.json selon output_schema
                    out_schema = av_data.get("output_schema")
                    if isinstance(out_schema, dict) and (
                        "networks" in out_schema or "graph" in out_schema
                    ):
                        site_payload: Optional[Dict[str, Any]] = None
                        fallback_payload: Optional[Dict[str, Any]] = None
                        for site in model.by_type("IfcSite"):
                            for rel in getattr(site, "IsDefinedBy", ()) or ():
                                pdef = getattr(rel, "RelatingPropertyDefinition", None)
                                if (
                                    pdef is None
                                    or not hasattr(pdef, "is_a")
                                    or not pdef.is_a("IfcPropertySet")
                                ):
                                    continue
                                pset_name = str(getattr(pdef, "Name", "") or "")
                                for prop in getattr(pdef, "HasProperties", ()) or ():
                                    pname = str(getattr(prop, "Name", "") or "")
                                    nom_val = getattr(prop, "NominalValue", None)
                                    raw_val = (
                                        getattr(nom_val, "wrappedValue", nom_val)
                                        if nom_val is not None
                                        else None
                                    )
                                    if not isinstance(raw_val, str):
                                        continue
                                    stripped = raw_val.strip()
                                    if not stripped.startswith("{"):
                                        continue
                                    try:
                                        parsed = json.loads(stripped)
                                    except (json.JSONDecodeError, ValueError):
                                        continue
                                    if isinstance(parsed, dict):
                                        if (
                                            pset_name == "DCD_Networks"
                                            and pname.lower() == "json"
                                        ):
                                            site_payload = parsed
                                            break
                                        if fallback_payload is None:
                                            fallback_payload = parsed
                                if site_payload is not None:
                                    break
                            if site_payload is not None:
                                break
                        if site_payload is None:
                            site_payload = fallback_payload

                        if site_payload is None:
                            issues.append(
                                f"{ifc_path.name}: networks_schema violation "
                                "(IfcSite missing valid JSON object payload matching "
                                "output_schema)"
                            )
                        else:
                            net_ids: Set[str] = set()
                            if "networks" in out_schema:
                                raw_nets = site_payload.get("networks")
                                if not isinstance(raw_nets, list):
                                    issues.append(
                                        f"{ifc_path.name}: networks_schema violation "
                                        "('networks' must be a JSON list of dicts)"
                                    )
                                else:
                                    net_errs = 0
                                    for idx, net in enumerate(raw_nets):
                                        if not isinstance(net, dict):
                                            if net_errs < 3:
                                                issues.append(
                                                    f"{ifc_path.name}: networks_schema violation "
                                                    f"('networks[{idx}]' must be a dict)"
                                                )
                                            net_errs += 1
                                            continue
                                        nid = net.get("id")
                                        ntype = net.get("type")
                                        if (
                                            not isinstance(nid, str)
                                            or not nid.strip()
                                            or not isinstance(ntype, str)
                                            or not ntype.strip()
                                        ):
                                            if net_errs < 3:
                                                issues.append(
                                                    f"{ifc_path.name}: networks_schema violation "
                                                    f"('networks[{idx}]' requires non-empty "
                                                    "string 'id' and 'type')"
                                                )
                                            net_errs += 1
                                            continue
                                        raw_geom = net.get("geom")
                                        if isinstance(raw_geom, dict) and isinstance(
                                            raw_geom.get("coordinates"), (list, tuple)
                                        ):
                                            raw_geom = raw_geom["coordinates"]
                                        valid_pts = 0
                                        if isinstance(raw_geom, (list, tuple)):
                                            for pt in raw_geom:
                                                if (
                                                    isinstance(pt, (list, tuple))
                                                    and len(pt) >= 2
                                                    and isinstance(pt[0], (int, float))
                                                    and not isinstance(pt[0], bool)
                                                    and isinstance(pt[1], (int, float))
                                                    and not isinstance(pt[1], bool)
                                                ):
                                                    valid_pts += 1
                                        if valid_pts < 2:
                                            if net_errs < 3:
                                                issues.append(
                                                    f"{ifc_path.name}: networks_schema violation "
                                                    f"('networks[{idx}]' '{nid}' requires 'geom' "
                                                    "with >= 2 numeric [x, y] points)"
                                                )
                                            net_errs += 1
                                            continue
                                        net_ids.add(nid)

                            if "graph" in out_schema:
                                raw_graph = site_payload.get("graph")
                                if not isinstance(raw_graph, dict):
                                    issues.append(
                                        f"{ifc_path.name}: networks_schema violation "
                                        "('graph' must be a JSON dict with 'nodes' and 'edges')"
                                    )
                                else:
                                    raw_nodes = raw_graph.get("nodes")
                                    if not isinstance(raw_nodes, list) or not all(
                                        isinstance(n, str) for n in raw_nodes
                                    ):
                                        issues.append(
                                            f"{ifc_path.name}: networks_schema violation "
                                            "('graph.nodes' must be a list of strings)"
                                        )
                                    raw_edges = raw_graph.get("edges")
                                    if not isinstance(raw_edges, list):
                                        issues.append(
                                            f"{ifc_path.name}: networks_schema violation "
                                            "('graph.edges' must be a list of dicts)"
                                        )
                                    else:
                                        edge_errs = 0
                                        for eidx, edge in enumerate(raw_edges):
                                            if (
                                                not isinstance(edge, dict)
                                                or not isinstance(edge.get("u"), str)
                                                or not edge.get("u")
                                                or not isinstance(edge.get("v"), str)
                                                or not edge.get("v")
                                                or not isinstance(edge.get("type"), str)
                                                or not edge.get("type")
                                            ):
                                                if edge_errs < 3:
                                                    issues.append(
                                                        f"{ifc_path.name}: networks_schema violation "
                                                        f"('graph.edges[{eidx}]' items must be "
                                                        "dicts with string keys 'u', 'v', 'type')"
                                                    )
                                                edge_errs += 1
                                                continue
                                            if (
                                                edge["type"]
                                                in ("power_feed", "utility_feed")
                                                and net_ids
                                            ):
                                                via = edge.get("via")
                                                if (
                                                    not isinstance(via, str)
                                                    or via not in net_ids
                                                ):
                                                    if edge_errs < 3:
                                                        issues.append(
                                                            f"{ifc_path.name}: networks_schema violation "
                                                            f"(edge ({edge['u']}->{edge['v']}) 'via' "
                                                            "must reference a valid network id)"
                                                        )
                                                    edge_errs += 1
        except Exception:
            return issues
        return issues

    @staticmethod
    def _classify_mep_service(entity: Any) -> Optional[str]:
        """
        @definition : Classe une entité MEP IFC4 dans l'un des 3 services (cable_tray, busway, chw_pipe).
        @args/params : entity (Any) - instance ifcopenshell d'un segment MEP ou proxy.
        @return : Optional[str] - 'cable_tray', 'busway', 'chw_pipe' ou None.
        """
        label_parts = [
            str(getattr(entity, attr, "") or "")
            for attr in ("Name", "ObjectType", "Tag", "Description")
        ]
        # Vérifier aussi les propriétés Pset (ex. Service="cable_tray") si présentes
        for rel in getattr(entity, "IsDefinedBy", ()) or ():
            prop_def = getattr(rel, "RelatingPropertyDefinition", None)
            if prop_def is None:
                continue
            for prop in getattr(prop_def, "HasProperties", ()) or ():
                if str(getattr(prop, "Name", "") or "").lower() == "service":
                    nom_val = getattr(prop, "NominalValue", None)
                    if nom_val is not None:
                        label_parts.append(str(getattr(nom_val, "wrappedValue", nom_val)))
        label = " ".join(label_parts).lower()

        # Priorité aux libellés / Pset explicites avant le repli par classe IFC4
        if any(tok in label for tok in ("busway", "power_bus")):
            return "busway"
        if any(tok in label for tok in ("cable_tray", "tray", "telecom")):
            return "cable_tray"
        if any(tok in label for tok in ("chw", "chilled", "pipe")):
            return "chw_pipe"
        if hasattr(entity, "is_a") and entity.is_a("IfcCableCarrierSegment"):
            return "cable_tray"
        if hasattr(entity, "is_a") and entity.is_a("IfcPipeSegment"):
            return "chw_pipe"
        if hasattr(entity, "is_a") and entity.is_a("IfcFlowSegment"):
            if "bus" in label:
                return "busway"
            if "data" in label or "cable" in label:
                return "cable_tray"
        return None

    @staticmethod
    def _transform_point_4x4(mat: Any, pt: Tuple[float, float, float]) -> Tuple[float, float, float]:
        """
        @definition : Applique une matrice homogène 4x4 à un point 3D.
        @args/params : mat (Any) - matrice 4x4 ou None ; pt (Tuple[float, float, float]).
        @return : Tuple[float, float, float] - point transformé.
        """
        if mat is None:
            return pt
        x, y, z = pt
        return (
            float(mat[0][0]) * x + float(mat[0][1]) * y + float(mat[0][2]) * z + float(mat[0][3]),
            float(mat[1][0]) * x + float(mat[1][1]) * y + float(mat[1][2]) * z + float(mat[1][3]),
            float(mat[2][0]) * x + float(mat[2][1]) * y + float(mat[2][2]) * z + float(mat[2][3]),
        )

    @staticmethod
    def _extract_entity_aabb_mm(
        entity: Any, unit_to_mm: float = 1.0
    ) -> Optional[Tuple[float, float, float, float, float, float]]:
        """
        @definition : Calcule la boîte englobante 3D (AABB) en millimètres d'une entité IFC4.
        @args/params : entity (Any) - entité IFC4 ; unit_to_mm (float) - facteur vers millimètres.
        @return : Optional[Tuple[float, float, float, float, float, float]] - (xmin, ymin, zmin, xmax, ymax, zmax).
        """
        base_mat: Any = None
        placement = getattr(entity, "ObjectPlacement", None)
        if placement is not None:
            try:
                from ifcopenshell.util.placement import get_local_placement

                base_mat = get_local_placement(placement)
            except Exception:
                # Repli minimal : somme récursive des translations RelativePlacement
                tx, ty, tz = 0.0, 0.0, 0.0
                cur = placement
                while cur is not None:
                    rel_p = getattr(cur, "RelativePlacement", None)
                    loc = getattr(rel_p, "Location", None) if rel_p else None
                    coords = getattr(loc, "Coordinates", None) if loc else None
                    if isinstance(coords, (list, tuple)) and len(coords) >= 2:
                        tx += float(coords[0])
                        ty += float(coords[1])
                        tz += float(coords[2]) if len(coords) > 2 else 0.0
                    cur = getattr(cur, "PlacementRelTo", None)
                base_mat = [
                    [1.0, 0.0, 0.0, tx],
                    [0.0, 1.0, 0.0, ty],
                    [0.0, 0.0, 1.0, tz],
                    [0.0, 0.0, 0.0, 1.0],
                ]

        rep = getattr(entity, "Representation", None)
        if rep is None:
            return None

        world_pts: List[Tuple[float, float, float]] = []
        # Collecter tous les items (en dépliant les IfcMappedItem si présents)
        raw_items: List[Any] = []
        for shape_rep in getattr(rep, "Representations", ()) or ():
            for item in getattr(shape_rep, "Items", ()) or ():
                if hasattr(item, "is_a") and item.is_a("IfcMappedItem"):
                    src = getattr(item, "MappingSource", None)
                    mapped_rep = getattr(src, "MappedRepresentation", None) if src else None
                    for sub_it in getattr(mapped_rep, "Items", ()) or ():
                        raw_items.append(sub_it)
                else:
                    raw_items.append(item)

        for item in raw_items:
            swept = getattr(item, "SweptArea", None)
            if swept is None:
                continue

            # Extraire l'emprise 2D locale du profil extrudé
            xs_2d: List[float] = []
            ys_2d: List[float] = []
            if hasattr(swept, "is_a") and swept.is_a("IfcRectangleProfileDef"):
                xdim = float(getattr(swept, "XDim", 0.0) or 0.0)
                ydim = float(getattr(swept, "YDim", 0.0) or 0.0)
                pos2d = getattr(swept, "Position", None)
                loc2d = getattr(pos2d, "Location", None) if pos2d else None
                c2d = getattr(loc2d, "Coordinates", (0.0, 0.0)) if loc2d else (0.0, 0.0)
                cx = float(c2d[0]) if len(c2d) > 0 else 0.0
                cy = float(c2d[1]) if len(c2d) > 1 else 0.0
                xs_2d = [cx - xdim / 2.0, cx + xdim / 2.0]
                ys_2d = [cy - ydim / 2.0, cy + ydim / 2.0]
            elif hasattr(swept, "is_a") and swept.is_a("IfcCircleProfileDef"):
                rad = float(getattr(swept, "Radius", 0.0) or 0.0)
                pos2d = getattr(swept, "Position", None)
                loc2d = getattr(pos2d, "Location", None) if pos2d else None
                c2d = getattr(loc2d, "Coordinates", (0.0, 0.0)) if loc2d else (0.0, 0.0)
                cx = float(c2d[0]) if len(c2d) > 0 else 0.0
                cy = float(c2d[1]) if len(c2d) > 1 else 0.0
                xs_2d = [cx - rad, cx + rad]
                ys_2d = [cy - rad, cy + rad]
            else:
                outer = getattr(swept, "OuterCurve", None)
                pts_obj = getattr(outer, "Points", None) if outer is not None else None
                coord_list = getattr(pts_obj, "CoordList", pts_obj) if pts_obj is not None else None
                if isinstance(coord_list, (list, tuple)):
                    for pt in coord_list:
                        coords = getattr(pt, "Coordinates", pt)
                        if isinstance(coords, (list, tuple)) and len(coords) >= 2:
                            xs_2d.append(float(coords[0]))
                            ys_2d.append(float(coords[1]))

            if not xs_2d or not ys_2d:
                continue

            px0, px1 = min(xs_2d), max(xs_2d)
            py0, py1 = min(ys_2d), max(ys_2d)
            depth = float(getattr(item, "Depth", 0.0) or 0.0)
            ext_dir_ent = getattr(item, "ExtrudedDirection", None)
            ratios = getattr(ext_dir_ent, "DirectionRatios", (0.0, 0.0, 1.0)) if ext_dir_ent else (0.0, 0.0, 1.0)
            edx = float(ratios[0]) if len(ratios) > 0 else 0.0
            edy = float(ratios[1]) if len(ratios) > 1 else 0.0
            edz = float(ratios[2]) if len(ratios) > 2 else 1.0
            norm = math.sqrt(edx * edx + edy * edy + edz * edz)
            if norm > 0.0:
                edx, edy, edz = edx / norm, edy / norm, edz / norm

            # Combiner l'éventuel Position local de l'extrusion avec ObjectPlacement
            item_mat = base_mat
            item_pos = getattr(item, "Position", None)
            if item_pos is not None:
                try:
                    from ifcopenshell.util.placement import get_axis2placement

                    pos_mat = get_axis2placement(item_pos)
                    item_mat = pos_mat if base_mat is None else (base_mat @ pos_mat)
                except Exception:
                    pass

            for px in (px0, px1):
                for py in (py0, py1):
                    for frac in (0.0, depth):
                        lx = px + edx * frac
                        ly = py + edy * frac
                        lz = edz * frac
                        wx, wy, wz = DeliverablePackager._transform_point_4x4(
                            item_mat, (lx, ly, lz)
                        )
                        world_pts.append(
                            (wx * unit_to_mm, wy * unit_to_mm, wz * unit_to_mm)
                        )

        if not world_pts:
            return None
        xs = [p[0] for p in world_pts]
        ys = [p[1] for p in world_pts]
        zs = [p[2] for p in world_pts]
        return (min(xs), min(ys), min(zs), max(xs), max(ys), max(zs))

    @staticmethod
    def _aabb_axis_gaps_mm(
        a: Tuple[float, float, float, float, float, float],
        b: Tuple[float, float, float, float, float, float],
    ) -> Tuple[float, float, float, float]:
        """
        @definition : Calcule la distance euclidienne 3D et les jeux par axe (dx, dy, dz) entre deux AABB.
        @args/params : a (Tuple), b (Tuple) - boîtes englobantes (xmin, ymin, zmin, xmax, ymax, zmax) en mm.
        @return : Tuple[float, float, float, float] - (distance_3d_mm, dx_mm, dy_mm, dz_mm).
        """
        dx = max(0.0, a[0] - b[3], b[0] - a[3])
        dy = max(0.0, a[1] - b[4], b[1] - a[4])
        dz = max(0.0, a[2] - b[5], b[2] - a[5])
        return (math.sqrt(dx * dx + dy * dy + dz * dz), dx, dy, dz)

    @staticmethod
    def _aabb_overlap_mm(
        a: Tuple[float, float, float, float, float, float],
        b: Tuple[float, float, float, float, float, float],
    ) -> Tuple[float, float, float]:
        """
        @definition : Calcule le chevauchement (mm) selon X, Y et Z entre deux boîtes englobantes 3D.
        @args/params : a (Tuple), b (Tuple) - boîtes englobantes (xmin, ymin, zmin, xmax, ymax, zmax) en mm.
        @return : Tuple[float, float, float] - (overlap_x_mm, overlap_y_mm, overlap_z_mm).
        """
        ox = min(a[3], b[3]) - max(a[0], b[0])
        oy = min(a[4], b[4]) - max(a[1], b[1])
        oz = min(a[5], b[5]) - max(a[2], b[2])
        return (ox, oy, oz)

    @staticmethod
    def _analyze_connected_components_3d(
        aabbs: List[Tuple[float, float, float, float, float, float]],
        tol_mm: float = 250.0,
    ) -> Tuple[int, Optional[Tuple[float, float, float, float]]]:
        """
        @definition : Analyse les composantes connexes 3D et le plus petit écart inter-composantes en mm.
        @args/params : aabbs (List[Tuple]) - AABB en mm ; tol_mm (float) - distance max de jonction (défaut 250 mm).
        @return : Tuple[int, Optional[Tuple[float, float, float, float]]] - (nb_composantes, (dist, dx, dy, dz) ou None).
        """
        n = len(aabbs)
        if n == 0:
            return (0, None)
        comp_id = [-1] * n
        components = 0
        for start in range(n):
            if comp_id[start] != -1:
                continue
            cur_comp = components
            components += 1
            stack = [start]
            comp_id[start] = cur_comp
            while stack:
                idx = stack.pop()
                box_i = aabbs[idx]
                for nxt in range(n):
                    if comp_id[nxt] != -1:
                        continue
                    dist, _, _, _ = DeliverablePackager._aabb_axis_gaps_mm(
                        box_i, aabbs[nxt]
                    )
                    if dist <= tol_mm:
                        comp_id[nxt] = cur_comp
                        stack.append(nxt)
        if components <= 1:
            return (components, None)

        # Calculer l'écart minimal exact entre deux composantes distinctes
        best_gap: Optional[Tuple[float, float, float, float]] = None
        for i in range(n):
            for j in range(i + 1, n):
                if comp_id[i] == comp_id[j]:
                    continue
                gap = DeliverablePackager._aabb_axis_gaps_mm(aabbs[i], aabbs[j])
                if best_gap is None or gap[0] < best_gap[0]:
                    best_gap = gap
        return (components, best_gap)

    @staticmethod
    def _count_connected_components_3d(
        aabbs: List[Tuple[float, float, float, float, float, float]],
        tol_mm: float = 250.0,
    ) -> int:
        """
        @definition : Compte les composantes connexes 3D d'une liste de segments MEP (tolérance de jointure).
        @args/params : aabbs (List[Tuple]) - AABB en mm ; tol_mm (float) - distance max de jonction (défaut 250 mm).
        @return : int - nombre de composantes connexes.
        """
        return DeliverablePackager._analyze_connected_components_3d(
            aabbs, tol_mm=tol_mm
        )[0]

    @staticmethod
    def _min_edge_separation_mm(
        boxes_a: List[Tuple[float, float, float, float, float, float]],
        boxes_b: List[Tuple[float, float, float, float, float, float]],
    ) -> Optional[float]:
        """
        @definition : Calcule le jeu bord-à-bord minimum (max(dx, dy, dz) entre paires) entre deux services.
        @args/params : boxes_a (List[Tuple]), boxes_b (List[Tuple]) - AABB en mm.
        @return : Optional[float] - séparation minimale sur l'axe le plus favorable, ou None si vide.
        """
        if not boxes_a or not boxes_b:
            return None
        min_sep: Optional[float] = None
        for box_a in boxes_a:
            for box_b in boxes_b:
                _, dx, dy, dz = DeliverablePackager._aabb_axis_gaps_mm(box_a, box_b)
                pair_sep = max(dx, dy, dz)
                if min_sep is None or pair_sep < min_sep:
                    min_sep = pair_sep
        return min_sep

    @staticmethod
    def _check_ifc_mep_segments(
        ifc_path: Path,
        require_all_services: bool = False,
        min_segments_per_service: int = 6,
    ) -> Optional[str]:
        """
        @definition : Vérifie qu'un IFC MEP contient des segments valides, connexes par service, dans la bande Z libre et sans collision.
        @args/params : ifc_path (Path) - fichier .ifc ; require_all_services (bool) - exige les 3 services ; min_segments_per_service (int) - minimum de segments par service (défaut 6).
        @return : Optional[str] - message d'erreur bloquant, sinon None.
        """
        try:
            import ifcopenshell

            model = ifcopenshell.open(str(ifc_path))
            mep_entities: List[Any] = []
            seen_ids: Set[int] = set()
            for cls_name in (
                "IfcFlowSegment",
                "IfcCableCarrierSegment",
                "IfcPipeSegment",
                "IfcDuctSegment",
            ):
                for ent in model.by_type(cls_name):
                    if ent.id() not in seen_ids:
                        seen_ids.add(ent.id())
                        mep_entities.append(ent)
            for proxy in model.by_type("IfcBuildingElementProxy"):
                if proxy.id() in seen_ids:
                    continue
                svc = DeliverablePackager._classify_mep_service(proxy)
                if svc is not None:
                    seen_ids.add(proxy.id())
                    mep_entities.append(proxy)
            if not mep_entities:
                return (
                    f"{ifc_path.name}: no MEP service segments "
                    "(cable_tray/busway/chw_pipe) found"
                )
            if not any(
                getattr(ent, "Representation", None) is not None
                for ent in mep_entities
            ):
                return (
                    f"{ifc_path.name}: MEP service segments have no 3D "
                    "Representation (0 mm length)"
                )

            # Détecter l'erreur classique 1000x (passer des mm à add_slab_representation en mode MILLIMETRE)
            uses_mm = any(
                getattr(u, "UnitType", None) == "LENGTHUNIT"
                and getattr(u, "Prefix", None) == "MILLI"
                for u in model.by_type("IfcSIUnit")
            )
            if uses_mm:
                max_dim = 0.0
                for ent in mep_entities:
                    rep = getattr(ent, "Representation", None)
                    if rep is None:
                        continue
                    for shape_rep in getattr(rep, "Representations", ()) or ():
                        for item in getattr(shape_rep, "Items", ()) or ():
                            depth = getattr(item, "Depth", None)
                            if isinstance(depth, (int, float)):
                                max_dim = max(max_dim, abs(float(depth)))
                            swept = getattr(item, "SweptArea", None)
                            outer = getattr(swept, "OuterCurve", None) if swept else None
                            pts_list = (
                                getattr(outer, "Points", None)
                                if outer is not None
                                else None
                            )
                            if pts_list is not None:
                                coord_list = getattr(pts_list, "CoordList", pts_list)
                                if isinstance(coord_list, (list, tuple)):
                                    for pt in coord_list:
                                        coords = getattr(pt, "Coordinates", pt)
                                        if isinstance(coords, (list, tuple)):
                                            for val in coords:
                                                if isinstance(val, (int, float)):
                                                    max_dim = max(max_dim, abs(float(val)))
                if max_dim > 500000.0:
                    return (
                        f"{ifc_path.name}: MEP segment geometry is oversized "
                        f"(max_dim={max_dim:.0f} mm); pass meters (mm/1000.0) to "
                        "geometry.add_slab_representation and geometry.edit_object_placement"
                    )

            # Audit par service : présence, >= 3 segments, graphe connexe et séparation >= 300 mm
            by_service: Dict[str, List[Any]] = {
                "cable_tray": [],
                "busway": [],
                "chw_pipe": [],
            }
            for ent in mep_entities:
                svc = DeliverablePackager._classify_mep_service(ent)
                if svc in by_service:
                    by_service[svc].append(ent)

            services_present = {k: v for k, v in by_service.items() if v}
            mep_issues: List[str] = []
            if require_all_services:
                missing_svcs = [
                    svc for svc in ("cable_tray", "busway", "chw_pipe") if svc not in services_present
                ]
                if missing_svcs:
                    mep_issues.append(
                        f"missing MEP service segments for {', '.join(missing_svcs)}"
                    )

            check_multi = require_all_services or len(services_present) >= 2
            if check_multi:
                unit_to_mm = 1.0 if uses_mm else 1000.0
                service_aabbs: Dict[str, List[Tuple[float, float, float, float, float, float]]] = {}
                service_named_boxes: Dict[
                    str, List[Tuple[str, Tuple[float, float, float, float, float, float]]]
                ] = {}
                for svc, ents in services_present.items():
                    if len(ents) < min_segments_per_service:
                        mep_issues.append(
                            f"service '{svc}' has only {len(ents)} segment(s) "
                            f"(minimum {min_segments_per_service} connected trunk/branch segments required)"
                        )
                    named_boxes: List[
                        Tuple[str, Tuple[float, float, float, float, float, float]]
                    ] = []
                    for idx, ent in enumerate(ents):
                        box = DeliverablePackager._extract_entity_aabb_mm(ent, unit_to_mm)
                        if box is not None:
                            ent_name = str(getattr(ent, "Name", None) or f"{svc}_{idx}")
                            named_boxes.append((ent_name, box))
                    boxes = [b for _, b in named_boxes]
                    service_aabbs[svc] = boxes
                    service_named_boxes[svc] = named_boxes
                    if len(boxes) >= 2:
                        n_comp, best_gap = DeliverablePackager._analyze_connected_components_3d(
                            boxes, tol_mm=250.0
                        )
                        if n_comp > 1:
                            gap_suffix = ""
                            if best_gap is not None:
                                gap_suffix = (
                                    f"; closest gap={best_gap[0]:.0f} mm "
                                    f"(dx={best_gap[1]:.0f}, dy={best_gap[2]:.0f}, dz={best_gap[3]:.0f})"
                                )
                            mep_issues.append(
                                f"service '{svc}' has {n_comp} disconnected "
                                f"network components (must form 1 connected graph with joint gap <= 250 mm{gap_suffix})"
                            )

                    # Contrôle de la bande d'élévation aérienne libre [2600, 4300] mm
                    bad_boxes: List[Tuple[float, float, float, float, float, float]] = []
                    for box in boxes:
                        x0, y0, z0, x1, y1, z1 = box
                        is_horiz = (
                            max(x1 - x0, y1 - y0) >= (z1 - z0)
                            or (z1 - z0) <= 600.0
                        )
                        if (is_horiz and (z0 < 2599.0 or z1 > 4301.0)) or (
                            z0 < -1.0 or z1 > 4501.0
                        ):
                            bad_boxes.append(box)
                    if bad_boxes:
                        min_z = min(b[2] for b in bad_boxes)
                        max_z = max(b[5] for b in bad_boxes)
                        mep_issues.append(
                            f"service '{svc}' has {len(bad_boxes)} segment(s) outside "
                            f"overhead Z band [2600, 4300] mm (observed z=[{min_z:.0f}, {max_z:.0f}] mm; "
                            "keep all horizontal runs >= 2600 mm headroom and <= 4300 mm below ceiling/sprinklers)"
                        )

                # Contrôle de couverture XY (>= 80 %) des racks modélisés lorsque >= 4 racks existent
                rack_boxes = [
                    b
                    for b in (
                        DeliverablePackager._extract_entity_aabb_mm(r, unit_to_mm)
                        for r in model.by_type("IfcFurniture")
                    )
                    if b is not None
                ]
                if len(rack_boxes) >= 4:
                    for svc, boxes in service_aabbs.items():
                        covered = 0
                        for rb in rack_boxes:
                            if any(
                                dx <= 2500.0 and dy <= 2500.0
                                for _, dx, dy, _ in (
                                    DeliverablePackager._aabb_axis_gaps_mm(rb, sb)
                                    for sb in boxes
                                )
                            ):
                                covered += 1
                        cov_ratio = covered / len(rack_boxes)
                        if cov_ratio < 0.80:
                            mep_issues.append(
                                f"service '{svc}' covers only {cov_ratio * 100:.0f}% "
                                "of modeled racks within 2500 mm XY (>= 80% required)"
                            )

                tray_boxes = service_aabbs.get("cable_tray", [])
                bus_boxes = service_aabbs.get("busway", [])
                if tray_boxes and bus_boxes:
                    min_sep = DeliverablePackager._min_edge_separation_mm(
                        tray_boxes, bus_boxes
                    )
                    if min_sep is not None and min_sep < 299.0:
                        mep_issues.append(
                            f"cable_tray and busway edge-to-edge "
                            f"separation is {min_sep:.1f} mm (< 300 mm required)"
                        )

                # Détection locale de collisions dures (> 2 mm) entre services MEP distincts
                svc_names = sorted(service_named_boxes.keys())
                cross_clashes = 0
                cross_samples: List[str] = []
                for idx_a in range(len(svc_names)):
                    for idx_b in range(idx_a + 1, len(svc_names)):
                        for name_a, box_a in service_named_boxes[svc_names[idx_a]]:
                            for name_b, box_b in service_named_boxes[svc_names[idx_b]]:
                                ox, oy, oz = DeliverablePackager._aabb_overlap_mm(
                                    box_a, box_b
                                )
                                if ox > 2.0 and oy > 2.0 and oz > 2.0:
                                    cross_clashes += 1
                                    if len(cross_samples) < 3:
                                        cross_samples.append(f"{name_a} vs {name_b}")
                if cross_clashes > 0:
                    mep_issues.append(
                        f"{cross_clashes} hard clash(es) between different MEP services "
                        f"(e.g. {', '.join(cross_samples)}; use distinct non-overlapping Z elevations)"
                    )

                # Détection locale de collisions dures (> 2 mm) MEP vs structure/équipements du modèle
                obstacle_entities: List[Any] = []
                obs_seen_ids: Set[int] = set()
                for obs_cls in (
                    "IfcColumn",
                    "IfcBeam",
                    "IfcWall",
                    "IfcWallStandardCase",
                    "IfcSlab",
                    "IfcFurniture",
                ):
                    for obs in model.by_type(obs_cls):
                        if obs.id() not in seen_ids and obs.id() not in obs_seen_ids:
                            obs_seen_ids.add(obs.id())
                            obstacle_entities.append(obs)
                skip_zone_tokens = ("zone", "envelope", "boundary", "room", "hall", "plenum")
                for proxy in model.by_type("IfcBuildingElementProxy"):
                    if proxy.id() in seen_ids or proxy.id() in obs_seen_ids:
                        continue
                    p_label = " ".join(
                        str(getattr(proxy, attr, "") or "")
                        for attr in ("Name", "ObjectType", "Description")
                    ).lower()
                    if any(tok in p_label for tok in skip_zone_tokens):
                        continue
                    obs_seen_ids.add(proxy.id())
                    obstacle_entities.append(proxy)

                obs_named_boxes: List[
                    Tuple[str, Tuple[float, float, float, float, float, float]]
                ] = []
                for idx_o, obs in enumerate(obstacle_entities):
                    obs_box = DeliverablePackager._extract_entity_aabb_mm(obs, unit_to_mm)
                    if obs_box is not None:
                        obs_name = str(getattr(obs, "Name", None) or f"obstacle_{idx_o}")
                        obs_named_boxes.append((obs_name, obs_box))

                bg_clashes = 0
                bg_samples: List[str] = []
                for svc_key in svc_names:
                    for seg_name, seg_box in service_named_boxes[svc_key]:
                        for obs_name, obs_box in obs_named_boxes:
                            ox, oy, oz = DeliverablePackager._aabb_overlap_mm(
                                seg_box, obs_box
                            )
                            if ox > 2.0 and oy > 2.0 and oz > 2.0:
                                bg_clashes += 1
                                if len(bg_samples) < 3:
                                    bg_samples.append(f"{seg_name} vs {obs_name}")
                if bg_clashes > 0:
                    mep_issues.append(
                        f"{bg_clashes} hard clash(es) between MEP segments and "
                        f"structural/equipment obstacles (e.g. {', '.join(bg_samples)}; "
                        "shift X/Y/Z clear of columns, racks and equipment by > 2 mm)"
                    )
            if mep_issues:
                return f"{ifc_path.name}: " + "; ".join(mep_issues)
            return None
        except Exception:
            return None

    def _check_solution_script_execution(self, sol_path: Path) -> List[str]:
        """
        @definition : Exécute output/solution.py à froid dans un dossier isolé et valide l'IFC produit.
        @args/params : sol_path (Path) - chemin vers le script output/solution.py.
        @return : List[str] - erreurs d'exécution, d'argument sys.argv[1] ou de schéma IFC4.
        """
        errors: List[str] = []
        sol_text = sol_path.read_text(encoding="utf-8", errors="ignore")
        uses_ifc = "ifcopenshell" in sol_text
        with tempfile.TemporaryDirectory(prefix="ple_sol_check_") as tmp:
            tmp_dir = Path(tmp)
            isolated_sol = tmp_dir / "solution.py"
            isolated_sol.write_text(sol_text, encoding="utf-8")
            tmp_ifc = tmp_dir / "check.ifc"
            try:
                proc = subprocess.run(
                    [sys.executable, str(isolated_sol), str(tmp_ifc)],
                    cwd=str(tmp_dir),
                    capture_output=True,
                    text=True,
                    timeout=60,
                    check=False,
                )
            except subprocess.TimeoutExpired:
                return ["output/solution.py: cold execution timed out (>60s)"]
            except Exception as exc:
                return [f"output/solution.py: cold execution failed ({exc})"]

            if proc.returncode != 0:
                tail = (proc.stderr or proc.stdout or "").strip()[-600:]
                return [
                    f"output/solution.py: script exited {proc.returncode}: {tail}"
                ]

            if uses_ifc:
                if not tmp_ifc.is_file() or tmp_ifc.stat().st_size == 0:
                    errors.append(
                        "output/solution.py: did not write output IFC to sys.argv[1]"
                    )
                else:
                    bldg_err = self._check_ifc_buildings(tmp_ifc)
                    if bldg_err:
                        errors.append(f"output/solution.py -> {bldg_err}")
                    else:
                        sol_low = sol_text.lower()
                        multi_service = any(
                            tok in sol_low for tok in ("tray", "busway")
                        ) and any(tok in sol_low for tok in ("chw", "pipe"))
                        mep_err = self._check_ifc_mep_segments(
                            tmp_ifc, require_all_services=multi_service
                        )
                        if mep_err:
                            errors.append(f"output/solution.py -> {mep_err}")
        return errors

    @staticmethod
    def _check_xlsx_formulas(
        xlsx_path: Path, require_formulas: bool = False
    ) -> List[str]:
        """
        @definition : Vérifie erreurs Excel, NaN/Inf et présence de formules vivantes (=...).
        @args/params : xlsx_path (Path), require_formulas (bool) - exige au moins une formule.
        @return : List[str] - liste des erreurs détectées (vide si sain).
        """
        try:
            import openpyxl
        except ImportError:
            return []

        errors: List[str] = []
        formula_count = 0
        try:
            wb = openpyxl.load_workbook(str(xlsx_path), data_only=False)
        except Exception as exc:
            return [f"{xlsx_path.name}: invalid xlsx ({exc})"]

        try:
            for sheet_name in wb.sheetnames:
                ws = wb[sheet_name]
                sheet_placeholder_reported = False
                for row in ws.iter_rows(values_only=True):
                    for cell in row:
                        if isinstance(cell, str):
                            stripped = cell.strip()
                            if stripped.startswith("="):
                                formula_count += 1
                            upper_val = stripped.upper()
                            if any(tok in upper_val for tok in EXCEL_ERROR_TOKENS):
                                errors.append(
                                    f"{xlsx_path.name}[{sheet_name}]: excel error {cell!r}"
                                )
                                break
                            # Rejet des cellules placeholder/TBD sans interrompre le comptage des formules
                            if not sheet_placeholder_reported and (
                                upper_val in {"TBD", "TODO", "PLACEHOLDER"}
                                or "PLACEHOLDER" in upper_val
                                or upper_val.startswith("TODO:")
                                or upper_val.startswith("TBD:")
                            ):
                                errors.append(
                                    f"{xlsx_path.name}[{sheet_name}]: placeholder/TBD cell value "
                                    f"{cell!r} (replace with real calculated values)"
                                )
                                sheet_placeholder_reported = True
                        elif isinstance(cell, float) and (
                            math.isnan(cell) or math.isinf(cell)
                        ):
                            errors.append(
                                f"{xlsx_path.name}[{sheet_name}]: non-finite value {cell}"
                            )
                            break
        finally:
            wb.close()

        # Exiger au moins une formule active lorsque le workspace fournit un template .xlsx
        if require_formulas and formula_count == 0:
            errors.append(
                f"{xlsx_path.name}: no live Excel formulas (=...) found"
            )
        return errors

    @staticmethod
    def _check_xlsx_register_sheets(
        xlsx_path: Path, min_rows: int = 0
    ) -> List[str]:
        """
        @definition : Audite les onglets *register*/*constraint* à l'intérieur d'un .xlsx.
        @args/params : xlsx_path (Path), min_rows (int) - seuil minimal de lignes actives.
        @return : List[str] - erreurs relevées sur les onglets de registre.
        """
        try:
            import openpyxl
        except ImportError:
            return []

        try:
            wb = openpyxl.load_workbook(str(xlsx_path), data_only=True)
        except Exception:
            return []

        errors: List[str] = []
        try:
            for sheet_name in wb.sheetnames:
                lower_sheet = sheet_name.lower()
                if "register" not in lower_sheet and "constraint" not in lower_sheet:
                    continue
                ws = wb[sheet_name]
                rows: List[List[str]] = []
                for raw_row in ws.iter_rows(values_only=True):
                    if any(c is not None and str(c).strip() for c in raw_row):
                        rows.append(
                            ["" if c is None else str(c).strip() for c in raw_row]
                        )
                data_rows = rows[1:] if len(rows) > 1 else []
                for idx, row in enumerate(data_rows, start=2):
                    joined = " ".join(row).upper()
                    if any(tok in joined for tok in OBSOLETE_DOC_TOKENS):
                        errors.append(
                            f"{xlsx_path.name}[{sheet_name}] row {idx}: obsolete/distractor document referenced"
                        )
                        break
                if min_rows > 0 and len(data_rows) < min_rows:
                    errors.append(
                        f"{xlsx_path.name}[{sheet_name}]: only {len(data_rows)} active rows (< {min_rows})"
                    )
        finally:
            wb.close()
        return errors

    @staticmethod
    def _extract_json_register_entries(raw: Any) -> Optional[List[Any]]:
        """
        @definition : Extrait la liste d'entrées d'un registre JSON (liste ou dict structuré).
        @args/params : raw (Any) - objet JSON décodé.
        @return : Optional[List[Any]] - liste des clauses extraites ou None si format inconnu.
        """
        if isinstance(raw, list):
            return raw
        if isinstance(raw, dict):
            for key in ("constraints", "rows", "items", "register", "requirements"):
                val = raw.get(key)
                if isinstance(val, list):
                    return val
            for val in raw.values():
                if isinstance(val, list) and all(
                    isinstance(item, (dict, str)) for item in val
                ):
                    return val
        return None

    @staticmethod
    def _check_pdf_deliverable(pdf_path: Path) -> List[str]:
        """
        @definition : Vérifie qu'un livrable PDF est réel (non-placeholder) et contient du texte extractible.
        @args/params : pdf_path (Path) - chemin vers le fichier PDF à auditer.
        @return : List[str] - anomalies détectées (vide si conforme).
        """
        if not pdf_path.is_file():
            return [f"{pdf_path.name}: missing PDF deliverable"]
        size = pdf_path.stat().st_size
        if size < 1024:
            return [
                f"{pdf_path.name}: placeholder or empty PDF ({size} bytes < 1024 bytes; "
                "generate a real multi-section calculations PDF with pymupdf/reportlab/matplotlib)"
            ]
        try:
            import pymupdf
        except ImportError:
            return []
        try:
            with pymupdf.open(str(pdf_path)) as doc:
                if len(doc) < 1:
                    return [f"{pdf_path.name}: PDF has 0 pages"]
                text = "\n".join(page.get_text("text") or "" for page in doc).strip()
        except Exception as exc:
            return [f"{pdf_path.name}: unreadable PDF ({exc})"]
        compact_len = len("".join(text.split()))
        low_text = text.lower()
        if compact_len < 100 or "placeholder" in low_text or "todo:" in low_text:
            return [
                f"{pdf_path.name}: PDF has insufficient extractable calculation text "
                f"({compact_len} chars < 100) or placeholder content"
            ]
        return []

    @staticmethod
    def _check_markdown_deliverable(md_path: Path) -> List[str]:
        """
        @definition : Vérifie qu'un livrable Markdown structurant (ex. design_basis.md) est substantiel et non-placeholder.
        @args/params : md_path (Path) - chemin vers le fichier .md.
        @return : List[str] - anomalies détectées (vide si conforme).
        """
        lname = md_path.name.lower()
        if not (
            lname in {"design_basis.md", "memo.md", "report.md"}
            or lname.startswith("design_basis")
        ):
            return []
        if not md_path.is_file():
            return [f"{md_path.name}: missing markdown deliverable"]
        size = md_path.stat().st_size
        try:
            text = md_path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            return []
        if size < 1000 or "placeholder" in text.lower():
            return [
                f"{md_path.name}: minimal or placeholder markdown deliverable "
                f"({size} bytes < 1000 bytes; write full basis, tables, conflicts, and JSON block)"
            ]
        return []

    @staticmethod
    def _extract_dxf_layers_and_count(
        dxf_path: Path,
    ) -> Optional[Tuple[Set[str], int]]:
        """
        @definition : Extrait les calques et le nombre d'entités modelspace d'un DXF (via ezdxf ou parseur ASCII).
        @args/params : dxf_path (Path) - chemin du fichier .dxf.
        @return : Optional[Tuple[Set[str], int]] - (calques, nb_entités) ou None si illisible.
        """
        try:
            import ezdxf

            doc = ezdxf.readfile(str(dxf_path))
            layers = {str(layer.dxf.name) for layer in doc.layers}
            count = len(list(doc.modelspace()))
            return (layers, count)
        except ImportError:
            pass
        except Exception:
            return None

        # Repli hors-ligne : lecture directe des paires (code, valeur) d'un DXF ASCII
        try:
            raw_lines = dxf_path.read_text(encoding="utf-8", errors="ignore").splitlines()
        except OSError:
            return None
        if len(raw_lines) < 4:
            return None
        layers: Set[str] = set()
        entity_count = 0
        section = ""
        table_name = ""
        in_layer_record = False
        has_section = False
        idx = 0
        while idx + 1 < len(raw_lines):
            code = raw_lines[idx].strip()
            val = raw_lines[idx + 1].strip()
            idx += 2
            if code == "0" and val == "SECTION":
                has_section = True
                section = ""
                table_name = ""
                in_layer_record = False
            elif code == "2" and has_section and not section:
                section = val.upper()
            elif code == "0" and val == "ENDSEC":
                section = ""
                table_name = ""
                in_layer_record = False
            elif section == "TABLES":
                if code == "0" and val == "TABLE":
                    table_name = ""
                    in_layer_record = False
                elif code == "2" and not table_name:
                    table_name = val.upper()
                elif code == "0" and val == "ENDTAB":
                    table_name = ""
                    in_layer_record = False
                elif table_name == "LAYER":
                    if code == "0" and val == "LAYER":
                        in_layer_record = True
                    elif code == "0":
                        in_layer_record = False
                    elif in_layer_record and code == "2" and val:
                        layers.add(val)
            elif section == "ENTITIES" and code == "0" and val != "ENDSEC":
                entity_count += 1
        if not has_section:
            return None
        return (layers, entity_count)

    def _check_template_parity(self, deliverable_path: Path) -> List[str]:
        """
        @definition : Vérifie qu'un livrable .xlsx ou .dxf préserve les onglets, colonnes et calques de templates/<nom>_template.*.
        @args/params : deliverable_path (Path) - fichier livrable extrait ou direct.
        @return : List[str] - violations de parité template détectées.
        """
        templates_dir = self.output_dir / "templates"
        if not templates_dir.is_dir():
            return []
        suffix = deliverable_path.suffix.lower()
        if suffix not in {".xlsx", ".dxf"}:
            return []

        # Associer templates/<nom>_template.<ext> au livrable <nom>.<ext>
        matched_tpl: Optional[Path] = None
        target_name = deliverable_path.name.lower()
        for tpl in sorted(templates_dir.iterdir()):
            if not tpl.is_file() or tpl.suffix.lower() != suffix:
                continue
            tpl_stem = tpl.stem.lower()
            if tpl_stem.endswith("_template"):
                canonical = f"{tpl_stem[: -len('_template')]}{suffix}"
                if canonical == target_name:
                    matched_tpl = tpl
                    break
        if matched_tpl is None:
            return []

        errors: List[str] = []
        if suffix == ".xlsx":
            try:
                import openpyxl
            except ImportError:
                return []
            try:
                tpl_wb = openpyxl.load_workbook(str(matched_tpl), data_only=False)
                del_wb = openpyxl.load_workbook(str(deliverable_path), data_only=False)
            except Exception as exc:
                return [
                    f"{deliverable_path.name}: template_parity violation (unreadable workbook: {exc})"
                ]
            try:
                tpl_sheets = list(tpl_wb.sheetnames)
                del_sheets = set(del_wb.sheetnames)
                missing_sheets = [s for s in tpl_sheets if s not in del_sheets]
                if missing_sheets:
                    errors.append(
                        f"{deliverable_path.name}: template_parity violation "
                        f"(missing sheets {missing_sheets} from templates/{matched_tpl.name}; "
                        f"copy templates/{matched_tpl.name} as starting base instead of rebuilding from scratch)"
                    )
                for sname in tpl_sheets:
                    if sname not in del_sheets:
                        continue
                    t_ws = tpl_wb[sname]
                    d_ws = del_wb[sname]
                    tpl_headers = [
                        str(c).strip()
                        for c in next(t_ws.iter_rows(min_row=1, max_row=1, values_only=True), ())
                        if c is not None and str(c).strip()
                    ]
                    if not tpl_headers:
                        continue
                    del_headers_pool: Set[str] = set()
                    for row in d_ws.iter_rows(min_row=1, max_row=3, values_only=True):
                        for c in row:
                            if c is not None and str(c).strip():
                                del_headers_pool.add(str(c).strip().lower())
                    missing_cols = [
                        h for h in tpl_headers if h.lower() not in del_headers_pool
                    ]
                    if missing_cols:
                        errors.append(
                            f"{deliverable_path.name}[{sname}]: template_parity violation "
                            f"(missing header columns {missing_cols[:6]} from templates/{matched_tpl.name}; "
                            f"copy templates/{matched_tpl.name} and preserve its headers)"
                        )
                    # Vérifier la complétude des lignes d'identifiants pré-remplies (colonne A)
                    lower_sname = sname.lower()
                    skip_sheet = any(
                        tok in lower_sname
                        for tok in ("instruction", "readme", "note", "legend")
                    )
                    if not skip_sheet:
                        tpl_ids: List[str] = []
                        seen_ids: Set[str] = set()
                        ignore_prefixes = ("note", "total", "example", "subtotal")
                        for t_row in t_ws.iter_rows(min_row=2, values_only=True):
                            if not t_row or t_row[0] is None:
                                continue
                            raw_id = str(t_row[0]).strip()
                            if not raw_id or raw_id.startswith("=") or len(raw_id) > 32:
                                continue
                            if raw_id.lower().startswith(ignore_prefixes):
                                continue
                            key_id = raw_id.lower()
                            if key_id not in seen_ids:
                                seen_ids.add(key_id)
                                tpl_ids.append(raw_id)
                        if len(tpl_ids) >= 2:
                            del_row_filled: Dict[str, bool] = {}
                            for d_row in d_ws.iter_rows(min_row=2, values_only=True):
                                if not d_row or d_row[0] is None:
                                    continue
                                d_id = str(d_row[0]).strip().lower()
                                if not d_id:
                                    continue
                                has_data = any(
                                    c is not None and str(c).strip() != ""
                                    for c in d_row[1:]
                                )
                                del_row_filled[d_id] = del_row_filled.get(d_id, False) or has_data
                            missing_or_blank = [
                                rid for rid in tpl_ids if not del_row_filled.get(rid.lower(), False)
                            ]
                            if missing_or_blank:
                                errors.append(
                                    f"{deliverable_path.name}[{sname}]: template_parity violation "
                                    f"(missing or blank pre-seeded item rows {missing_or_blank[:8]} "
                                    f"from templates/{matched_tpl.name}; populate every pre-seeded row)"
                                )

                    # Vérifier que les onglets contenant des formules dans le template conservent des formules vivantes
                    tpl_formula_count = sum(
                        1
                        for t_row in t_ws.iter_rows(values_only=True)
                        for c in t_row
                        if isinstance(c, str) and c.strip().startswith("=")
                    )
                    if tpl_formula_count >= 1:
                        del_formula_count = sum(
                            1
                            for d_row in d_ws.iter_rows(values_only=True)
                            for c in d_row
                            if isinstance(c, str) and c.strip().startswith("=")
                        )
                        if del_formula_count == 0:
                            errors.append(
                                f"{deliverable_path.name}[{sname}]: template_parity violation "
                                f"(live Excel formulas '=...' from templates/{matched_tpl.name}[{sname}] "
                                f"were overwritten with static values; keep dynamic formulas)"
                            )
            finally:
                tpl_wb.close()
                del_wb.close()
        elif suffix == ".dxf":
            tpl_info = self._extract_dxf_layers_and_count(matched_tpl)
            del_info = self._extract_dxf_layers_and_count(deliverable_path)
            if del_info is None:
                return [
                    f"{deliverable_path.name}: template_parity violation "
                    f"(unreadable DXF; load templates/{matched_tpl.name} with ezdxf.readfile())"
                ]
            del_layers, del_count = del_info
            if tpl_info is not None:
                tpl_layers, _ = tpl_info
                ignored = {"0", "defpoints"}
                missing_layers = sorted(
                    ly for ly in tpl_layers if ly.lower() not in ignored and ly not in del_layers
                )
                if missing_layers:
                    errors.append(
                        f"{deliverable_path.name}: template_parity violation "
                        f"(missing layers {missing_layers[:8]} from templates/{matched_tpl.name}; "
                        f"load templates/{matched_tpl.name} with ezdxf.readfile() and preserve its layers/footprint)"
                    )
            if del_count < 5:
                errors.append(
                    f"{deliverable_path.name}: template_parity violation "
                    f"(only {del_count} DXF entities in modelspace < 5)"
                )
        return errors

    def _collect_active_workspace_docs(self) -> Dict[str, str]:
        """
        @definition : Inventorie les identifiants de documents actifs sous project/ et library/ (hors archives/obsolètes).
        @args/params : Aucun (utilise self.output_dir).
        @return : Dict[str, str] - table token_majuscule -> chemin relatif du document actif.
        """
        allowed_exts = {
            ".pdf",
            ".docx",
            ".xlsx",
            ".csv",
            ".dxf",
            ".ifc",
            ".ply",
            ".xml",
            ".md",
        }
        tokens: Dict[str, str] = {}
        for root_name in ("project", "library"):
            root_dir = self.output_dir / root_name
            if not root_dir.is_dir():
                continue
            for path in sorted(root_dir.rglob("*")):
                if not path.is_file() or path.suffix.lower() not in allowed_exts:
                    continue
                if path.name.lower() in {"readme.txt", "sha256sums"}:
                    continue
                rel_posix = path.relative_to(self.output_dir).as_posix()
                rel_lower = rel_posix.lower()
                rel_upper = rel_posix.upper()
                if "90_archive" in rel_lower or any(
                    tok in rel_upper for tok in OBSOLETE_DOC_TOKENS
                ):
                    continue
                candidates = [path.name.upper(), path.stem.upper()]
                parts = path.stem.split("_")
                if parts and len(parts[0]) >= 4:
                    candidates.append(parts[0].upper())
                if len(parts) >= 2 and parts[0].upper() in {"UFC", "29"}:
                    candidates.append(f"{parts[0]}_{parts[1]}".upper())
                for tok in candidates:
                    if len(tok) >= 4:
                        tokens[tok] = rel_posix
        return tokens

    @classmethod
    def _check_constraint_register(
        cls,
        reg_path: Path,
        min_rows: int = 0,
        active_doc_tokens: Optional[Dict[str, str]] = None,
    ) -> List[str]:
        """
        @definition : Vérifie l'exhaustivité, l'absence de distracteurs et la provenance active d'un registre (.csv/.xlsx/.json).
        @args/params : reg_path (Path), min_rows (int), active_doc_tokens (Optional[Dict[str, str]]).
        @return : List[str] - liste des erreurs détectées (vide si conforme).
        """
        rows: List[List[str]] = []
        suffix = reg_path.suffix.lower()
        if suffix == ".csv":
            with reg_path.open("r", encoding="utf-8", errors="ignore") as handle:
                for raw_row in csv.reader(handle):
                    if any(str(c).strip() for c in raw_row):
                        rows.append([str(c).strip() for c in raw_row])
        elif suffix == ".xlsx":
            try:
                import openpyxl
            except ImportError:
                return []
            try:
                wb = openpyxl.load_workbook(str(reg_path), data_only=True)
            except Exception as exc:
                return [f"{reg_path.name}: unreadable register ({exc})"]
            try:
                ws = wb[wb.sheetnames[0]]
                for raw_row in ws.iter_rows(values_only=True):
                    if any(c is not None and str(c).strip() for c in raw_row):
                        rows.append(
                            ["" if c is None else str(c).strip() for c in raw_row]
                        )
            finally:
                wb.close()
        elif suffix == ".json":
            try:
                raw_json = json.loads(reg_path.read_text(encoding="utf-8"))
            except Exception as exc:
                return [f"{reg_path.name}: invalid json register ({exc})"]
            entries = cls._extract_json_register_entries(raw_json)
            if entries is None:
                return [f"{reg_path.name}: json register must contain a list of entries"]
            errors: List[str] = []
            for idx, entry in enumerate(entries, start=1):
                serialized = (
                    entry
                    if isinstance(entry, str)
                    else json.dumps(entry, ensure_ascii=False)
                ).upper()
                if any(tok in serialized for tok in OBSOLETE_DOC_TOKENS):
                    errors.append(
                        f"{reg_path.name} entry {idx}: obsolete/distractor document referenced"
                    )
                    break
            if min_rows > 0 and len(entries) < min_rows:
                errors.append(
                    f"{reg_path.name}: only {len(entries)} active rows (< {min_rows})"
                )
            if active_doc_tokens and entries:
                matched_rows = 0
                distinct_docs: Set[str] = set()
                for entry in entries:
                    serialized = (
                        entry
                        if isinstance(entry, str)
                        else json.dumps(entry, ensure_ascii=False)
                    ).upper()
                    hits = {
                        rel_doc
                        for tok, rel_doc in active_doc_tokens.items()
                        if tok in serialized
                    }
                    if hits:
                        matched_rows += 1
                        distinct_docs.update(hits)
                sample_docs = sorted(
                    {Path(v).name for v in active_doc_tokens.values()}
                )[:8]
                total_active_project = len(
                    {
                        v
                        for v in active_doc_tokens.values()
                        if v.startswith("project/")
                    }
                )
                if matched_rows / len(entries) < 0.60:
                    errors.append(
                        f"{reg_path.name}: provenance violation (only {matched_rows}/{len(entries)} "
                        "rows cite an actual active project/library document ID; inspect and cite "
                        f"real active files such as {', '.join(sample_docs)})"
                    )
                if total_active_project >= 8 and len(distinct_docs) < 5:
                    errors.append(
                        f"{reg_path.name}: provenance coverage too narrow (only {len(distinct_docs)} "
                        f"distinct active documents cited across {total_active_project} active project "
                        "files; read all active project/ folders and register constraints from each)"
                    )
            return errors
        else:
            return []

        # Ignorer la ligne d'en-tête pour compter les clauses actives
        data_rows = rows[1:] if len(rows) > 1 else []
        errors = []
        for idx, row in enumerate(data_rows, start=2):
            joined = " ".join(row).upper()
            if any(tok in joined for tok in OBSOLETE_DOC_TOKENS):
                errors.append(
                    f"{reg_path.name} row {idx}: obsolete/distractor document referenced"
                )
                break
        if min_rows > 0 and len(data_rows) < min_rows:
            errors.append(
                f"{reg_path.name}: only {len(data_rows)} active rows (< {min_rows})"
            )
        if active_doc_tokens and data_rows:
            matched_rows = 0
            distinct_docs = set()
            for row in data_rows:
                joined = " ".join(row).upper()
                hits = {
                    rel_doc
                    for tok, rel_doc in active_doc_tokens.items()
                    if tok in joined
                }
                if hits:
                    matched_rows += 1
                    distinct_docs.update(hits)
            sample_docs = sorted(
                {Path(v).name for v in active_doc_tokens.values()}
            )[:8]
            total_active_project = len(
                {
                    v
                    for v in active_doc_tokens.values()
                    if v.startswith("project/")
                }
            )
            if matched_rows / len(data_rows) < 0.60:
                errors.append(
                    f"{reg_path.name}: provenance violation (only {matched_rows}/{len(data_rows)} "
                    "rows cite an actual active project/library document ID; inspect and cite "
                    f"real active files such as {', '.join(sample_docs)})"
                )
            if total_active_project >= 8 and len(distinct_docs) < 5:
                errors.append(
                    f"{reg_path.name}: provenance coverage too narrow (only {len(distinct_docs)} "
                    f"distinct active documents cited across {total_active_project} active project "
                    "files; read all active project/ folders and register constraints from each)"
                )
        return errors

    @staticmethod
    def _is_register_name(filename: str) -> bool:
        """
        @definition : Indique si un nom de fichier désigne un registre de contraintes.
        @args/params : filename (str) - nom de fichier ou membre d'archive.
        @return : bool - True si le nom contient 'register' ou 'constraint'.
        """
        lower_name = Path(filename).name.lower()
        return "register" in lower_name or "constraint" in lower_name

    def _audit_zip_deliverable(self, zip_path: Path) -> List[str]:
        """
        @definition : Vérifie l'intégrité d'un livrable .zip, ses .xlsx (formules/onglets) et registres.
        @args/params : zip_path (Path) - chemin vers l'archive .zip.
        @return : List[str] - erreurs détectées dans l'archive.
        """
        if not zip_path.exists() or zip_path.stat().st_size == 0:
            return [f"{zip_path.name}: empty or missing zip"]
        errors: List[str] = []
        min_reg_rows = 20 if len(self.initial_files) >= 20 else 0
        has_initial_xlsx = any(f.lower().endswith(".xlsx") for f in self.initial_files)
        active_doc_tokens = self._collect_active_workspace_docs()
        try:
            with zipfile.ZipFile(str(zip_path), "r") as zf:
                bad_member = zf.testzip()
                if bad_member is not None:
                    return [f"{zip_path.name}: corrupt member {bad_member}"]
                members = [m for m in zf.namelist() if not m.endswith("/")]
                if not members:
                    return [f"{zip_path.name}: empty archive"]
                with tempfile.TemporaryDirectory(prefix="ple_zip_audit_") as tmp:
                    tmp_dir = Path(tmp)
                    for member in members:
                        lower_m = member.lower()
                        is_xlsx = lower_m.endswith(".xlsx")
                        is_csv = lower_m.endswith(".csv")
                        is_pdf = lower_m.endswith(".pdf")
                        is_md = lower_m.endswith(".md")
                        is_dxf = lower_m.endswith(".dxf")
                        is_reg_json = lower_m.endswith(".json") and self._is_register_name(
                            member
                        )
                        if not (
                            is_xlsx
                            or is_csv
                            or is_pdf
                            or is_md
                            or is_dxf
                            or is_reg_json
                        ):
                            continue
                        extracted = Path(zf.extract(member, path=tmp_dir))
                        if is_pdf:
                            errors.extend(self._check_pdf_deliverable(extracted))
                        if is_md:
                            errors.extend(self._check_markdown_deliverable(extracted))
                        if is_dxf:
                            errors.extend(self._check_template_parity(extracted))
                        if is_xlsx:
                            req_formulas = (
                                has_initial_xlsx
                                and not self._is_register_name(extracted.name)
                            )
                            errors.extend(
                                self._check_xlsx_formulas(
                                    extracted, require_formulas=req_formulas
                                )
                            )
                            errors.extend(
                                self._check_xlsx_register_sheets(
                                    extracted, min_rows=min_reg_rows
                                )
                            )
                            errors.extend(self._check_template_parity(extracted))
                        if self._is_register_name(member):
                            errors.extend(
                                self._check_constraint_register(
                                    extracted,
                                    min_rows=min_reg_rows,
                                    active_doc_tokens=active_doc_tokens,
                                )
                            )
        except Exception as exc:
            errors.append(f"{zip_path.name}: invalid zip ({exc})")
        return errors

    def validate_deliverables(
        self, expected_files: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        @definition : Vérifie présence, taille (> 0), IFC, Excel et registres des livrables.
        @args/params : expected_files (Optional[List[str]]) - chemins attendus éventuels.
        @return : Dict[str, Any] - bilan incluant ifc_errors et zip_errors.
        """
        ifc_errors: List[str] = []
        zip_errors: List[str] = []
        min_reg_rows = 20 if len(self.initial_files) >= 20 else 0
        has_initial_xlsx = any(f.lower().endswith(".xlsx") for f in self.initial_files)
        active_doc_tokens = self._collect_active_workspace_docs()

        if expected_files:
            status: Dict[str, Any] = {}
            all_valid = True
            for file_name in expected_files:
                target_path = self.output_dir / file_name
                exists = target_path.exists() and target_path.is_file()
                size = target_path.stat().st_size if exists else 0
                is_valid = exists and size > 0
                suffix = target_path.suffix.lower()
                if is_valid and suffix == ".ifc":
                    err = self._check_ifc_buildings(target_path)
                    if err:
                        is_valid = False
                        ifc_errors.append(err)
                elif is_valid and suffix == ".zip":
                    z_errs = self._audit_zip_deliverable(target_path)
                    if z_errs:
                        is_valid = False
                        zip_errors.extend(z_errs)
                elif is_valid and suffix == ".xlsx":
                    req_formulas = (
                        has_initial_xlsx
                        and not self._is_register_name(target_path.name)
                    )
                    x_errs = self._check_xlsx_formulas(
                        target_path, require_formulas=req_formulas
                    )
                    x_errs.extend(
                        self._check_xlsx_register_sheets(
                            target_path, min_rows=min_reg_rows
                        )
                    )
                    if self._is_register_name(target_path.name):
                        x_errs.extend(
                            self._check_constraint_register(
                                target_path,
                                min_rows=min_reg_rows,
                                active_doc_tokens=active_doc_tokens,
                            )
                        )
                    x_errs.extend(self._check_template_parity(target_path))
                    if x_errs:
                        is_valid = False
                        zip_errors.extend(x_errs)
                elif is_valid and suffix in {".csv", ".json"} and self._is_register_name(
                    target_path.name
                ):
                    r_errs = self._check_constraint_register(
                        target_path,
                        min_rows=min_reg_rows,
                        active_doc_tokens=active_doc_tokens,
                    )
                    if r_errs:
                        is_valid = False
                        zip_errors.extend(r_errs)
                status[file_name] = {
                    "exists": exists,
                    "size_bytes": size,
                    "valid": is_valid,
                }
                if not is_valid:
                    all_valid = False
            return {
                "all_valid": all_valid,
                "details": status,
                "ifc_errors": ifc_errors,
                "zip_errors": zip_errors,
            }

        created_files: List[str] = []
        if self.output_dir.exists():
            for path in sorted(self.output_dir.rglob("*")):
                if not path.is_file():
                    continue
                rel_parts = path.relative_to(self.output_dir).parts
                if any(part.startswith(".") or part == "__pycache__" for part in rel_parts):
                    continue
                rel_str = str(path.relative_to(self.output_dir))
                if rel_str not in self.initial_files and path.stat().st_size > 0:
                    created_files.append(rel_str)

        # Contrôle déterministe des IFC créés (en ignorant les brouillons test_*/debug_*/tmp_* hors output/submission)
        ifc_targets = [
            self.output_dir / rel
            for rel in created_files
            if rel.lower().endswith(".ifc")
            and (
                Path(rel).parts[0] in ("output", "submission")
                or not Path(rel).name.lower().startswith(
                    ("test_", "debug_", "tmp_", "check_")
                )
            )
        ]
        default_ifc = self.output_dir / "submission" / "model.ifc"
        if default_ifc.is_file() and default_ifc not in ifc_targets:
            ifc_targets.append(default_ifc)
        # Compter submission/model.ifc comme livrable créé si le stub initial a été écrasé sur place
        if (
            default_ifc.is_file()
            and self._initial_model_ifc_sha256 is not None
            and "submission/model.ifc" not in created_files
            and hashlib.sha256(default_ifc.read_bytes()).hexdigest()
            != self._initial_model_ifc_sha256
        ):
            created_files.append("submission/model.ifc")
        ref_example_ifc = self.output_dir / "docs" / "example.ifc"
        for ifc_file in ifc_targets:
            err = self._check_ifc_buildings(ifc_file)
            if err:
                ifc_errors.append(err)
            else:
                # Vérifier la parité d'unité de longueur avec docs/example.ifc si présent
                if (
                    ref_example_ifc.is_file()
                    and ifc_file.resolve() != ref_example_ifc.resolve()
                ):
                    unit_err = self._check_ifc_unit_parity(ifc_file, ref_example_ifc)
                    if unit_err:
                        ifc_errors.append(unit_err)
                    ifc_errors.extend(
                        self._check_ifc_reference_contract(
                            ifc_file, ref_example_ifc, work_dir=self.output_dir
                        )
                    )
                if self._initial_solution_sha256 is not None:
                    mep_err = self._check_ifc_mep_segments(ifc_file)
                    if mep_err:
                        ifc_errors.append(mep_err)

        # Audit déterministe de output/solution.py (remplacement du stub + exécution isolée à froid)
        if self._initial_solution_sha256 is not None:
            sol_path = self.output_dir / "output" / "solution.py"
            if sol_path.is_file():
                current_sha = hashlib.sha256(sol_path.read_bytes()).hexdigest()
                if current_sha == self._initial_solution_sha256:
                    zip_errors.append(
                        "output/solution.py: submission stub was never replaced"
                    )
                else:
                    if "output/solution.py" not in created_files:
                        created_files.append("output/solution.py")
                    ifc_errors.extend(
                        self._check_solution_script_execution(sol_path)
                    )

        for rel in created_files:
            candidate = self.output_dir / rel
            lower_rel = rel.lower()
            if lower_rel.endswith(".zip"):
                zip_errors.extend(self._audit_zip_deliverable(candidate))
            elif lower_rel.endswith(".pdf") and lower_rel.startswith("output/"):
                zip_errors.extend(self._check_pdf_deliverable(candidate))
            elif lower_rel.endswith(".md") and lower_rel.startswith("output/"):
                zip_errors.extend(self._check_markdown_deliverable(candidate))
            elif lower_rel.endswith(".dxf") and lower_rel.startswith("output/"):
                zip_errors.extend(self._check_template_parity(candidate))
            elif lower_rel.endswith(".xlsx"):
                req_formulas = (
                    has_initial_xlsx and not self._is_register_name(candidate.name)
                )
                zip_errors.extend(
                    self._check_xlsx_formulas(candidate, require_formulas=req_formulas)
                )
                zip_errors.extend(
                    self._check_xlsx_register_sheets(candidate, min_rows=min_reg_rows)
                )
                zip_errors.extend(self._check_template_parity(candidate))
                if self._is_register_name(candidate.name):
                    zip_errors.extend(
                        self._check_constraint_register(
                            candidate,
                            min_rows=min_reg_rows,
                            active_doc_tokens=active_doc_tokens,
                        )
                    )
            elif (
                lower_rel.endswith(".csv") or lower_rel.endswith(".json")
            ) and self._is_register_name(candidate.name):
                zip_errors.extend(
                    self._check_constraint_register(
                        candidate,
                        min_rows=min_reg_rows,
                        active_doc_tokens=active_doc_tokens,
                    )
                )

        all_valid = (
            len(created_files) > 0 and not ifc_errors and not zip_errors
        )
        return {
            "all_valid": all_valid,
            "created_files": created_files,
            "ifc_errors": ifc_errors,
            "zip_errors": zip_errors,
        }


class HarnessHookRegistry:
    """Registre léger de hooks déterministes post_tool et pre_finish (100 % hors-ligne)."""

    def __init__(self) -> None:
        """
        @definition : Initialise les listes de hooks post_tool et pre_finish.
        @args/params : Aucun.
        @return : None.
        """
        self._post_tool_hooks: List[
            Callable[[str, Any, str, Path], Optional[str]]
        ] = []
        self._pre_finish_hooks: List[Callable[[], Optional[Dict[str, str]]]] = []

    def register_post_tool(
        self, hook_fn: Callable[[str, Any, str, Path], Optional[str]]
    ) -> None:
        """
        @definition : Enregistre un hook exécuté juste après un appel d'outil.
        @args/params : hook_fn - fonction (tool_name, tool_args, tool_output, work_dir) -> Optional[str].
        @return : None.
        """
        self._post_tool_hooks.append(hook_fn)

    def run_post_tool(
        self, tool_name: str, tool_args: Any, tool_output: str, work_dir: Path
    ) -> Optional[str]:
        """
        @definition : Exécute les hooks post_tool et agrège les diagnostics éventuels.
        @args/params : tool_name (str), tool_args (Any), tool_output (str), work_dir (Path).
        @return : Optional[str] - texte d'audit à annexer à l'outil, ou None si sain.
        """
        notes: List[str] = []
        for hook_fn in self._post_tool_hooks:
            note = hook_fn(tool_name, tool_args, tool_output, work_dir)
            if note and str(note).strip():
                notes.append(str(note).strip())
        return "\n".join(notes) if notes else None

    def register_pre_finish(
        self, hook_fn: Callable[[], Optional[Dict[str, str]]]
    ) -> None:
        """
        @definition : Enregistre un hook bloquant exécuté avant l'acceptation finale (finish).
        @args/params : hook_fn - fonction () -> Optional[Dict[str, str]] avec action, reason, prompt.
        @return : None.
        """
        self._pre_finish_hooks.append(hook_fn)

    def run_pre_finish(self) -> List[Dict[str, str]]:
        """
        @definition : Exécute les hooks pre_finish et retourne les blocages actifs.
        @args/params : Aucun.
        @return : List[Dict[str, str]] - liste des blocages détectés (vide si conforme).
        """
        blockers: List[Dict[str, str]] = []
        for hook_fn in self._pre_finish_hooks:
            res = hook_fn()
            if isinstance(res, dict) and res.get("reason"):
                blockers.append(res)
        return blockers


def build_default_hooks(
    packager: DeliverablePackager,
    verifier: HardConstraintGateVerifier,
    scratch_dir: Path,
) -> HarnessHookRegistry:
    """
    @definition : Construit les hooks standards post_tool et pre_finish pour le harnais PLE.
    @args/params : packager (DeliverablePackager), verifier (HardConstraintGateVerifier), scratch_dir (Path).
    @return : HarnessHookRegistry - registre configuré prêt à l'emploi.
    """
    registry = HarnessHookRegistry()
    write_tools = {"execute_python_code", "write_workspace_file", "write_file"}

    def _post_tool_deliverable_audit(
        tool_name: str, _tool_args: Any, _tool_output: str, _work_dir: Path
    ) -> Optional[str]:
        """
        @definition : Audite les livrables écrits après un outil de génération/calcul.
        @args/params : tool_name, _tool_args, _tool_output, _work_dir.
        @return : Optional[str] - message [HOOK_AUDIT] si anomalie détectée, sinon None.
        """
        if tool_name not in write_tools:
            return None
        audit = packager.validate_deliverables()
        errs = audit.get("ifc_errors", []) + audit.get("zip_errors", [])
        if not errs:
            return None
        joined = "; ".join(errs)
        hint = ""
        if "schema/EXPRESS violations" in joined:
            hint = (
                " Indice IFC4 : utilise `ifcopenshell.api.run('root.create_entity', ...)`, "
                "`ifcopenshell.api.run('aggregate.assign_object', ...)` pour la hiérarchie "
                "`IfcProject -> IfcSite -> IfcBuilding -> IfcBuildingStorey`, "
                "et `ifcopenshell.api.run('geometry.edit_object_placement', model, product=elem, matrix=...)`."
            )
        if (
            "missing tessellatable Body geometry" in joined
            or "missing required Pset" in joined
            or "missing required properties" in joined
            or "GFA mismatch" in joined
            or "storey_elevs" in joined
            or "building footprint overlap" in joined
            or "road_clear_of_buildings" in joined
            or "aspect violation" in joined
            or "min_area_m2 violation" in joined
            or "outside site parcel" in joined
            or "exclusion_zone violation" in joined
            or "road_frontage_connected" in joined
            or "networks_schema violation" in joined
        ):
            hint += (
                " Indice contrat IFC : inspecte docs/ifc_contract.md et docs/example.ifc ; "
                "assigne la géométrie Body directement sur chaque IfcBuilding via "
                "geometry.assign_representation(model, product=bldg, representation=rep), "
                "les Psets de site sur IfcSite, et vérifie la séparation 2D des bâtiments "
                "et des routes (shapely) avant d'écrire submission/model.ifc."
            )
        if (
            "template_parity violation" in joined
            or "provenance violation" in joined
            or "provenance coverage" in joined
            or "placeholder or empty PDF" in joined
            or "placeholder markdown" in joined
            or "placeholder/TBD cell value" in joined
        ):
            hint += (
                " Indice livrables submission.zip : (1) copie les fichiers de templates/ "
                "comme base (ne recrée jamais les .xlsx/.dxf à partir de zéro), (2) lis tous "
                "les documents actifs de project/ (hors 90_archive/ et SUPERSEDED) et cite "
                "leurs vrais identifiants dans constraint_register.xlsx, et (3) génère un "
                "vrai calculations.pdf multi-sections (>= 2 Ko) et un design_basis.md complet."
            )
        return (
            "[HOOK_AUDIT] ⚠️ Problèmes détectés sur les livrables générés : "
            + joined
            + ". Corrige immédiatement avant de poursuivre."
            + hint
        )

    def _pre_finish_deliverable_hook() -> Optional[Dict[str, str]]:
        """
        @definition : Bloque la clôture si les livrables créés sont absents ou invalides.
        @args/params : Aucun.
        @return : Optional[Dict[str, str]] - descriptif du blocage deliverable_gate ou None.
        """
        audit = packager.validate_deliverables()
        if audit["all_valid"]:
            return None
        combined_errs = audit.get("ifc_errors", []) + audit.get("zip_errors", [])
        err_msg = "; ".join(combined_errs)
        reason_msg = (
            f"Gate livrable rejetée : {err_msg}"
            if err_msg
            else "Aucun livrable non vide détecté."
        )
        return {
            "action": "deliverable_gate",
            "reason": reason_msg,
            "prompt": (
                f"[BLOCAGE LIVRABLES] {reason_msg} "
                "NE RÉPONDS PAS en texte seul : appelle immédiatement un outil "
                "(write_file ou execute_python_code) pour corriger et ré-exécuter "
                "le livrable avant de conclure."
            ),
        }

    def _pre_finish_safety_hook() -> Optional[Dict[str, str]]:
        """
        @definition : Bloque la clôture si .ple_scratch/gate_report.json signale G = 0.
        @args/params : Aucun.
        @return : Optional[Dict[str, str]] - descriptif du blocage safety_gate ou None.
        """
        gate_report = scratch_dir / "gate_report.json"
        if not gate_report.exists():
            return None
        gate = verifier.verify_hard_constraints()
        if gate["passed"]:
            return None
        return {
            "action": "safety_gate",
            "reason": str(gate["reason"]),
            "prompt": (
                f"[BLOCAGE SÉCURITÉ G=0] {gate['reason']} "
                "Corrige avant de conclure."
            ),
        }

    registry.register_post_tool(_post_tool_deliverable_audit)
    registry.register_pre_finish(_pre_finish_deliverable_hook)
    registry.register_pre_finish(_pre_finish_safety_hook)
    return registry
