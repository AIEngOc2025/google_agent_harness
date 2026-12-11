import json
from pathlib import Path
from typing import Any

# Marqueurs de contraintes obsolètes à ignorer
OBSOLETE_CONSTRAINT_MARKERS = ("CANCELLED", "SUPERSEDED")
MAX_ATTEMPTS_HISTORY = 10


class WorkingMemory:
    """
    @definition : Mémoire de travail intra-tâche isolée par workspace.
    @args/params : workspace (Path | str) - répertoire de travail de la tâche.
    @return : Instance WorkingMemory gérant l'état structuré de la session.
    """

    def __init__(self, workspace: Path | str) -> None:
        """
        @definition : Initialise le chemin de persistance et l'état en mémoire.
        @args/params : workspace (Path | str) - racine du workspace isolé.
        @return : None.
        """
        self.workspace = Path(workspace)
        self.memory_path = (
            self.workspace / ".ple_scratch" / "working_memory.json"
        )
        self.data: dict[str, Any] = {
            "inspected_files": [],
            "active_constraints": [],
            "extracted_facts": {},
            "attempts": [],
        }

    def load(self) -> None:
        """
        @definition : Charge l'état depuis working_memory.json s'il existe.
        @args/params : Aucun.
        @return : None.
        """
        if not self.memory_path.exists():
            return
        try:
            loaded = json.loads(self.memory_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                # Fusion prudente pour conserver les clés attendues
                for key in self.data:
                    if key in loaded:
                        self.data[key] = loaded[key]
        except (OSError, json.JSONDecodeError):
            # En cas de fichier corrompu, on repart d'un état sain
            pass

    def save(self) -> None:
        """
        @definition : Sauvegarde l'état courant dans working_memory.json.
        @args/params : Aucun.
        @return : None.
        """
        self.memory_path.parent.mkdir(parents=True, exist_ok=True)
        self.memory_path.write_text(
            json.dumps(self.data, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def record_file(self, file_path: str) -> None:
        """
        @definition : Enregistre un fichier inspecté sans doublon.
        @args/params : file_path (str) - chemin relatif ou absolu du fichier.
        @return : None.
        """
        if file_path and file_path not in self.data["inspected_files"]:
            self.data["inspected_files"].append(file_path)

    def add_constraint(self, constraint: str) -> bool:
        """
        @definition : Ajoute une contrainte active en filtrant les distracteurs.
        @args/params : constraint (str) - texte de la contrainte extraite.
        @return : bool - True si ajoutée, False si ignorée ou déjà présente.
        """
        cleaned = constraint.strip()
        if not cleaned:
            return False
        upper_text = cleaned.upper()
        # Purge automatique des clauses annulées ou remplacées
        if any(marker in upper_text for marker in OBSOLETE_CONSTRAINT_MARKERS):
            return False
        if cleaned not in self.data["active_constraints"]:
            self.data["active_constraints"].append(cleaned)
            return True
        return False

    def set_fact(self, key: str, value: Any) -> None:
        """
        @definition : Stocke un fait ou paramètre extrait durant la session.
        @args/params : key (str), value (Any) - clé et valeur du fait.
        @return : None.
        """
        if key:
            self.data["extracted_facts"][key] = value

    def record_attempt(
        self,
        step: int,
        action: str,
        status: str,
        summary: str,
    ) -> None:
        """
        @definition : Journalise un essai de résolution ou un rejet de garde local.
        @args/params : step (int), action (str), status (str), summary (str).
        @return : None.
        """
        entry = {
            "step": step,
            "action": action,
            "status": status,
            "summary": summary[:300],
        }
        self.data["attempts"].append(entry)
        # Plafonnement pour garder un contexte compact
        if len(self.data["attempts"]) > MAX_ATTEMPTS_HISTORY:
            self.data["attempts"] = self.data["attempts"][
                -MAX_ATTEMPTS_HISTORY:
            ]

    def to_prompt_summary(self) -> str:
        """
        @definition : Formate un résumé compact pour injection dans le prompt.
        @args/params : Aucun.
        @return : str - bloc texte structuré prêt pour le contexte modèle.
        """
        lines = ["[WORKING_MEMORY — ÉTAT INTRA-TÂCHE]"]
        files = self.data["inspected_files"]
        if files:
            lines.append(f"- Fichiers inspectés ({len(files)}) : {', '.join(files[-15:])}")
        constraints = self.data["active_constraints"]
        if constraints:
            lines.append(f"- Contraintes actives ({len(constraints)}) :")
            for item in constraints[:15]:
                lines.append(f"  * {item}")
        facts = self.data["extracted_facts"]
        if facts:
            lines.append("- Faits extraits :")
            for k, v in list(facts.items())[:15]:
                lines.append(f"  * {k}: {v}")
        attempts = self.data["attempts"]
        if attempts:
            lines.append("- Derniers essais / gardes locaux :")
            for att in attempts[-5:]:
                lines.append(
                    f"  * [tour {att['step']}] {att['action']} -> "
                    f"{att['status']}: {att['summary']}"
                )
        return "\n".join(lines)
