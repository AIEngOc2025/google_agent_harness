"""Couches d'infrastructure du harnais hybride PLE (synchronisées avec harness.py)."""

import csv
import json
import math
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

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
    def _check_xlsx_formulas(xlsx_path: Path) -> List[str]:
        """
        @definition : Vérifie l'absence d'erreurs Excel et de NaN/Inf dans un classeur .xlsx.
        @args/params : xlsx_path (Path) - chemin vers le fichier .xlsx à inspecter.
        @return : List[str] - liste des erreurs détectées (vide si sain).
        """
        try:
            import openpyxl
        except ImportError:
            return []

        errors: List[str] = []
        try:
            wb = openpyxl.load_workbook(str(xlsx_path), data_only=False)
        except Exception as exc:
            return [f"{xlsx_path.name}: invalid xlsx ({exc})"]

        try:
            for sheet_name in wb.sheetnames:
                ws = wb[sheet_name]
                for row in ws.iter_rows(values_only=True):
                    for cell in row:
                        if isinstance(cell, str):
                            upper_val = cell.strip().upper()
                            if any(tok in upper_val for tok in EXCEL_ERROR_TOKENS):
                                errors.append(
                                    f"{xlsx_path.name}[{sheet_name}]: excel error {cell!r}"
                                )
                                break
                        elif isinstance(cell, float) and (
                            math.isnan(cell) or math.isinf(cell)
                        ):
                            errors.append(
                                f"{xlsx_path.name}[{sheet_name}]: non-finite value {cell}"
                            )
                            break
        finally:
            wb.close()
        return errors

    @staticmethod
    def _check_constraint_register(
        reg_path: Path, min_rows: int = 0
    ) -> List[str]:
        """
        @definition : Vérifie l'exhaustivité et l'absence de distracteurs dans un registre.
        @args/params : reg_path (Path), min_rows (int) - seuil minimal de lignes actives.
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
        else:
            return []

        # Ignorer la ligne d'en-tête pour compter les clauses actives
        data_rows = rows[1:] if len(rows) > 1 else []
        errors: List[str] = []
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
        return errors

    def _audit_zip_deliverable(self, zip_path: Path) -> List[str]:
        """
        @definition : Vérifie l'intégrité d'un livrable .zip, ses .xlsx et registres.
        @args/params : zip_path (Path) - chemin vers l'archive .zip.
        @return : List[str] - erreurs détectées dans l'archive.
        """
        if not zip_path.exists() or zip_path.stat().st_size == 0:
            return [f"{zip_path.name}: empty or missing zip"]
        errors: List[str] = []
        min_reg_rows = 20 if len(self.initial_files) >= 20 else 0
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
                        if not (lower_m.endswith(".xlsx") or lower_m.endswith(".csv")):
                            continue
                        extracted = Path(zf.extract(member, path=tmp_dir))
                        if lower_m.endswith(".xlsx"):
                            errors.extend(self._check_xlsx_formulas(extracted))
                        if "register" in Path(member).name.lower():
                            errors.extend(
                                self._check_constraint_register(
                                    extracted, min_rows=min_reg_rows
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
        if expected_files:
            status: Dict[str, Any] = {}
            all_valid = True
            for file_name in expected_files:
                target_path = self.output_dir / file_name
                exists = target_path.exists() and target_path.is_file()
                size = target_path.stat().st_size if exists else 0
                is_valid = exists and size > 0
                if is_valid and target_path.suffix.lower() == ".ifc":
                    err = self._check_ifc_buildings(target_path)
                    if err:
                        is_valid = False
                        ifc_errors.append(err)
                elif is_valid and target_path.suffix.lower() == ".zip":
                    z_errs = self._audit_zip_deliverable(target_path)
                    if z_errs:
                        is_valid = False
                        zip_errors.extend(z_errs)
                elif is_valid and target_path.suffix.lower() == ".xlsx":
                    x_errs = self._check_xlsx_formulas(target_path)
                    if x_errs:
                        is_valid = False
                        zip_errors.extend(x_errs)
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

        # Contrôle déterministe des IFC créés ou du livrable submission/model.ifc
        ifc_targets = [
            self.output_dir / rel
            for rel in created_files
            if rel.lower().endswith(".ifc")
        ]
        default_ifc = self.output_dir / "submission" / "model.ifc"
        if default_ifc.is_file() and default_ifc not in ifc_targets:
            ifc_targets.append(default_ifc)
        for ifc_file in ifc_targets:
            err = self._check_ifc_buildings(ifc_file)
            if err:
                ifc_errors.append(err)

        # Audit déterministe des archives .zip et classeurs .xlsx créés
        for rel in created_files:
            candidate = self.output_dir / rel
            lower_rel = rel.lower()
            if lower_rel.endswith(".zip"):
                zip_errors.extend(self._audit_zip_deliverable(candidate))
            elif lower_rel.endswith(".xlsx"):
                zip_errors.extend(self._check_xlsx_formulas(candidate))
                if "register" in candidate.name.lower():
                    min_rows = 20 if len(self.initial_files) >= 20 else 0
                    zip_errors.extend(
                        self._check_constraint_register(candidate, min_rows=min_rows)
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
