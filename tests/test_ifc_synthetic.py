"""Optional IFC geometry check on a fully synthetic solid."""

from pathlib import Path
from typing import List, Optional

import pytest

ifcopenshell = pytest.importorskip("ifcopenshell")
import ifcopenshell.geom
import ifcopenshell.validate


def test_synthetic_ifc_rectangle_extrusion() -> None:
    model = ifcopenshell.file(schema="IFC4")
    point2 = model.createIfcCartesianPoint((0.0, 0.0))
    point3 = model.createIfcCartesianPoint((0.0, 0.0, 0.0))
    position2 = model.createIfcAxis2Placement2D(point2, None)
    position3 = model.createIfcAxis2Placement3D(point3, None, None)
    direction = model.createIfcDirection((0.0, 0.0, 1.0))
    profile = model.createIfcRectangleProfileDef("AREA", None, position2, 3.0, 4.0)
    solid = model.createIfcExtrudedAreaSolid(profile, position3, direction, 2.0)

    logger = ifcopenshell.validate.json_logger()
    ifcopenshell.validate.validate(model, logger)
    assert not logger.statements
    shape = ifcopenshell.geom.create_shape(ifcopenshell.geom.settings(), solid)
    vertices = shape.verts
    assert vertices
    spans = [
        max(vertices[axis::3]) - min(vertices[axis::3]) for axis in range(3)
    ]
    assert spans == pytest.approx([3.0, 4.0, 2.0])


def test_deliverable_packager_requires_ifc_building(tmp_path) -> None:
    """
    @definition : Vérifie que DeliverablePackager rejette un IFC sans IfcBuilding.
    @args/params : tmp_path (Path) - répertoire temporaire pytest.
    @return : None.
    """
    from src.ple_hybrid_harness import DeliverablePackager

    sub_dir = tmp_path / "submission"
    sub_dir.mkdir(parents=True)
    ifc_path = sub_dir / "model.ifc"

    # Modèle IFC4 valide mais sans entité IfcBuilding
    model_no_bldg = ifcopenshell.file(schema="IFC4")
    model_no_bldg.createIfcProject("p1", Name="EmptySite")
    model_no_bldg.write(str(ifc_path))

    packager = DeliverablePackager(tmp_path)
    rejected = packager.validate_deliverables()
    assert rejected["all_valid"] is False
    assert rejected["ifc_errors"]

    # Ajout d'un IfcBuilding -> l'erreur no IfcBuilding disparaît
    model_no_bldg.createIfcBuilding("b1", Name="DH_P1")
    model_no_bldg.write(str(ifc_path))
    accepted = packager.validate_deliverables()
    assert not any("no IfcBuilding" in e for e in accepted["ifc_errors"])


def test_hard_constraint_gate_verifier_rejects_failed_physics_fields(
    tmp_path,
) -> None:
    """
    @definition : Vérifie que HardConstraintGateVerifier rejette les échecs physiques/objectifs.
    @args/params : tmp_path (Path) - répertoire temporaire pytest.
    @return : None.
    """
    import json
    from src.ple_hybrid_harness import HardConstraintGateVerifier

    verifier = HardConstraintGateVerifier(tmp_path)
    # Cas 1 : échec d'autonomie Phase 1 et contrainte listée
    (tmp_path / "gate_report.json").write_text(
        json.dumps(
            {
                "clash_count": 0,
                "schema_valid": True,
                "failed_constraints": ["noise_r1"],
                "all_hard_constraints_passed": False,
                "phase1_standalone_passed": False,
                "objective_within_budget": False,
            }
        ),
        encoding="utf-8",
    )
    rejected = verifier.verify_hard_constraints()
    assert rejected["passed"] is False
    assert "failed_constraints=['noise_r1']" in rejected["reason"]
    assert "phase1_standalone_passed=False" in rejected["reason"]
    assert "objective_within_budget=False" in rejected["reason"]

    # Cas 2 : toutes les vérifications passent
    (tmp_path / "gate_report.json").write_text(
        json.dumps(
            {
                "clash_count": 0,
                "schema_valid": True,
                "failed_constraints": [],
                "all_hard_constraints_passed": True,
                "phase1_standalone_passed": True,
                "objective_within_budget": True,
            }
        ),
        encoding="utf-8",
    )
    passed = verifier.verify_hard_constraints()
    assert passed["passed"] is True


def test_deliverable_packager_audits_zip_xlsx_and_register(tmp_path) -> None:
    """
    @definition : Vérifie l'audit des archives zip, erreurs Excel et registres incomplets.
    @args/params : tmp_path (Path) - répertoire temporaire pytest.
    @return : None.
    """
    import zipfile
    from src.ple_hybrid_harness import DeliverablePackager

    openpyxl = pytest.importorskip("openpyxl")

    out_dir = tmp_path / "output"
    out_dir.mkdir(parents=True)
    xlsx_path = tmp_path / "summary.xlsx"
    reg_path = tmp_path / "constraint_register.csv"

    # Cas 1 : erreur #REF! dans un classeur et registre < 20 lignes
    wb = openpyxl.Workbook()
    ws = wb.active
    ws["A1"] = "=SUM(B1:B2)"
    ws["A2"] = "#REF!"
    wb.save(xlsx_path)

    reg_path.write_text("id,doc,clause\nR01,SPEC_SUPERSEDED,1.1\n", encoding="utf-8")
    zip_path = out_dir / "submission.zip"
    with zipfile.ZipFile(zip_path, "w") as zf:
        zf.write(xlsx_path, arcname="summary.xlsx")
        zf.write(reg_path, arcname="constraint_register.csv")

    initial_files = {f"doc_{i}.pdf" for i in range(22)}
    packager = DeliverablePackager(tmp_path, initial_files=initial_files)
    bad = packager.validate_deliverables()
    assert bad["all_valid"] is False
    assert any("excel error" in e for e in bad["zip_errors"])
    assert any("obsolete/distractor" in e for e in bad["zip_errors"])
    assert any("only 1 active rows" in e for e in bad["zip_errors"])

    # Cas 2 : classeur sain et registre complet (22 clauses actives)
    ws["A2"] = 42.5
    wb.save(xlsx_path)
    rows = ["id,doc,clause"] + [f"R{i:02d},RFP_AMD2,{i}.1" for i in range(1, 23)]
    reg_path.write_text("\n".join(rows) + "\n", encoding="utf-8")
    with zipfile.ZipFile(zip_path, "w") as zf:
        zf.write(xlsx_path, arcname="summary.xlsx")
        zf.write(reg_path, arcname="constraint_register.csv")

    good = packager.validate_deliverables()
    assert good["all_valid"] is True
    assert good["zip_errors"] == []


def test_xlsx_requires_live_formulas_when_template_exists(tmp_path) -> None:
    """
    @definition : Exige au moins une formule (=...) dans un .xlsx si un template existe.
    @args/params : tmp_path (Path) - répertoire temporaire pytest.
    @return : None.
    """
    from src.ple_hybrid_harness import DeliverablePackager

    openpyxl = pytest.importorskip("openpyxl")

    out_dir = tmp_path / "output"
    out_dir.mkdir(parents=True)
    xlsx_path = out_dir / "cost_model.xlsx"

    # Classeur codé en dur sans formule malgré la présence d'un template initial
    wb = openpyxl.Workbook()
    ws = wb.active
    ws["A1"] = "Total"
    ws["B1"] = 1234.56
    wb.save(xlsx_path)

    packager = DeliverablePackager(tmp_path, initial_files={"01_templates/template.xlsx"})
    bad = packager.validate_deliverables()
    assert bad["all_valid"] is False
    assert any("no live Excel formulas (=...) found" in e for e in bad["zip_errors"])

    # Ajout d'une formule Excel vivante
    ws["B2"] = "=SUM(B1:B1)"
    wb.save(xlsx_path)
    good = packager.validate_deliverables()
    assert good["all_valid"] is True
    assert good["zip_errors"] == []


def test_constraint_register_json_and_xlsx_sheet_audit(tmp_path) -> None:
    """
    @definition : Vérifie l'audit des registres .json et des onglets *register* en .xlsx.
    @args/params : tmp_path (Path) - répertoire temporaire pytest.
    @return : None.
    """
    import json
    import zipfile
    from src.ple_hybrid_harness import DeliverablePackager

    openpyxl = pytest.importorskip("openpyxl")

    out_dir = tmp_path / "output"
    out_dir.mkdir(parents=True)
    reg_json = tmp_path / "constraint_register.json"
    xlsx_path = tmp_path / "study_workbook.xlsx"
    zip_path = out_dir / "submission.zip"

    # Cas 1 : registre JSON incomplet + onglet Constraint_Register incomplet
    reg_json.write_text(
        json.dumps({"constraints": [{"id": "R01", "doc": "RFP"}]}),
        encoding="utf-8",
    )
    wb = openpyxl.Workbook()
    ws_calc = wb.active
    ws_calc.title = "Summary"
    ws_calc["A1"] = "=1+1"
    ws_reg = wb.create_sheet("Constraint_Register")
    ws_reg.append(["id", "doc", "clause"])
    ws_reg.append(["R01", "RFP", "1.1"])
    wb.save(xlsx_path)

    with zipfile.ZipFile(zip_path, "w") as zf:
        zf.write(reg_json, arcname="constraint_register.json")
        zf.write(xlsx_path, arcname="study_workbook.xlsx")

    initial_files = {f"doc_{i}.pdf" for i in range(22)} | {"template.xlsx"}
    packager = DeliverablePackager(tmp_path, initial_files=initial_files)
    bad = packager.validate_deliverables()
    assert bad["all_valid"] is False
    assert any("constraint_register.json: only 1 active rows" in e for e in bad["zip_errors"])
    assert any("study_workbook.xlsx[Constraint_Register]: only 1 active rows" in e for e in bad["zip_errors"])

    # Cas 2 : 22 clauses actives des deux côtés
    entries = [{"id": f"R{i:02d}", "doc": "RFP_AMD2"} for i in range(1, 23)]
    reg_json.write_text(json.dumps({"constraints": entries}), encoding="utf-8")
    for i in range(2, 23):
        ws_reg.append([f"R{i:02d}", "RFP_AMD2", f"{i}.1"])
    wb.save(xlsx_path)

    with zipfile.ZipFile(zip_path, "w") as zf:
        zf.write(reg_json, arcname="constraint_register.json")
        zf.write(xlsx_path, arcname="study_workbook.xlsx")

    good = packager.validate_deliverables()
    assert good["all_valid"] is True
    assert good["zip_errors"] == []


def test_harness_hooks_post_tool_and_pre_finish(tmp_path) -> None:
    """
    @definition : Vérifie le retour [HOOK_AUDIT] post_tool et les blocages pre_finish.
    @args/params : tmp_path (Path) - répertoire temporaire pytest.
    @return : None.
    """
    from src.ple_hybrid_harness import (
        DeliverablePackager,
        HardConstraintGateVerifier,
        build_default_hooks,
    )

    openpyxl = pytest.importorskip("openpyxl")

    scratch = tmp_path / ".ple_scratch"
    scratch.mkdir(parents=True)
    packager = DeliverablePackager(tmp_path, initial_files={"template.xlsx"})
    verifier = HardConstraintGateVerifier(scratch)
    hooks = build_default_hooks(packager, verifier, scratch)

    # Aucun livrable au départ -> post_tool silencieux, pre_finish bloque (deliverable_gate)
    assert hooks.run_post_tool("execute_python_code", {}, "ok", tmp_path) is None
    blockers = hooks.run_pre_finish()
    assert len(blockers) == 1
    assert blockers[0]["action"] == "deliverable_gate"

    # Écriture d'un classeur sans formule -> post_tool remonte [HOOK_AUDIT]
    out_xlsx = tmp_path / "output" / "estimate.xlsx"
    out_xlsx.parent.mkdir(parents=True)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws["A1"] = 100.0
    wb.save(out_xlsx)

    note = hooks.run_post_tool("execute_python_code", {}, "ok", tmp_path)
    assert note is not None
    assert "[HOOK_AUDIT]" in note
    assert "no live Excel formulas (=...) found" in note
    # Un outil de lecture seule ne déclenche pas le hook
    assert hooks.run_post_tool("read_workspace_file", {}, "ok", tmp_path) is None

    # Après correction avec formule vivante -> post_tool silencieux et pre_finish libre
    ws["A2"] = "=SUM(A1:A1)"
    wb.save(out_xlsx)
    assert hooks.run_post_tool("execute_python_code", {}, "ok", tmp_path) is None
    assert hooks.run_pre_finish() == []


def test_ifc_schema_express_validation_rejects_missing_attribute(tmp_path) -> None:
    """
    @definition : Vérifie que _check_ifc_buildings rejette les violations EXPRESS (attribut obligatoire manquant).
    @args/params : tmp_path (Path) - répertoire temporaire pytest.
    @return : None.
    """
    from src.ple_hybrid_harness import DeliverablePackager

    ifcopenshell = pytest.importorskip("ifcopenshell")
    pytest.importorskip("ifcopenshell.validate")

    ifc_path = tmp_path / "invalid_schema.ifc"
    model = ifcopenshell.file(schema="IFC4")
    # IfcBuilding sans GlobalId valide ($) -> violation EXPRESS "Attribute not optional"
    model.create_entity("IfcBuilding", Name="B1")
    model.write(str(ifc_path))

    err = DeliverablePackager._check_ifc_buildings(ifc_path)
    assert err is not None
    assert "schema/EXPRESS violations" in err


def test_deliverable_packager_rejects_unchanged_solution_stub(tmp_path) -> None:
    """
    @definition : Vérifie que DeliverablePackager rejette un stub output/solution.py non remplacé.
    @args/params : tmp_path (Path) - répertoire temporaire pytest.
    @return : None.
    """
    from src.ple_hybrid_harness import DeliverablePackager

    out_dir = tmp_path / "output"
    out_dir.mkdir(parents=True)
    sol_path = out_dir / "solution.py"
    sol_path.write_text("# stub\nraise NotImplementedError\n", encoding="utf-8")

    packager = DeliverablePackager(tmp_path, initial_files={"output/solution.py"})
    # Même si un autre fichier est créé, le stub inchangé doit être rejeté
    (out_dir / "notes.txt").write_text("created", encoding="utf-8")
    bad = packager.validate_deliverables()
    assert bad["all_valid"] is False
    assert any("submission stub was never replaced" in e for e in bad["zip_errors"])

    # Après réécriture de output/solution.py, la vérification passe
    sol_path.write_text("print('generated')\n", encoding="utf-8")
    good = packager.validate_deliverables()
    assert good["all_valid"] is True
    assert good["zip_errors"] == []


def test_ifc_mep_segments_check_detects_missing_services(tmp_path) -> None:
    """
    @definition : Vérifie que _check_ifc_mep_segments rejette un IFC sans segment MEP.
    @args/params : tmp_path (Path) - répertoire temporaire pytest.
    @return : None.
    """
    from src.ple_hybrid_harness import DeliverablePackager

    ifcopenshell = pytest.importorskip("ifcopenshell")

    ifc_path = tmp_path / "mep.ifc"
    model = ifcopenshell.file(schema="IFC4")
    model.create_entity("IfcBuilding", GlobalId="1234567890123456789012", Name="Hall")
    model.write(str(ifc_path))

    err = DeliverablePackager._check_ifc_mep_segments(ifc_path)
    assert err is not None
    assert "no MEP service segments" in err

    # Ajout d'un segment MEP sans géométrie 3D -> doit signaler l'absence de Representation
    seg = model.create_entity(
        "IfcBuildingElementProxy",
        GlobalId="2234567890123456789012",
        Name="CHW_PIPE_MAIN",
        ObjectType="chw_pipe",
    )
    model.write(str(ifc_path))
    no_rep_err = DeliverablePackager._check_ifc_mep_segments(ifc_path)
    assert no_rep_err is not None
    assert "no 3D Representation" in no_rep_err

    # Ajout d'une Representation 3D en mètres -> doit passer
    rep = model.create_entity("IfcProductDefinitionShape", Representations=[])
    seg.Representation = rep
    model.write(str(ifc_path))
    assert DeliverablePackager._check_ifc_mep_segments(ifc_path) is None

    # Cas 1000x : unité MILLIMETRE avec coordonnées brutes passées en mm à add_slab_representation (> 500_000)
    import ifcopenshell.api

    m_mm = ifcopenshell.file(schema="IFC4")
    ifcopenshell.api.run("root.create_entity", m_mm, ifc_class="IfcProject", name="P")
    ifcopenshell.api.run("unit.assign_unit", m_mm, length={"is_metric": True, "raw": "MILLIMETRE"})
    ctx = ifcopenshell.api.run("context.add_context", m_mm, context_type="Model")
    body = ifcopenshell.api.run("context.add_context", m_mm, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=ctx)
    bad_seg = ifcopenshell.api.run("root.create_entity", m_mm, ifc_class="IfcPipeSegment", name="CHW_HUGE")
    # Passer 10000 en mode MILLIMETRE génère 10 000 000 mm (10 km)
    bad_rep = ifcopenshell.api.run(
        "geometry.add_slab_representation",
        m_mm,
        context=body,
        depth=200.0,
        polyline=[(0.0, 0.0), (10000.0, 0.0), (10000.0, 300.0), (0.0, 300.0)],
    )
    ifcopenshell.api.run("geometry.assign_representation", m_mm, product=bad_seg, representation=bad_rep)
    huge_path = tmp_path / "mep_huge.ifc"
    m_mm.write(str(huge_path))
    huge_err = DeliverablePackager._check_ifc_mep_segments(huge_path)
    assert huge_err is not None
    assert "oversized" in huge_err


def test_solution_script_cold_execution_catches_err_exec_and_validates_ifc(
    tmp_path,
) -> None:
    """
    @definition : Vérifie l'exécution isolée à froid de output/solution.py (ERR_EXEC + validation sys.argv[1]).
    @args/params : tmp_path (Path) - répertoire temporaire pytest.
    @return : None.
    """
    from src.ple_hybrid_harness import DeliverablePackager

    pytest.importorskip("ifcopenshell")

    out_dir = tmp_path / "output"
    out_dir.mkdir(parents=True)
    sol_path = out_dir / "solution.py"
    sol_path.write_text("# initial stub\n", encoding="utf-8")
    packager = DeliverablePackager(tmp_path, initial_files={"output/solution.py"})

    # Cas 1 : script contenant une erreur runtime (ex. LocalId=None sur createIfcPropertySet)
    sol_path.write_text(
        "import sys, ifcopenshell\n"
        "m = ifcopenshell.file(schema='IFC4')\n"
        "m.createIfcPropertySet(Name='Pset_DCM_Rack', LocalId=None)\n",
        encoding="utf-8",
    )
    bad = packager.validate_deliverables()
    assert bad["all_valid"] is False
    assert any("script exited 1" in e for e in bad["ifc_errors"])

    # Cas 2 : script valide utilisant ifcopenshell.api et écrivant vers sys.argv[1] sans créer d'autre fichier
    sol_path.write_text(
        "import sys, ifcopenshell, ifcopenshell.api\n"
        "out = sys.argv[1]\n"
        "m = ifcopenshell.file(schema='IFC4')\n"
        "proj = ifcopenshell.api.run('root.create_entity', m, ifc_class='IfcProject', name='P')\n"
        "ifcopenshell.api.run('unit.assign_unit', m, length={'is_metric': True, 'raw': 'MILLIMETRE'})\n"
        "site = ifcopenshell.api.run('root.create_entity', m, ifc_class='IfcSite', name='S')\n"
        "bldg = ifcopenshell.api.run('root.create_entity', m, ifc_class='IfcBuilding', name='B')\n"
        "st = ifcopenshell.api.run('root.create_entity', m, ifc_class='IfcBuildingStorey', name='L1')\n"
        "ifcopenshell.api.run('aggregate.assign_object', m, products=[site], relating_object=proj)\n"
        "ifcopenshell.api.run('aggregate.assign_object', m, products=[bldg], relating_object=site)\n"
        "ifcopenshell.api.run('aggregate.assign_object', m, products=[st], relating_object=bldg)\n"
        "ctx = ifcopenshell.api.run('context.add_context', m, context_type='Model')\n"
        "body = ifcopenshell.api.run('context.add_context', m, context_type='Model', context_identifier='Body', target_view='MODEL_VIEW', parent=ctx)\n"
        "seg = ifcopenshell.api.run('root.create_entity', m, ifc_class='IfcPipeSegment', name='chw_pipe_1')\n"
        "rep = ifcopenshell.api.run('geometry.add_slab_representation', m, context=body, depth=0.2, polyline=[(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)])\n"
        "ifcopenshell.api.run('geometry.assign_representation', m, product=seg, representation=rep)\n"
        "ifcopenshell.api.run('geometry.edit_object_placement', m, product=seg)\n"
        "ifcopenshell.api.run('spatial.assign_container', m, products=[seg], relating_structure=st)\n"
        "ps = ifcopenshell.api.run('pset.add_pset', m, product=seg, name='Pset_DCM_Service')\n"
        "ifcopenshell.api.run('pset.edit_pset', m, pset=ps, properties={'Service': 'chw_pipe'})\n"
        "m.write(out)\n",
        encoding="utf-8",
    )
    good = packager.validate_deliverables()
    assert good["ifc_errors"] == []
    assert good["zip_errors"] == []
    assert good["all_valid"] is True

    # Les brouillons test_*.ifc hors output/submission ne doivent pas bloquer un livrable sain
    (tmp_path / "test_minimal.ifc").write_text("ISO-10303-21;\nEND-ISO-10303-21;\n", encoding="utf-8")
    still_good = packager.validate_deliverables()
    assert still_good["ifc_errors"] == []
    assert still_good["all_valid"] is True


def _build_mep_test_ifc(
    ifc_path: Path, segments: List[tuple]
) -> None:
    """
    @definition : Construit un IFC4 minimal contenant des segments MEP positionnés (boîtes en mètres).
    @args/params : ifc_path (Path), segments (List[tuple]) de (ifc_class, name, service, cx_m, cy_m, z_m, lx_m, ly_m, depth_m).
    @return : None.
    """
    import ifcopenshell
    import ifcopenshell.api
    import numpy as np

    model = ifcopenshell.file(schema="IFC4")
    proj = ifcopenshell.api.run("root.create_entity", model, ifc_class="IfcProject", name="P")
    ifcopenshell.api.run("unit.assign_unit", model, length={"is_metric": True, "raw": "MILLIMETRE"})
    site = ifcopenshell.api.run("root.create_entity", model, ifc_class="IfcSite", name="S")
    bldg = ifcopenshell.api.run("root.create_entity", model, ifc_class="IfcBuilding", name="B")
    storey = ifcopenshell.api.run("root.create_entity", model, ifc_class="IfcBuildingStorey", name="L1")
    ifcopenshell.api.run("aggregate.assign_object", model, products=[site], relating_object=proj)
    ifcopenshell.api.run("aggregate.assign_object", model, products=[bldg], relating_object=site)
    ifcopenshell.api.run("aggregate.assign_object", model, products=[storey], relating_object=bldg)

    ctx = ifcopenshell.api.run("context.add_context", model, context_type="Model")
    body = ifcopenshell.api.run(
        "context.add_context",
        model,
        context_type="Model",
        context_identifier="Body",
        target_view="MODEL_VIEW",
        parent=ctx,
    )

    for cls_name, seg_name, svc_name, cx_m, cy_m, z_m, lx_m, ly_m, depth_m in segments:
        ent = ifcopenshell.api.run("root.create_entity", model, ifc_class=cls_name, name=seg_name)
        hx, hy = lx_m / 2.0, ly_m / 2.0
        rep = ifcopenshell.api.run(
            "geometry.add_slab_representation",
            model,
            context=body,
            depth=depth_m,
            polyline=[(-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy)],
        )
        ifcopenshell.api.run("geometry.assign_representation", model, product=ent, representation=rep)
        mat = np.eye(4)
        mat[0, 3], mat[1, 3], mat[2, 3] = cx_m, cy_m, z_m
        ifcopenshell.api.run("geometry.edit_object_placement", model, product=ent, matrix=mat)
        ifcopenshell.api.run("spatial.assign_container", model, products=[ent], relating_structure=storey)
        pset = ifcopenshell.api.run("pset.add_pset", model, product=ent, name="Pset_DCM_Service")
        ifcopenshell.api.run("pset.edit_pset", model, pset=pset, properties={"Service": svc_name})

    model.write(str(ifc_path))


def test_mep_multi_service_connectivity_and_separation_gate(tmp_path: Path) -> None:
    """
    @definition : Vérifie l'audit multi-services MEP (>= 3 segments, graphe connexe par service, jeu >= 300 mm).
    @args/params : tmp_path (Path) - dossier temporaire pytest.
    @return : None.
    """
    from src.ple_hybrid_harness import DeliverablePackager

    pytest.importorskip("ifcopenshell")

    # 1. Rejeter un service sous-doté (cable_tray avec 1 segment alors que 3 services existent)
    too_few = tmp_path / "too_few.ifc"
    _build_mep_test_ifc(
        too_few,
        [
            ("IfcCableCarrierSegment", "tray_1", "cable_tray", 5.0, 3.0, 3.5, 10.0, 0.3, 0.1),
            ("IfcBuildingElementProxy", "bus_1", "busway", 5.0, 3.0, 3.0, 10.0, 0.2, 0.15),
            ("IfcBuildingElementProxy", "bus_2", "busway", 1.0, 5.0, 3.0, 0.2, 4.0, 0.15),
            ("IfcBuildingElementProxy", "bus_3", "busway", 9.0, 5.0, 3.0, 0.2, 4.0, 0.15),
            ("IfcPipeSegment", "chw_1", "chw_pipe", 5.0, 3.0, 2.6, 10.0, 0.15, 0.15),
            ("IfcPipeSegment", "chw_2", "chw_pipe", 1.0, 5.0, 2.6, 0.15, 4.0, 0.15),
            ("IfcPipeSegment", "chw_3", "chw_pipe", 9.0, 5.0, 2.6, 0.15, 4.0, 0.15),
        ],
    )
    err_few = DeliverablePackager._check_ifc_mep_segments(
        too_few, require_all_services=True, min_segments_per_service=3
    )
    assert err_few is not None and "only 1 segment" in err_few

    # 2. Rejeter un graphe non connexe (bus_3 isolé à +3 m du tronc)
    disconnected = tmp_path / "disconnected.ifc"
    _build_mep_test_ifc(
        disconnected,
        [
            ("IfcCableCarrierSegment", "tray_1", "cable_tray", 5.0, 3.0, 3.5, 10.0, 0.3, 0.1),
            ("IfcCableCarrierSegment", "tray_2", "cable_tray", 1.0, 5.0, 3.5, 0.3, 4.0, 0.1),
            ("IfcCableCarrierSegment", "tray_3", "cable_tray", 9.0, 5.0, 3.5, 0.3, 4.0, 0.1),
            ("IfcBuildingElementProxy", "bus_1", "busway", 5.0, 3.0, 3.0, 10.0, 0.2, 0.15),
            ("IfcBuildingElementProxy", "bus_2", "busway", 1.0, 5.0, 3.0, 0.2, 4.0, 0.15),
            ("IfcBuildingElementProxy", "bus_3_far", "busway", 9.0, 12.0, 3.0, 0.2, 2.0, 0.15),
            ("IfcPipeSegment", "chw_1", "chw_pipe", 5.0, 3.0, 2.6, 10.0, 0.15, 0.15),
            ("IfcPipeSegment", "chw_2", "chw_pipe", 1.0, 5.0, 2.6, 0.15, 4.0, 0.15),
            ("IfcPipeSegment", "chw_3", "chw_pipe", 9.0, 5.0, 2.6, 0.15, 4.0, 0.15),
        ],
    )
    err_disc = DeliverablePackager._check_ifc_mep_segments(
        disconnected, require_all_services=True, min_segments_per_service=3
    )
    assert err_disc is not None and "disconnected" in err_disc

    # 3. Rejeter une séparation tray <-> busway < 300 mm (bus Z=3.3..3.45, tray Z=3.5..3.6 => gap 50 mm)
    close_gap = tmp_path / "close_gap.ifc"
    _build_mep_test_ifc(
        close_gap,
        [
            ("IfcCableCarrierSegment", "tray_1", "cable_tray", 5.0, 3.0, 3.5, 10.0, 0.3, 0.1),
            ("IfcCableCarrierSegment", "tray_2", "cable_tray", 1.0, 5.0, 3.5, 0.3, 4.0, 0.1),
            ("IfcCableCarrierSegment", "tray_3", "cable_tray", 9.0, 5.0, 3.5, 0.3, 4.0, 0.1),
            ("IfcBuildingElementProxy", "bus_1", "busway", 5.0, 3.0, 3.3, 10.0, 0.2, 0.15),
            ("IfcBuildingElementProxy", "bus_2", "busway", 1.0, 5.0, 3.3, 0.2, 4.0, 0.15),
            ("IfcBuildingElementProxy", "bus_3", "busway", 9.0, 5.0, 3.3, 0.2, 4.0, 0.15),
            ("IfcPipeSegment", "chw_1", "chw_pipe", 5.0, 3.0, 2.6, 10.0, 0.15, 0.15),
            ("IfcPipeSegment", "chw_2", "chw_pipe", 1.0, 5.0, 2.6, 0.15, 4.0, 0.15),
            ("IfcPipeSegment", "chw_3", "chw_pipe", 9.0, 5.0, 2.6, 0.15, 4.0, 0.15),
        ],
    )
    err_gap = DeliverablePackager._check_ifc_mep_segments(
        close_gap, require_all_services=True, min_segments_per_service=3
    )
    assert err_gap is not None and "separation" in err_gap

    # 4. Accepter un réseau 3 services connexe avec jeu bord-à-bord >= 350 mm
    valid_mep = tmp_path / "valid_mep.ifc"
    _build_mep_test_ifc(
        valid_mep,
        [
            ("IfcCableCarrierSegment", "tray_1", "cable_tray", 5.0, 3.0, 3.6, 10.0, 0.3, 0.1),
            ("IfcCableCarrierSegment", "tray_2", "cable_tray", 1.0, 5.0, 3.6, 0.3, 4.0, 0.1),
            ("IfcCableCarrierSegment", "tray_3", "cable_tray", 9.0, 5.0, 3.6, 0.3, 4.0, 0.1),
            ("IfcBuildingElementProxy", "bus_1", "busway", 5.0, 3.0, 3.0, 10.0, 0.2, 0.15),
            ("IfcBuildingElementProxy", "bus_2", "busway", 1.0, 5.0, 3.0, 0.2, 4.0, 0.15),
            ("IfcBuildingElementProxy", "bus_3", "busway", 9.0, 5.0, 3.0, 0.2, 4.0, 0.15),
            ("IfcPipeSegment", "chw_1", "chw_pipe", 5.0, 3.0, 2.6, 10.0, 0.15, 0.15),
            ("IfcPipeSegment", "chw_2", "chw_pipe", 1.0, 5.0, 2.6, 0.15, 4.0, 0.15),
            ("IfcPipeSegment", "chw_3", "chw_pipe", 9.0, 5.0, 2.6, 0.15, 4.0, 0.15),
        ],
    )
    assert (
        DeliverablePackager._check_ifc_mep_segments(
            valid_mep, require_all_services=True, min_segments_per_service=3
        )
        is None
    )


def test_mep_aggregates_all_service_errors_and_reports_gap(tmp_path: Path) -> None:
    """
    @definition : Vérifie l'agrégation multi-services, le gap 3D minimal (dx, dy, dz) et la priorité busway.
    @args/params : tmp_path (Path) - dossier temporaire pytest.
    @return : None.
    """
    import ifcopenshell
    import ifcopenshell.api
    from src.ple_hybrid_harness import DeliverablePackager

    pytest.importorskip("ifcopenshell")

    # 1. Une entité IfcCableCarrierSegment nommée 'busway_main' doit être classée 'busway'
    m_cls = ifcopenshell.file(schema="IFC4")
    bus_seg = ifcopenshell.api.run(
        "root.create_entity", m_cls, ifc_class="IfcCableCarrierSegment", name="busway_main"
    )
    assert DeliverablePackager._classify_mep_service(bus_seg) == "busway"

    # 2. Agrégation des erreurs : busway manquant + tray déconnecté en Y + chw déconnecté en Z
    agg_ifc = tmp_path / "agg_mep.ifc"
    _build_mep_test_ifc(
        agg_ifc,
        [
            ("IfcCableCarrierSegment", "tray_1", "cable_tray", 5.0, 3.0, 3.6, 10.0, 0.3, 0.1),
            ("IfcCableCarrierSegment", "tray_2", "cable_tray", 1.0, 5.0, 3.6, 0.3, 4.0, 0.1),
            ("IfcCableCarrierSegment", "tray_3_far", "cable_tray", 9.0, 9.0, 3.6, 0.3, 2.0, 0.1),
            ("IfcPipeSegment", "chw_1", "chw_pipe", 5.0, 3.0, 2.6, 10.0, 0.15, 0.15),
            ("IfcPipeSegment", "chw_2", "chw_pipe", 1.0, 5.0, 2.6, 0.15, 4.0, 0.15),
            ("IfcPipeSegment", "chw_3_high", "chw_pipe", 9.0, 3.0, 3.25, 0.15, 0.15, 0.15),
        ],
    )
    err = DeliverablePackager._check_ifc_mep_segments(
        agg_ifc, require_all_services=True, min_segments_per_service=3
    )
    assert err is not None
    assert "missing MEP service segments for busway" in err
    assert "service 'cable_tray' has 2 disconnected" in err
    assert "closest gap=" in err and "dy=" in err
    assert "service 'chw_pipe' has 2 disconnected" in err
    assert "dz=500" in err

    # 3. _check_solution_script_execution doit exiger les 3 services dès que tray/busway + chw/pipe figurent dans solution.py
    sol_dir = tmp_path / "sol_ws"
    out_dir = sol_dir / "output"
    out_dir.mkdir(parents=True)
    sol_path = out_dir / "solution.py"
    sol_path.write_text("# stub\n", encoding="utf-8")
    packager = DeliverablePackager(sol_dir, initial_files={"output/solution.py"})
    sol_path.write_text(
        "import sys, ifcopenshell, ifcopenshell.api\n"
        "out = sys.argv[1]\n"
        "m = ifcopenshell.file(schema='IFC4')\n"
        "proj = ifcopenshell.api.run('root.create_entity', m, ifc_class='IfcProject', name='P')\n"
        "ifcopenshell.api.run('unit.assign_unit', m, length={'is_metric': True, 'raw': 'MILLIMETRE'})\n"
        "site = ifcopenshell.api.run('root.create_entity', m, ifc_class='IfcSite', name='S')\n"
        "bldg = ifcopenshell.api.run('root.create_entity', m, ifc_class='IfcBuilding', name='B')\n"
        "st = ifcopenshell.api.run('root.create_entity', m, ifc_class='IfcBuildingStorey', name='L1')\n"
        "ifcopenshell.api.run('aggregate.assign_object', m, products=[site], relating_object=proj)\n"
        "ifcopenshell.api.run('aggregate.assign_object', m, products=[bldg], relating_object=site)\n"
        "ifcopenshell.api.run('aggregate.assign_object', m, products=[st], relating_object=bldg)\n"
        "ctx = ifcopenshell.api.run('context.add_context', m, context_type='Model')\n"
        "body = ifcopenshell.api.run('context.add_context', m, context_type='Model', context_identifier='Body', target_view='MODEL_VIEW', parent=ctx)\n"
        "for cls_name, name, svc, z in [('IfcCableCarrierSegment', 'tray_1', 'cable_tray', 3.5), ('IfcPipeSegment', 'chw_1', 'chw_pipe', 2.6)]:\n"
        "    s = ifcopenshell.api.run('root.create_entity', m, ifc_class=cls_name, name=name)\n"
        "    rep = ifcopenshell.api.run('geometry.add_slab_representation', m, context=body, depth=0.1, polyline=[(0.0, 0.0), (1.0, 0.0), (1.0, 0.2), (0.0, 0.2)])\n"
        "    ifcopenshell.api.run('geometry.assign_representation', m, product=s, representation=rep)\n"
        "    ifcopenshell.api.run('geometry.edit_object_placement', m, product=s)\n"
        "    ifcopenshell.api.run('spatial.assign_container', m, products=[s], relating_structure=st)\n"
        "    ps = ifcopenshell.api.run('pset.add_pset', m, product=s, name='Pset_DCM_Service')\n"
        "    ifcopenshell.api.run('pset.edit_pset', m, pset=ps, properties={'Service': svc})\n"
        "m.write(out)\n",
        encoding="utf-8",
    )
    audit = packager.validate_deliverables()
    assert audit["all_valid"] is False
    assert any("missing MEP service segments for busway" in e for e in audit["ifc_errors"])


def test_mep_z_band_and_hard_clash_gates(tmp_path: Path) -> None:
    """
    @definition : Vérifie le garde-fou de bande Z [2600, 4300] mm et la détection locale de collisions dures.
    @args/params : tmp_path (Path) - dossier temporaire pytest.
    @return : None.
    """
    import ifcopenshell
    import ifcopenshell.api
    import numpy as np
    from src.ple_hybrid_harness import DeliverablePackager

    pytest.importorskip("ifcopenshell")

    def _add_obstacles(ifc_path: Path, obstacles: List[tuple]) -> None:
        model = ifcopenshell.open(str(ifc_path))
        storey = model.by_type("IfcBuildingStorey")[0]
        body = [
            c
            for c in model.by_type("IfcGeometricRepresentationSubContext")
            if getattr(c, "ContextIdentifier", None) == "Body"
        ][0]
        for obs_cls, obs_name, cx_m, cy_m, z_m, lx_m, ly_m, depth_m in obstacles:
            ent = ifcopenshell.api.run(
                "root.create_entity", model, ifc_class=obs_cls, name=obs_name
            )
            hx, hy = lx_m / 2.0, ly_m / 2.0
            rep = ifcopenshell.api.run(
                "geometry.add_slab_representation",
                model,
                context=body,
                depth=depth_m,
                polyline=[(-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy)],
            )
            ifcopenshell.api.run(
                "geometry.assign_representation", model, product=ent, representation=rep
            )
            mat = np.eye(4)
            mat[0, 3], mat[1, 3], mat[2, 3] = cx_m, cy_m, z_m
            ifcopenshell.api.run(
                "geometry.edit_object_placement", model, product=ent, matrix=mat
            )
            ifcopenshell.api.run(
                "spatial.assign_container", model, products=[ent], relating_structure=storey
            )
        model.write(str(ifc_path))

    # 1. Bande Z invalide sur les 3 services (tray 1.0 m, busway 5.0 m, chw -1.0 m)
    bad_z = tmp_path / "bad_z.ifc"
    _build_mep_test_ifc(
        bad_z,
        [
            ("IfcCableCarrierSegment", "tray_1", "cable_tray", 5.0, 3.0, 1.0, 10.0, 0.3, 0.1),
            ("IfcCableCarrierSegment", "tray_2", "cable_tray", 1.0, 5.0, 1.0, 0.3, 4.0, 0.1),
            ("IfcCableCarrierSegment", "tray_3", "cable_tray", 9.0, 5.0, 1.0, 0.3, 4.0, 0.1),
            ("IfcBuildingElementProxy", "bus_1", "busway", 5.0, 3.0, 5.0, 10.0, 0.2, 0.15),
            ("IfcBuildingElementProxy", "bus_2", "busway", 1.0, 5.0, 5.0, 0.2, 4.0, 0.15),
            ("IfcBuildingElementProxy", "bus_3", "busway", 9.0, 5.0, 5.0, 0.2, 4.0, 0.15),
            ("IfcPipeSegment", "chw_1", "chw_pipe", 5.0, 3.0, -1.0, 10.0, 0.15, 0.15),
            ("IfcPipeSegment", "chw_2", "chw_pipe", 1.0, 5.0, -1.0, 0.15, 4.0, 0.15),
            ("IfcPipeSegment", "chw_3", "chw_pipe", 9.0, 5.0, -1.0, 0.15, 4.0, 0.15),
        ],
    )
    err_z = DeliverablePackager._check_ifc_mep_segments(
        bad_z, require_all_services=True, min_segments_per_service=3
    )
    assert err_z is not None
    for svc in ("cable_tray", "busway", "chw_pipe"):
        assert f"service '{svc}' has 3 segment(s) outside overhead Z band" in err_z

    # 2. Collision dure entre deux services MEP distincts (cable_tray et chw_pipe à Z=3.5 m)
    cross_clash = tmp_path / "cross_clash.ifc"
    _build_mep_test_ifc(
        cross_clash,
        [
            ("IfcCableCarrierSegment", "tray_1", "cable_tray", 5.0, 3.0, 3.5, 10.0, 0.3, 0.1),
            ("IfcCableCarrierSegment", "tray_2", "cable_tray", 1.0, 5.0, 3.5, 0.3, 4.0, 0.1),
            ("IfcCableCarrierSegment", "tray_3", "cable_tray", 9.0, 5.0, 3.5, 0.3, 4.0, 0.1),
            ("IfcBuildingElementProxy", "bus_1", "busway", 5.0, 3.0, 3.0, 10.0, 0.2, 0.15),
            ("IfcBuildingElementProxy", "bus_2", "busway", 1.0, 5.0, 3.0, 0.2, 4.0, 0.15),
            ("IfcBuildingElementProxy", "bus_3", "busway", 9.0, 5.0, 3.0, 0.2, 4.0, 0.15),
            ("IfcPipeSegment", "chw_1", "chw_pipe", 5.0, 3.0, 3.5, 10.0, 0.15, 0.15),
            ("IfcPipeSegment", "chw_2", "chw_pipe", 1.0, 5.0, 3.5, 0.15, 4.0, 0.15),
            ("IfcPipeSegment", "chw_3", "chw_pipe", 9.0, 5.0, 3.5, 0.15, 4.0, 0.15),
        ],
    )
    err_cross = DeliverablePackager._check_ifc_mep_segments(
        cross_clash, require_all_services=True, min_segments_per_service=3
    )
    assert err_cross is not None
    assert "hard clash(es) between different MEP services" in err_cross

    # 3. Collision dure MEP vs poteau IfcColumn traversant le tronc
    col_clash = tmp_path / "col_clash.ifc"
    valid_segs = [
        ("IfcCableCarrierSegment", "tray_1", "cable_tray", 5.0, 3.0, 3.6, 10.0, 0.3, 0.1),
        ("IfcCableCarrierSegment", "tray_2", "cable_tray", 1.0, 5.0, 3.6, 0.3, 4.0, 0.1),
        ("IfcCableCarrierSegment", "tray_3", "cable_tray", 9.0, 5.0, 3.6, 0.3, 4.0, 0.1),
        ("IfcBuildingElementProxy", "bus_1", "busway", 5.0, 3.0, 3.0, 10.0, 0.2, 0.15),
        ("IfcBuildingElementProxy", "bus_2", "busway", 1.0, 5.0, 3.0, 0.2, 4.0, 0.15),
        ("IfcBuildingElementProxy", "bus_3", "busway", 9.0, 5.0, 3.0, 0.2, 4.0, 0.15),
        ("IfcPipeSegment", "chw_1", "chw_pipe", 5.0, 3.0, 2.6, 10.0, 0.15, 0.15),
        ("IfcPipeSegment", "chw_2", "chw_pipe", 1.0, 5.0, 2.6, 0.15, 4.0, 0.15),
        ("IfcPipeSegment", "chw_3", "chw_pipe", 9.0, 5.0, 2.6, 0.15, 4.0, 0.15),
    ]
    _build_mep_test_ifc(col_clash, valid_segs)
    _add_obstacles(col_clash, [("IfcColumn", "Col_A1", 5.0, 3.0, 0.0, 0.5, 0.5, 4.0)])
    err_col = DeliverablePackager._check_ifc_mep_segments(
        col_clash, require_all_services=True, min_segments_per_service=3
    )
    assert err_col is not None
    assert "hard clash(es) between MEP segments and structural/equipment obstacles" in err_col
    assert "Col_A1" in err_col

    # 4. Modèle propre avec poteau décalé et rack sous le réseau aérien => aucune erreur
    clean_ifc = tmp_path / "clean_mep.ifc"
    _build_mep_test_ifc(clean_ifc, valid_segs)
    _add_obstacles(
        clean_ifc,
        [
            ("IfcColumn", "Col_Clear", 5.0, 1.0, 0.0, 0.5, 0.5, 4.5),
            ("IfcFurniture", "Rack_A01", 5.0, 3.0, 0.0, 1.2, 1.2, 2.0),
        ],
    )
    assert (
        DeliverablePackager._check_ifc_mep_segments(
            clean_ifc, require_all_services=True, min_segments_per_service=3
        )
        is None
    )


def test_mep_min_segments_default_6_and_rack_coverage_gate(tmp_path: Path) -> None:
    """
    @definition : Vérifie le seuil par défaut de 6 segments/service et la couverture XY >= 80 % des racks.
    @args/params : tmp_path (Path) - dossier temporaire pytest.
    @return : None.
    """
    import ifcopenshell
    import ifcopenshell.api
    import numpy as np
    from src.ple_hybrid_harness import DeliverablePackager

    pytest.importorskip("ifcopenshell")

    def _service_tree(cls_name: str, prefix: str, svc: str, z_m: float, branch_ys: List[float]) -> List[tuple]:
        segs = [(cls_name, f"{prefix}_spine", svc, 1.0, 10.5, z_m, 0.2, 18.0, 0.1)]
        for idx, y_m in enumerate(branch_ys):
            segs.append((cls_name, f"{prefix}_b{idx}", svc, 5.0, y_m, z_m, 8.0, 0.2, 0.1))
        return segs

    def _add_racks(ifc_path: Path, ys_m: List[float]) -> None:
        model = ifcopenshell.open(str(ifc_path))
        storey = model.by_type("IfcBuildingStorey")[0]
        body = [
            c
            for c in model.by_type("IfcGeometricRepresentationSubContext")
            if getattr(c, "ContextIdentifier", None) == "Body"
        ][0]
        for idx, y_m in enumerate(ys_m):
            rack = ifcopenshell.api.run(
                "root.create_entity", model, ifc_class="IfcFurniture", name=f"Rack_{idx}"
            )
            rep = ifcopenshell.api.run(
                "geometry.add_slab_representation",
                model,
                context=body,
                depth=2.0,
                polyline=[(-0.6, -0.6), (0.6, -0.6), (0.6, 0.6), (-0.6, 0.6)],
            )
            ifcopenshell.api.run(
                "geometry.assign_representation", model, product=rack, representation=rep
            )
            mat = np.eye(4)
            mat[0, 3], mat[1, 3], mat[2, 3] = 5.0, y_m, 0.0
            ifcopenshell.api.run(
                "geometry.edit_object_placement", model, product=rack, matrix=mat
            )
            ifcopenshell.api.run(
                "spatial.assign_container", model, products=[rack], relating_structure=storey
            )
        model.write(str(ifc_path))

    # Cas 1 : défaut min_segments_per_service=6 rejette chw_pipe limité à 3 segments
    short_chw = tmp_path / "short_chw.ifc"
    segs_short = (
        _service_tree("IfcCableCarrierSegment", "tray", "cable_tray", 3.6, [3.0, 6.0, 9.0, 12.0, 15.0])
        + _service_tree("IfcBuildingElementProxy", "bus", "busway", 3.0, [3.0, 6.0, 9.0, 12.0, 15.0])
        + _service_tree("IfcPipeSegment", "chw", "chw_pipe", 2.6, [9.0, 12.0])
    )
    _build_mep_test_ifc(short_chw, segs_short)
    err_short = DeliverablePackager._check_ifc_mep_segments(short_chw, require_all_services=True)
    assert err_short is not None
    assert "service 'chw_pipe' has only 3 segment(s)" in err_short
    assert "minimum 6" in err_short

    # Cas 2 : 6 segments chw_pipe regroupés sur Y=9..12 m => couverture < 80 % des 6 racks rejetée
    low_cov = tmp_path / "low_cov.ifc"
    rack_ys = [3.0, 6.0, 9.0, 12.0, 15.0, 18.0]
    segs_low_cov = (
        _service_tree("IfcCableCarrierSegment", "tray", "cable_tray", 3.6, rack_ys)
        + _service_tree("IfcBuildingElementProxy", "bus", "busway", 3.0, rack_ys)
        + [
            ("IfcPipeSegment", "chw_spine", "chw_pipe", 9.0, 10.5, 2.6, 0.2, 4.0, 0.1),
            ("IfcPipeSegment", "chw_b0", "chw_pipe", 9.0, 9.0, 2.6, 2.0, 0.2, 0.1),
            ("IfcPipeSegment", "chw_b1", "chw_pipe", 9.0, 9.8, 2.6, 2.0, 0.2, 0.1),
            ("IfcPipeSegment", "chw_b2", "chw_pipe", 9.0, 10.5, 2.6, 2.0, 0.2, 0.1),
            ("IfcPipeSegment", "chw_b3", "chw_pipe", 9.0, 11.2, 2.6, 2.0, 0.2, 0.1),
            ("IfcPipeSegment", "chw_b4", "chw_pipe", 9.0, 12.0, 2.6, 2.0, 0.2, 0.1),
        ]
    )
    _build_mep_test_ifc(low_cov, segs_low_cov)
    _add_racks(low_cov, rack_ys)
    err_cov = DeliverablePackager._check_ifc_mep_segments(low_cov, require_all_services=True)
    assert err_cov is not None
    assert "service 'chw_pipe' covers only" in err_cov
    assert ">= 80% required" in err_cov

    # Cas 3 : 3 services à 7 segments couvrant 100 % des 6 racks sans collision => None
    full_ok = tmp_path / "full_ok.ifc"
    segs_full = (
        _service_tree("IfcCableCarrierSegment", "tray", "cable_tray", 3.6, rack_ys)
        + _service_tree("IfcBuildingElementProxy", "bus", "busway", 3.0, rack_ys)
        + _service_tree("IfcPipeSegment", "chw", "chw_pipe", 2.6, rack_ys)
    )
    _build_mep_test_ifc(full_ok, segs_full)
    _add_racks(full_ok, rack_ys)
    assert DeliverablePackager._check_ifc_mep_segments(full_ok, require_all_services=True) is None


def test_deliverable_packager_accepts_replaced_submission_model_ifc(
    tmp_path: Path,
) -> None:
    """
    @definition : Vérifie qu'un remplacement sur place de submission/model.ifc est reconnu comme livrable valide.
    @args/params : tmp_path (Path) - dossier temporaire pytest.
    @return : None.
    """
    import ifcopenshell
    import ifcopenshell.api
    from src.ple_hybrid_harness import DeliverablePackager

    pytest.importorskip("ifcopenshell")

    sub_dir = tmp_path / "submission"
    sub_dir.mkdir(parents=True)
    model_ifc = sub_dir / "model.ifc"
    # Stub initial vide/factice présent dès l'initialisation
    model_ifc.write_text("ISO-10303-21;\nEND-ISO-10303-21;\n", encoding="utf-8")
    packager = DeliverablePackager(tmp_path, initial_files={"submission/model.ifc"})

    # Remplacement sur place par un IFC4 minimal conforme contenant IfcBuilding
    model = ifcopenshell.file(schema="IFC4")
    proj = ifcopenshell.api.run("root.create_entity", model, ifc_class="IfcProject", name="P")
    site = ifcopenshell.api.run("root.create_entity", model, ifc_class="IfcSite", name="S")
    bldg = ifcopenshell.api.run("root.create_entity", model, ifc_class="IfcBuilding", name="B")
    ifcopenshell.api.run("aggregate.assign_object", model, products=[site], relating_object=proj)
    ifcopenshell.api.run("aggregate.assign_object", model, products=[bldg], relating_object=site)
    model.write(str(model_ifc))

    res = packager.validate_deliverables()
    assert res["ifc_errors"] == []
    assert res["zip_errors"] == []
    assert res["all_valid"] is True


def test_deliverable_packager_enforces_unit_parity_with_example_ifc(
    tmp_path: Path,
) -> None:
    """
    @definition : Vérifie le rejet d'un IFC dont l'unité de longueur diverge de docs/example.ifc.
    @args/params : tmp_path (Path) - dossier temporaire pytest.
    @return : None.
    """
    import ifcopenshell
    import ifcopenshell.api
    from src.ple_hybrid_harness import DeliverablePackager

    pytest.importorskip("ifcopenshell")

    def _write_ifc_with_unit(target: Path, raw_unit: str) -> None:
        model = ifcopenshell.file(schema="IFC4")
        proj = ifcopenshell.api.run("root.create_entity", model, ifc_class="IfcProject", name="P")
        ifcopenshell.api.run(
            "unit.assign_unit", model, length={"is_metric": True, "raw": raw_unit}
        )
        site = ifcopenshell.api.run("root.create_entity", model, ifc_class="IfcSite", name="S")
        bldg = ifcopenshell.api.run("root.create_entity", model, ifc_class="IfcBuilding", name="B")
        ifcopenshell.api.run("aggregate.assign_object", model, products=[site], relating_object=proj)
        ifcopenshell.api.run("aggregate.assign_object", model, products=[bldg], relating_object=site)
        model.write(str(target))

    docs_dir = tmp_path / "docs"
    docs_dir.mkdir(parents=True)
    _write_ifc_with_unit(docs_dir / "example.ifc", "METRE")

    sub_dir = tmp_path / "submission"
    sub_dir.mkdir(parents=True)
    model_ifc = sub_dir / "model.ifc"
    model_ifc.write_text("ISO-10303-21;\nEND-ISO-10303-21;\n", encoding="utf-8")
    packager = DeliverablePackager(
        tmp_path, initial_files={"docs/example.ifc", "submission/model.ifc"}
    )

    # Cas 1 : unité MILLIMETRE incohérente avec docs/example.ifc (METRE) => rejeté
    _write_ifc_with_unit(model_ifc, "MILLIMETRE")
    bad = packager.validate_deliverables()
    assert bad["all_valid"] is False
    assert any(
        "length unit mismatch (MILLIMETRE != expected METRE" in err
        for err in bad["ifc_errors"]
    )

    # Cas 2 : unité METRE alignée sur docs/example.ifc => accepté
    _write_ifc_with_unit(model_ifc, "METRE")
    good = packager.validate_deliverables()
    assert good["ifc_errors"] == []
    assert good["zip_errors"] == []
    assert good["all_valid"] is True


def test_hooks_enforce_example_ifc_body_geometry_and_site_pset(
    tmp_path: Path,
) -> None:
    """
    @definition : Vérifie que les hooks post_tool et pre_finish bloquent un IfcBuilding sans Body ou un Pset IfcSite manquant.
    @args/params : tmp_path (Path) - dossier temporaire pytest.
    @return : None.
    """
    import ifcopenshell
    import ifcopenshell.api
    import numpy as np
    from src.ple_hybrid_harness import (
        DeliverablePackager,
        HardConstraintGateVerifier,
        build_default_hooks,
    )

    pytest.importorskip("ifcopenshell")

    def _write_contract_ifc(
        target: Path, body_on_building: bool, include_site_pset: bool
    ) -> None:
        model = ifcopenshell.file(schema="IFC4")
        proj = ifcopenshell.api.run(
            "root.create_entity", model, ifc_class="IfcProject", name="P"
        )
        ifcopenshell.api.run(
            "unit.assign_unit", model, length={"is_metric": True, "raw": "METRE"}
        )
        site = ifcopenshell.api.run(
            "root.create_entity", model, ifc_class="IfcSite", name="S"
        )
        bldg = ifcopenshell.api.run(
            "root.create_entity", model, ifc_class="IfcBuilding", name="DH_P1"
        )
        storey = ifcopenshell.api.run(
            "root.create_entity", model, ifc_class="IfcBuildingStorey", name="L1"
        )
        ifcopenshell.api.run(
            "aggregate.assign_object", model, products=[site], relating_object=proj
        )
        ifcopenshell.api.run(
            "aggregate.assign_object", model, products=[bldg], relating_object=site
        )
        ifcopenshell.api.run(
            "aggregate.assign_object", model, products=[storey], relating_object=bldg
        )
        ctx = ifcopenshell.api.run("context.add_context", model, context_type="Model")
        body = ifcopenshell.api.run(
            "context.add_context",
            model,
            context_type="Model",
            context_identifier="Body",
            target_view="MODEL_VIEW",
            parent=ctx,
        )
        rep = ifcopenshell.api.run(
            "geometry.add_slab_representation",
            model,
            context=body,
            depth=6.0,
            polyline=[(0.0, 0.0), (10.0, 0.0), (10.0, 8.0), (0.0, 8.0)],
        )
        target_geom = bldg if body_on_building else storey
        ifcopenshell.api.run(
            "geometry.assign_representation",
            model,
            product=target_geom,
            representation=rep,
        )
        ifcopenshell.api.run(
            "geometry.edit_object_placement",
            model,
            product=target_geom,
            matrix=np.eye(4),
        )
        if include_site_pset:
            pset = ifcopenshell.api.run(
                "pset.add_pset", model, product=site, name="DCD_Networks"
            )
            ifcopenshell.api.run(
                "pset.edit_pset", model, pset=pset, properties={"roads": "[]"}
            )
        model.write(str(target))

    docs_dir = tmp_path / "docs"
    docs_dir.mkdir(parents=True)
    _write_contract_ifc(
        docs_dir / "example.ifc", body_on_building=True, include_site_pset=True
    )

    sub_dir = tmp_path / "submission"
    sub_dir.mkdir(parents=True)
    model_ifc = sub_dir / "model.ifc"
    model_ifc.write_text("ISO-10303-21;\nEND-ISO-10303-21;\n", encoding="utf-8")

    packager = DeliverablePackager(
        tmp_path, initial_files={"docs/example.ifc", "submission/model.ifc"}
    )
    verifier = HardConstraintGateVerifier(tmp_path / ".ple_scratch")
    hooks = build_default_hooks(packager, verifier, tmp_path / ".ple_scratch")

    # Cas 1 : Body sur IfcBuildingStorey uniquement + Pset DCD_Networks absent sur IfcSite
    _write_contract_ifc(model_ifc, body_on_building=False, include_site_pset=False)
    post_note = hooks.run_post_tool("execute_python_code", "{}", "ok", tmp_path)
    assert post_note is not None and "[HOOK_AUDIT]" in post_note
    assert "missing tessellatable Body geometry" in post_note
    assert "DCD_Networks" in post_note
    assert "docs/ifc_contract.md" in post_note

    blockers = hooks.run_pre_finish()
    assert len(blockers) == 1
    assert blockers[0]["action"] == "deliverable_gate"

    # Cas 2 : Body directement sur IfcBuilding + Pset DCD_Networks présent sur IfcSite => OK
    _write_contract_ifc(model_ifc, body_on_building=True, include_site_pset=True)
    assert hooks.run_post_tool("execute_python_code", "{}", "ok", tmp_path) is None
    assert hooks.run_pre_finish() == []


def test_hooks_enforce_building_pset_properties_and_site_keys(
    tmp_path: Path,
) -> None:
    """
    @definition : Vérifie que les hooks bloquent les clés manquantes sur IfcBuilding (DCD_Layout.*) et IfcSite (DCD_Networks.*).
    @args/params : tmp_path (Path) - dossier temporaire pytest.
    @return : None.
    """
    import ifcopenshell
    import ifcopenshell.api
    import numpy as np
    from src.ple_hybrid_harness import (
        DeliverablePackager,
        HardConstraintGateVerifier,
        build_default_hooks,
    )

    pytest.importorskip("ifcopenshell")

    def _write_full_ifc(
        target: Path, bldg_props: dict, site_props: dict
    ) -> None:
        model = ifcopenshell.file(schema="IFC4")
        proj = ifcopenshell.api.run(
            "root.create_entity", model, ifc_class="IfcProject", name="P"
        )
        ifcopenshell.api.run(
            "unit.assign_unit", model, length={"is_metric": True, "raw": "METRE"}
        )
        site = ifcopenshell.api.run(
            "root.create_entity", model, ifc_class="IfcSite", name="S"
        )
        bldg = ifcopenshell.api.run(
            "root.create_entity", model, ifc_class="IfcBuilding", name="DH_P1"
        )
        ifcopenshell.api.run(
            "aggregate.assign_object", model, products=[site], relating_object=proj
        )
        ifcopenshell.api.run(
            "aggregate.assign_object", model, products=[bldg], relating_object=site
        )
        ctx = ifcopenshell.api.run("context.add_context", model, context_type="Model")
        body = ifcopenshell.api.run(
            "context.add_context",
            model,
            context_type="Model",
            context_identifier="Body",
            target_view="MODEL_VIEW",
            parent=ctx,
        )
        rep = ifcopenshell.api.run(
            "geometry.add_slab_representation",
            model,
            context=body,
            depth=6.0,
            polyline=[(0.0, 0.0), (10.0, 0.0), (10.0, 8.0), (0.0, 8.0)],
        )
        ifcopenshell.api.run(
            "geometry.assign_representation", model, product=bldg, representation=rep
        )
        ifcopenshell.api.run(
            "geometry.edit_object_placement", model, product=bldg, matrix=np.eye(4)
        )
        ps_b = ifcopenshell.api.run(
            "pset.add_pset", model, product=bldg, name="DCD_Layout"
        )
        ifcopenshell.api.run("pset.edit_pset", model, pset=ps_b, properties=bldg_props)
        ps_s = ifcopenshell.api.run(
            "pset.add_pset", model, product=site, name="DCD_Networks"
        )
        ifcopenshell.api.run("pset.edit_pset", model, pset=ps_s, properties=site_props)
        model.write(str(target))

    docs_dir = tmp_path / "docs"
    docs_dir.mkdir(parents=True)
    _write_full_ifc(
        docs_dir / "example.ifc",
        bldg_props={"LayoutId": "DH_P1", "LayoutType": "data_hall", "Phase": "1"},
        site_props={"roads": "[]", "mv": "[]"},
    )

    sub_dir = tmp_path / "submission"
    sub_dir.mkdir(parents=True)
    model_ifc = sub_dir / "model.ifc"
    model_ifc.write_text("ISO-10303-21;\nEND-ISO-10303-21;\n", encoding="utf-8")

    packager = DeliverablePackager(
        tmp_path, initial_files={"docs/example.ifc", "submission/model.ifc"}
    )
    verifier = HardConstraintGateVerifier(tmp_path / ".ple_scratch")
    hooks = build_default_hooks(packager, verifier, tmp_path / ".ple_scratch")

    # Cas 1 : DCD_Layout.Phase absent sur DH_P1 et mv absent sur DCD_Networks
    _write_full_ifc(
        model_ifc,
        bldg_props={"LayoutId": "DH_P1", "LayoutType": "data_hall"},
        site_props={"roads": "[]"},
    )
    post_note = hooks.run_post_tool("execute_python_code", "{}", "ok", tmp_path)
    assert post_note is not None and "[HOOK_AUDIT]" in post_note
    assert "DCD_Layout.Phase" in post_note
    assert "mv" in post_note

    blockers = hooks.run_pre_finish()
    assert len(blockers) == 1
    assert blockers[0]["action"] == "deliverable_gate"

    # Cas 2 : toutes les propriétés présentes => OK
    _write_full_ifc(
        model_ifc,
        bldg_props={"LayoutId": "DH_P1", "LayoutType": "data_hall", "Phase": "1"},
        site_props={"roads": "[]", "mv": "[]"},
    )
    assert hooks.run_post_tool("execute_python_code", "{}", "ok", tmp_path) is None
    assert hooks.run_pre_finish() == []


def test_hooks_enforce_building_gfa_consistency(tmp_path: Path) -> None:
    """
    @definition : Vérifie que les hooks détectent un écart entre GfaM2 déclaré et (nb_IfcBuildingStorey * emprise).
    @args/params : tmp_path (Path) - dossier temporaire pytest.
    @return : None.
    """
    import ifcopenshell
    import ifcopenshell.api
    import numpy as np
    from src.ple_hybrid_harness import (
        DeliverablePackager,
        HardConstraintGateVerifier,
        build_default_hooks,
    )

    pytest.importorskip("ifcopenshell")

    def _write_gfa_ifc(target: Path, declared_gfa: float, n_storeys: int) -> None:
        model = ifcopenshell.file(schema="IFC4")
        proj = ifcopenshell.api.run(
            "root.create_entity", model, ifc_class="IfcProject", name="P"
        )
        ifcopenshell.api.run(
            "unit.assign_unit", model, length={"is_metric": True, "raw": "METRE"}
        )
        site = ifcopenshell.api.run(
            "root.create_entity", model, ifc_class="IfcSite", name="S"
        )
        bldg = ifcopenshell.api.run(
            "root.create_entity", model, ifc_class="IfcBuilding", name="DH1"
        )
        ifcopenshell.api.run(
            "aggregate.assign_object", model, products=[site], relating_object=proj
        )
        ifcopenshell.api.run(
            "aggregate.assign_object", model, products=[bldg], relating_object=site
        )
        storeys = [
            ifcopenshell.api.run(
                "root.create_entity",
                model,
                ifc_class="IfcBuildingStorey",
                name=f"L{idx + 1}",
            )
            for idx in range(n_storeys)
        ]
        # Élévations distinctes réparties dans [0.0, 6.0) pour satisfaire Check D2
        for idx, st in enumerate(storeys):
            st.Elevation = idx * (6.0 / max(1, n_storeys))
        ifcopenshell.api.run(
            "aggregate.assign_object", model, products=storeys, relating_object=bldg
        )
        ctx = ifcopenshell.api.run("context.add_context", model, context_type="Model")
        body = ifcopenshell.api.run(
            "context.add_context",
            model,
            context_type="Model",
            context_identifier="Body",
            target_view="MODEL_VIEW",
            parent=ctx,
        )
        # Emprise exacte : 100.0 x 45.5 m = 4550.0 m2
        rep = ifcopenshell.api.run(
            "geometry.add_slab_representation",
            model,
            context=body,
            depth=6.0,
            polyline=[(0.0, 0.0), (100.0, 0.0), (100.0, 45.5), (0.0, 45.5)],
        )
        ifcopenshell.api.run(
            "geometry.assign_representation", model, product=bldg, representation=rep
        )
        ifcopenshell.api.run(
            "geometry.edit_object_placement", model, product=bldg, matrix=np.eye(4)
        )
        ps_b = ifcopenshell.api.run(
            "pset.add_pset", model, product=bldg, name="DCD_Layout"
        )
        ifcopenshell.api.run(
            "pset.edit_pset",
            model,
            pset=ps_b,
            properties={"GfaM2": declared_gfa},
        )
        model.write(str(target))

    docs_dir = tmp_path / "docs"
    docs_dir.mkdir(parents=True)
    _write_gfa_ifc(docs_dir / "example.ifc", declared_gfa=4550.0, n_storeys=1)

    sub_dir = tmp_path / "submission"
    sub_dir.mkdir(parents=True)
    model_ifc = sub_dir / "model.ifc"
    model_ifc.write_text("ISO-10303-21;\nEND-ISO-10303-21;\n", encoding="utf-8")

    packager = DeliverablePackager(
        tmp_path, initial_files={"docs/example.ifc", "submission/model.ifc"}
    )
    verifier = HardConstraintGateVerifier(tmp_path / ".ple_scratch")
    hooks = build_default_hooks(packager, verifier, tmp_path / ".ple_scratch")

    # Cas 1 : 9100 m2 déclarés avec seulement 1 étage de 4550 m2 => bloqué
    _write_gfa_ifc(model_ifc, declared_gfa=9100.0, n_storeys=1)
    post_note = hooks.run_post_tool("execute_python_code", "{}", "ok", tmp_path)
    assert post_note is not None and "[HOOK_AUDIT]" in post_note
    assert "GFA mismatch" in post_note
    assert "9100.0" in post_note and "4550.0" in post_note
    blockers = hooks.run_pre_finish()
    assert len(blockers) == 1 and blockers[0]["action"] == "deliverable_gate"

    # Cas 2 : 9100 m2 déclarés avec 2 étages (2 x 4550 m2) => OK
    _write_gfa_ifc(model_ifc, declared_gfa=9100.0, n_storeys=2)
    assert hooks.run_post_tool("execute_python_code", "{}", "ok", tmp_path) is None
    assert hooks.run_pre_finish() == []


def test_hooks_enforce_building_no_overlap_and_road_clearance(
    tmp_path: Path,
) -> None:
    """
    @definition : Vérifie les contrôles 2D no_overlap et road_clear_of_buildings dans les hooks post_tool/pre_finish.
    @args/params : tmp_path (Path) - dossier temporaire pytest.
    @return : None.
    """
    import json
    import ifcopenshell
    import ifcopenshell.api
    import numpy as np
    from src.ple_hybrid_harness import (
        DeliverablePackager,
        HardConstraintGateVerifier,
        build_default_hooks,
    )

    pytest.importorskip("ifcopenshell")
    pytest.importorskip("shapely")

    def _write_site_ifc(
        target: Path, buildings: List[tuple], roads_payload: list
    ) -> None:
        model = ifcopenshell.file(schema="IFC4")
        proj = ifcopenshell.api.run(
            "root.create_entity", model, ifc_class="IfcProject", name="P"
        )
        ifcopenshell.api.run(
            "unit.assign_unit", model, length={"is_metric": True, "raw": "METRE"}
        )
        site = ifcopenshell.api.run(
            "root.create_entity", model, ifc_class="IfcSite", name="S"
        )
        ifcopenshell.api.run(
            "aggregate.assign_object", model, products=[site], relating_object=proj
        )
        ctx = ifcopenshell.api.run("context.add_context", model, context_type="Model")
        body = ifcopenshell.api.run(
            "context.add_context",
            model,
            context_type="Model",
            context_identifier="Body",
            target_view="MODEL_VIEW",
            parent=ctx,
        )
        for bname, x0, y0, w, d in buildings:
            bldg = ifcopenshell.api.run(
                "root.create_entity", model, ifc_class="IfcBuilding", name=bname
            )
            ifcopenshell.api.run(
                "aggregate.assign_object", model, products=[bldg], relating_object=site
            )
            rep = ifcopenshell.api.run(
                "geometry.add_slab_representation",
                model,
                context=body,
                depth=6.0,
                polyline=[(0.0, 0.0), (w, 0.0), (w, d), (0.0, d)],
            )
            ifcopenshell.api.run(
                "geometry.assign_representation", model, product=bldg, representation=rep
            )
            mat = np.eye(4)
            mat[0, 3], mat[1, 3] = x0, y0
            ifcopenshell.api.run(
                "geometry.edit_object_placement", model, product=bldg, matrix=mat
            )
        ps_s = ifcopenshell.api.run(
            "pset.add_pset", model, product=site, name="DCD_Networks"
        )
        ifcopenshell.api.run(
            "pset.edit_pset",
            model,
            pset=ps_s,
            properties={"roads": json.dumps(roads_payload)},
        )
        model.write(str(target))

    docs_dir = tmp_path / "docs"
    docs_dir.mkdir(parents=True)
    _write_site_ifc(
        docs_dir / "example.ifc",
        buildings=[("REF_B", 0.0, 0.0, 10.0, 10.0)],
        roads_payload=[{"id": "R0", "points": [[0.0, 20.0], [10.0, 20.0]]}],
    )

    sub_dir = tmp_path / "submission"
    sub_dir.mkdir(parents=True)
    model_ifc = sub_dir / "model.ifc"
    model_ifc.write_text("ISO-10303-21;\nEND-ISO-10303-21;\n", encoding="utf-8")

    packager = DeliverablePackager(
        tmp_path, initial_files={"docs/example.ifc", "submission/model.ifc"}
    )
    verifier = HardConstraintGateVerifier(tmp_path / ".ple_scratch")
    hooks = build_default_hooks(packager, verifier, tmp_path / ".ple_scratch")

    # Cas 1 : DH_P1 et RET se chevauchent + ROAD1 traverse SUB
    _write_site_ifc(
        model_ifc,
        buildings=[
            ("DH_P1", 0.0, 0.0, 40.0, 20.0),
            ("RET", 30.0, 5.0, 20.0, 20.0),
            ("SUB", 80.0, 0.0, 20.0, 20.0),
        ],
        roads_payload=[{"id": "ROAD1", "points": [[0.0, 10.0], [110.0, 10.0]]}],
    )
    post_note = hooks.run_post_tool("execute_python_code", "{}", "ok", tmp_path)
    assert post_note is not None and "[HOOK_AUDIT]" in post_note
    assert "building footprint overlap" in post_note
    assert "DH_P1 overlaps RET" in post_note
    assert "road_clear_of_buildings" in post_note
    assert "road 'ROAD1' crosses 'SUB'" in post_note
    blockers = hooks.run_pre_finish()
    assert len(blockers) == 1 and blockers[0]["action"] == "deliverable_gate"

    # Cas 2 : bâtiments séparés et route décalée à y=30 => OK
    _write_site_ifc(
        model_ifc,
        buildings=[
            ("DH_P1", 0.0, 0.0, 40.0, 20.0),
            ("RET", 50.0, 0.0, 20.0, 20.0),
            ("SUB", 80.0, 0.0, 20.0, 20.0),
        ],
        roads_payload=[{"id": "ROAD1", "points": [[0.0, 30.0], [110.0, 30.0]]}],
    )
    assert hooks.run_post_tool("execute_python_code", "{}", "ok", tmp_path) is None
    assert hooks.run_pre_finish() == []


def test_hooks_enforce_storey_elevations_inside_building_solid(tmp_path: Path) -> None:
    """
    @definition : Vérifie que les hooks détectent IfcBuildingStorey.Elevation hors de [zmin, zmax).
    @args/params : tmp_path (Path) - répertoire temporaire pytest.
    @return : None
    """
    ifcopenshell = pytest.importorskip("ifcopenshell")
    import ifcopenshell.api
    import numpy as np
    from src.ple_hybrid_harness import (
        DeliverablePackager,
        HardConstraintGateVerifier,
        build_default_hooks,
    )

    def _write_storey_ifc(target: Path, elevs: List[Optional[float]]) -> None:
        """
        @definition : Génère un IFC4 en mètres avec un bâtiment DH_P2 [0, 10] m et ses niveaux.
        @args/params : target (Path) - fichier IFC cible ; elevs (List[Optional[float]]) - élévations des niveaux.
        @return : None
        """
        model = ifcopenshell.file(schema="IFC4")
        proj = ifcopenshell.api.run(
            "root.create_entity", model, ifc_class="IfcProject", name="P"
        )
        ifcopenshell.api.run(
            "unit.assign_unit", model, length={"is_metric": True, "raw": "METRE"}
        )
        ctx = ifcopenshell.api.run("context.add_context", model, context_type="Model")
        body = ifcopenshell.api.run(
            "context.add_context",
            model,
            context_type="Model",
            context_identifier="Body",
            target_view="MODEL_VIEW",
            parent=ctx,
        )
        site = ifcopenshell.api.run(
            "root.create_entity", model, ifc_class="IfcSite", name="S"
        )
        ifcopenshell.api.run(
            "aggregate.assign_object", model, products=[site], relating_object=proj
        )
        bldg = ifcopenshell.api.run(
            "root.create_entity", model, ifc_class="IfcBuilding", name="DH_P2"
        )
        ifcopenshell.api.run(
            "aggregate.assign_object", model, products=[bldg], relating_object=site
        )
        rep = ifcopenshell.api.run(
            "geometry.add_profile_representation",
            model,
            context=body,
            profile=model.create_entity(
                "IfcRectangleProfileDef",
                ProfileType="AREA",
                XDim=20.0,
                YDim=10.0,
                Position=model.create_entity(
                    "IfcAxis2Placement2D",
                    Location=model.create_entity(
                        "IfcCartesianPoint", Coordinates=(10.0, 5.0)
                    ),
                ),
            ),
            depth=10.0,
        )
        ifcopenshell.api.run(
            "geometry.assign_representation", model, product=bldg, representation=rep
        )
        ifcopenshell.api.run(
            "geometry.edit_object_placement", model, product=bldg, matrix=np.eye(4)
        )
        # Création des niveaux rattachés au bâtiment DH_P2
        for idx, elev in enumerate(elevs):
            storey = ifcopenshell.api.run(
                "root.create_entity",
                model,
                ifc_class="IfcBuildingStorey",
                name=f"L{idx + 1}",
            )
            if elev is not None:
                storey.Elevation = float(elev)
            ifcopenshell.api.run(
                "aggregate.assign_object",
                model,
                products=[storey],
                relating_object=bldg,
            )
        model.write(str(target))

    docs_dir = tmp_path / "docs"
    docs_dir.mkdir(parents=True)
    _write_storey_ifc(docs_dir / "example.ifc", elevs=[0.0])

    sub_dir = tmp_path / "submission"
    sub_dir.mkdir(parents=True)
    model_ifc = sub_dir / "model.ifc"
    model_ifc.write_text("ISO-10303-21;\nEND-ISO-10303-21;\n", encoding="utf-8")

    packager = DeliverablePackager(
        tmp_path, initial_files={"docs/example.ifc", "submission/model.ifc"}
    )
    verifier = HardConstraintGateVerifier(tmp_path / ".ple_scratch")
    hooks = build_default_hooks(packager, verifier, tmp_path / ".ple_scratch")

    # Cas 1 : Elevation=10.0 atteint zmax=10.0 (hors de [zmin, zmax)) => rejeté
    _write_storey_ifc(model_ifc, elevs=[0.0, 10.0])
    post_note = hooks.run_post_tool("execute_python_code", "{}", "ok", tmp_path)
    assert post_note is not None and "[HOOK_AUDIT]" in post_note
    assert "storey_elevs" in post_note
    assert "DH_P2" in post_note
    blockers = hooks.run_pre_finish()
    assert len(blockers) == 1 and blockers[0]["action"] == "deliverable_gate"

    # Cas 1b : élévations dupliquées [0.0, 0.0] dans [0, 10) => rejeté
    _write_storey_ifc(model_ifc, elevs=[0.0, 0.0])
    post_note = hooks.run_post_tool("execute_python_code", "{}", "ok", tmp_path)
    assert post_note is not None and "[HOOK_AUDIT]" in post_note
    assert "storey_elevs" in post_note
    assert "duplicate storey elevations" in post_note
    assert "DH_P2" in post_note
    blockers = hooks.run_pre_finish()
    assert len(blockers) == 1 and blockers[0]["action"] == "deliverable_gate"

    # Cas 1c : élévations non renseignées [None, None] sur 2 niveaux => rejeté
    _write_storey_ifc(model_ifc, elevs=[None, None])
    post_note = hooks.run_post_tool("execute_python_code", "{}", "ok", tmp_path)
    assert post_note is not None and "[HOOK_AUDIT]" in post_note
    assert "storey_elevs" in post_note
    assert "duplicate storey elevations" in post_note
    assert "unset Elevation" in post_note
    assert "DH_P2" in post_note
    blockers = hooks.run_pre_finish()
    assert len(blockers) == 1 and blockers[0]["action"] == "deliverable_gate"

    # Cas 2 : Elevation=0.0 et 5.0 strictement dans [0, 10) => accepté
    _write_storey_ifc(model_ifc, elevs=[0.0, 5.0])
    assert hooks.run_post_tool("execute_python_code", "{}", "ok", tmp_path) is None
    assert hooks.run_pre_finish() == []


def test_hooks_enforce_dcd_networks_geom_and_program_aspect(tmp_path: Path) -> None:
    """
    @definition : Vérifie le parsing DCD_Networks.json (networks/geom filtré sur type='road') et les contrôles aspect_max/min_area_m2/parcel issus d'agent_view.json.
    @args/params : tmp_path (Path) - dossier temporaire pytest.
    @return : None.
    """
    import json
    import ifcopenshell
    import ifcopenshell.api
    import numpy as np
    from src.ple_hybrid_harness import (
        DeliverablePackager,
        HardConstraintGateVerifier,
        build_default_hooks,
    )

    pytest.importorskip("ifcopenshell")
    pytest.importorskip("shapely")

    def _write_contract_ifc(
        target: Path, dx: float, dy: float, networks_payload: dict
    ) -> None:
        """
        @definition : Génère un IFC4 avec DH_P1 (dx x dy) et DCD_Networks.json sur IfcSite.
        @args/params : target (Path) - fichier cible ; dx, dy (float) - dimensions en m ; networks_payload (dict) - payload JSON.
        @return : None.
        """
        model = ifcopenshell.file(schema="IFC4")
        proj = ifcopenshell.api.run(
            "root.create_entity", model, ifc_class="IfcProject", name="P"
        )
        ifcopenshell.api.run(
            "unit.assign_unit", model, length={"is_metric": True, "raw": "METRE"}
        )
        ctx = ifcopenshell.api.run("context.add_context", model, context_type="Model")
        body = ifcopenshell.api.run(
            "context.add_context",
            model,
            context_type="Model",
            context_identifier="Body",
            target_view="MODEL_VIEW",
            parent=ctx,
        )
        site = ifcopenshell.api.run(
            "root.create_entity", model, ifc_class="IfcSite", name="S"
        )
        ifcopenshell.api.run(
            "aggregate.assign_object", model, products=[site], relating_object=proj
        )
        bldg = ifcopenshell.api.run(
            "root.create_entity", model, ifc_class="IfcBuilding", name="DH_P1"
        )
        ifcopenshell.api.run(
            "aggregate.assign_object", model, products=[bldg], relating_object=site
        )
        rep = ifcopenshell.api.run(
            "geometry.add_slab_representation",
            model,
            context=body,
            depth=8.0,
            polyline=[(10.0, 10.0), (10.0 + dx, 10.0), (10.0 + dx, 10.0 + dy), (10.0, 10.0 + dy)],
        )
        ifcopenshell.api.run(
            "geometry.assign_representation", model, product=bldg, representation=rep
        )
        ifcopenshell.api.run(
            "geometry.edit_object_placement", model, product=bldg, matrix=np.eye(4)
        )
        ps_s = ifcopenshell.api.run(
            "pset.add_pset", model, product=site, name="DCD_Networks"
        )
        ifcopenshell.api.run(
            "pset.edit_pset",
            model,
            pset=ps_s,
            properties={"json": json.dumps(networks_payload)},
        )
        model.write(str(target))

    # Création d'agent_view.json avec parcelle et aspect_max=2.5
    agent_view = {
        "site": {"parcel": [[0, 0], [320, 0], [320, 280], [0, 280]]},
        "program": [{"id": "DH_P1", "min_area_m2": 4500, "aspect_max": 2.5}],
    }
    (tmp_path / "agent_view.json").write_text(
        json.dumps(agent_view), encoding="utf-8"
    )

    docs_dir = tmp_path / "docs"
    docs_dir.mkdir(parents=True)
    _write_contract_ifc(
        docs_dir / "example.ifc",
        dx=50.0,
        dy=50.0,
        networks_payload={
            "networks": [
                {"id": "EX_road", "type": "road", "width_m": 6.0, "geom": [[0.0, 90.0], [100.0, 90.0]]}
            ]
        },
    )

    sub_dir = tmp_path / "submission"
    sub_dir.mkdir(parents=True)
    model_ifc = sub_dir / "model.ifc"
    model_ifc.write_text("ISO-10303-21;\nEND-ISO-10303-21;\n", encoding="utf-8")

    packager = DeliverablePackager(
        tmp_path, initial_files={"docs/example.ifc", "submission/model.ifc"}
    )
    verifier = HardConstraintGateVerifier(tmp_path / ".ple_scratch")
    hooks = build_default_hooks(packager, verifier, tmp_path / ".ple_scratch")

    # Cas 1 : DH_P1 150x30 (aspect=5.0 > 2.5) + road_1 traverse DH_P1 (mv_1 ignoré)
    _write_contract_ifc(
        model_ifc,
        dx=150.0,
        dy=30.0,
        networks_payload={
            "networks": [
                {"id": "road_1", "type": "road", "width_m": 6.0, "geom": [[0.0, 25.0], [200.0, 25.0]]},
                {"id": "mv_1", "type": "mv_power", "width_m": 0.0, "geom": [[0.0, 25.0], [200.0, 25.0]]},
            ]
        },
    )
    post_note = hooks.run_post_tool("execute_python_code", "{}", "ok", tmp_path)
    assert post_note is not None and "[HOOK_AUDIT]" in post_note
    assert "road_clear_of_buildings" in post_note
    assert "road 'road_1' crosses 'DH_P1'" in post_note
    assert "bbox x=" in post_note
    assert "NEVER route road vertices into building centroids" in post_note
    assert "mv_1" not in post_note
    assert "aspect violation" in post_note
    assert "5.00 > 2.5" in post_note
    blockers = hooks.run_pre_finish()
    assert len(blockers) == 1 and blockers[0]["action"] == "deliverable_gate"

    # Cas 2 : DH_P1 90x50 (area=4500, aspect=1.8 <= 2.5) + road_1 dégagée à y=90 => OK
    _write_contract_ifc(
        model_ifc,
        dx=90.0,
        dy=50.0,
        networks_payload={
            "networks": [
                {"id": "road_1", "type": "road", "width_m": 6.0, "geom": [[0.0, 90.0], [200.0, 90.0]]},
                {"id": "mv_1", "type": "mv_power", "width_m": 0.0, "geom": [[0.0, 25.0], [200.0, 25.0]]},
            ]
        },
    )
    assert hooks.run_post_tool("execute_python_code", "{}", "ok", tmp_path) is None
    assert hooks.run_pre_finish() == []


def test_hooks_enforce_exclusions_and_frontage_road_connectivity(
    tmp_path: Path,
) -> None:
    """
    @definition : Vérifie les contrôles génériques site.exclusions (buffer_m, blocks_roads) et road_frontage_connected depuis agent_view.json.
    @args/params : tmp_path (Path) - dossier temporaire pytest.
    @return : None.
    """
    import json
    import ifcopenshell
    import ifcopenshell.api
    import numpy as np
    from src.ple_hybrid_harness import (
        DeliverablePackager,
        HardConstraintGateVerifier,
        build_default_hooks,
    )

    pytest.importorskip("ifcopenshell")
    pytest.importorskip("shapely")

    def _write_site_ifc(
        target: Path,
        x0: float,
        y0: float,
        dx: float,
        dy: float,
        networks_payload: dict,
    ) -> None:
        """
        @definition : Génère un IFC4 avec DH_P1 et un payload DCD_Networks.json.
        @args/params : target (Path), x0/y0/dx/dy (float), networks_payload (dict).
        @return : None.
        """
        model = ifcopenshell.file(schema="IFC4")
        proj = ifcopenshell.api.run(
            "root.create_entity", model, ifc_class="IfcProject", name="P"
        )
        ifcopenshell.api.run(
            "unit.assign_unit", model, length={"is_metric": True, "raw": "METRE"}
        )
        ctx = ifcopenshell.api.run("context.add_context", model, context_type="Model")
        body = ifcopenshell.api.run(
            "context.add_context",
            model,
            context_type="Model",
            context_identifier="Body",
            target_view="MODEL_VIEW",
            parent=ctx,
        )
        site = ifcopenshell.api.run(
            "root.create_entity", model, ifc_class="IfcSite", name="S"
        )
        ifcopenshell.api.run(
            "aggregate.assign_object", model, products=[site], relating_object=proj
        )
        bldg = ifcopenshell.api.run(
            "root.create_entity", model, ifc_class="IfcBuilding", name="DH_P1"
        )
        ifcopenshell.api.run(
            "aggregate.assign_object", model, products=[bldg], relating_object=site
        )
        rep = ifcopenshell.api.run(
            "geometry.add_slab_representation",
            model,
            context=body,
            depth=8.0,
            polyline=[
                (x0, y0),
                (x0 + dx, y0),
                (x0 + dx, y0 + dy),
                (x0, y0 + dy),
            ],
        )
        ifcopenshell.api.run(
            "geometry.assign_representation", model, product=bldg, representation=rep
        )
        ifcopenshell.api.run(
            "geometry.edit_object_placement", model, product=bldg, matrix=np.eye(4)
        )
        ps_s = ifcopenshell.api.run(
            "pset.add_pset", model, product=site, name="DCD_Networks"
        )
        ifcopenshell.api.run(
            "pset.edit_pset",
            model,
            pset=ps_s,
            properties={"json": json.dumps(networks_payload)},
        )
        model.write(str(target))

    # Définition d'agent_view.json avec façade sud (index 0) et zone humide WET1
    agent_view = {
        "site": {
            "parcel": [[0, 0], [320, 0], [320, 280], [0, 280]],
            "frontage_edge": [0],
            "exclusions": [
                {
                    "id": "WET1",
                    "buffer_m": 8.0,
                    "blocks_roads": True,
                    "polygon": [[100, 100], [150, 100], [150, 150], [100, 150]],
                }
            ],
        },
        "program": [{"id": "DH_P1", "min_area_m2": 1000, "aspect_max": 2.5}],
    }
    (tmp_path / "agent_view.json").write_text(
        json.dumps(agent_view), encoding="utf-8"
    )

    docs_dir = tmp_path / "docs"
    docs_dir.mkdir(parents=True)
    _write_site_ifc(
        docs_dir / "example.ifc",
        x0=20.0,
        y0=20.0,
        dx=40.0,
        dy=40.0,
        networks_payload={
            "networks": [
                {"id": "EX_r", "type": "road", "width_m": 6.0, "geom": [[80.0, 0.0], [80.0, 60.0]]}
            ]
        },
    )

    sub_dir = tmp_path / "submission"
    sub_dir.mkdir(parents=True)
    model_ifc = sub_dir / "model.ifc"
    model_ifc.write_text("ISO-10303-21;\nEND-ISO-10303-21;\n", encoding="utf-8")

    packager = DeliverablePackager(
        tmp_path, initial_files={"docs/example.ifc", "submission/model.ifc"}
    )
    verifier = HardConstraintGateVerifier(tmp_path / ".ple_scratch")
    hooks = build_default_hooks(packager, verifier, tmp_path / ".ple_scratch")

    # Cas 1 : DH_P1 à 3 m de WET1 (< 8 m), road_1 ne touche pas y=0 et traverse WET1
    _write_site_ifc(
        model_ifc,
        x0=60.0,
        y0=100.0,
        dx=37.0,
        dy=40.0,
        networks_payload={
            "networks": [
                {"id": "road_1", "type": "road", "width_m": 6.0, "geom": [[120.0, 20.0], [120.0, 160.0]]}
            ]
        },
    )
    post_note = hooks.run_post_tool("execute_python_code", "{}", "ok", tmp_path)
    assert post_note is not None and "[HOOK_AUDIT]" in post_note
    assert "exclusion_zone violation" in post_note
    assert "DH_P1~WET1" in post_note
    assert "WET1 bbox x=" in post_note
    assert "road 'road_1' exclusion_zone violation" in post_note
    assert "road_frontage_connected violation" in post_note
    blockers = hooks.run_pre_finish()
    assert len(blockers) == 1 and blockers[0]["action"] == "deliverable_gate"

    # Cas 2 : DH_P1 hors tampon WET1 + road_1/road_2 connectées à la façade y=0 => OK
    _write_site_ifc(
        model_ifc,
        x0=20.0,
        y0=20.0,
        dx=40.0,
        dy=40.0,
        networks_payload={
            "networks": [
                {"id": "road_1", "type": "road", "width_m": 6.0, "geom": [[80.0, 0.0], [80.0, 65.0]]},
                {"id": "road_2", "type": "road", "width_m": 6.0, "geom": [[80.0, 65.5], [20.0, 75.0]]},
            ]
        },
    )
    assert hooks.run_post_tool("execute_python_code", "{}", "ok", tmp_path) is None
    assert hooks.run_pre_finish() == []


def test_hooks_enforce_dcd_networks_schema(tmp_path: Path) -> None:
    """
    @definition : Vérifie la validation structurelle de DCD_Networks.json (networks/graph) face à output_schema.
    @args/params : tmp_path (Path) - dossier temporaire pytest.
    @return : None.
    """
    import json
    import ifcopenshell
    import ifcopenshell.api
    import numpy as np
    from src.ple_hybrid_harness import (
        DeliverablePackager,
        HardConstraintGateVerifier,
        build_default_hooks,
    )

    pytest.importorskip("ifcopenshell")
    pytest.importorskip("shapely")

    def _write_schema_ifc(target: Path, payload: dict) -> None:
        """
        @definition : Génère un IFC4 minimal avec DH_P1 et DCD_Networks.json sur IfcSite.
        @args/params : target (Path) - fichier cible ; payload (dict) - contenu JSON de DCD_Networks.
        @return : None.
        """
        model = ifcopenshell.file(schema="IFC4")
        proj = ifcopenshell.api.run(
            "root.create_entity", model, ifc_class="IfcProject", name="P"
        )
        ifcopenshell.api.run(
            "unit.assign_unit", model, length={"is_metric": True, "raw": "METRE"}
        )
        ctx = ifcopenshell.api.run("context.add_context", model, context_type="Model")
        body = ifcopenshell.api.run(
            "context.add_context",
            model,
            context_type="Model",
            context_identifier="Body",
            target_view="MODEL_VIEW",
            parent=ctx,
        )
        site = ifcopenshell.api.run(
            "root.create_entity", model, ifc_class="IfcSite", name="S"
        )
        ifcopenshell.api.run(
            "aggregate.assign_object", model, products=[site], relating_object=proj
        )
        bldg = ifcopenshell.api.run(
            "root.create_entity", model, ifc_class="IfcBuilding", name="DH_P1"
        )
        ifcopenshell.api.run(
            "aggregate.assign_object", model, products=[bldg], relating_object=site
        )
        rep = ifcopenshell.api.run(
            "geometry.add_slab_representation",
            model,
            context=body,
            depth=8.0,
            polyline=[(20.0, 20.0), (60.0, 20.0), (60.0, 60.0), (20.0, 60.0)],
        )
        ifcopenshell.api.run(
            "geometry.assign_representation", model, product=bldg, representation=rep
        )
        ifcopenshell.api.run(
            "geometry.edit_object_placement", model, product=bldg, matrix=np.eye(4)
        )
        ps_s = ifcopenshell.api.run(
            "pset.add_pset", model, product=site, name="DCD_Networks"
        )
        ifcopenshell.api.run(
            "pset.edit_pset",
            model,
            pset=ps_s,
            properties={"json": json.dumps(payload)},
        )
        model.write(str(target))

    # Définition d'agent_view.json avec output_schema networks + graph
    agent_view = {
        "output_schema": {
            "networks": [{"id": "str", "type": "road | mv_power", "geom": "[[x,y],...]"}],
            "graph": {"nodes": "list[str]", "edges": [{"u": "str", "v": "str", "type": "str"}]},
        },
        "site": {"parcel": [[0, 0], [320, 0], [320, 280], [0, 280]]},
        "program": [{"id": "DH_P1", "min_area_m2": 1000}],
    }
    (tmp_path / "agent_view.json").write_text(
        json.dumps(agent_view), encoding="utf-8"
    )

    docs_dir = tmp_path / "docs"
    docs_dir.mkdir(parents=True)
    _write_schema_ifc(
        docs_dir / "example.ifc",
        payload={
            "networks": [
                {"id": "r1", "type": "road", "width_m": 6.0, "geom": [[0, 0], [10, 0]]}
            ],
            "graph": {"nodes": ["DH_P1"], "edges": []},
        },
    )

    sub_dir = tmp_path / "submission"
    sub_dir.mkdir(parents=True)
    model_ifc = sub_dir / "model.ifc"
    model_ifc.write_text("ISO-10303-21;\nEND-ISO-10303-21;\n", encoding="utf-8")

    packager = DeliverablePackager(
        tmp_path, initial_files={"docs/example.ifc", "submission/model.ifc"}
    )
    verifier = HardConstraintGateVerifier(tmp_path / ".ple_scratch")
    hooks = build_default_hooks(packager, verifier, tmp_path / ".ple_scratch")

    # Cas 1 : networks et graph mal typés (cause typique d'AttributeError côté grader)
    _write_schema_ifc(
        model_ifc, payload={"networks": ["not_a_dict"], "graph": ["not_a_dict"]}
    )
    post_note = hooks.run_post_tool("execute_python_code", "{}", "ok", tmp_path)
    assert post_note is not None and "[HOOK_AUDIT]" in post_note
    assert "networks_schema violation" in post_note
    blockers = hooks.run_pre_finish()
    assert len(blockers) == 1 and blockers[0]["action"] == "deliverable_gate"

    # Cas 2 : graph.edges contient des chaînes au lieu de dicts
    _write_schema_ifc(
        model_ifc,
        payload={
            "networks": [
                {"id": "mv_1", "type": "mv_power", "geom": [[0, 0], [10, 0]]}
            ],
            "graph": {"nodes": ["DH_P1", "SUB"], "edges": ["SUB->DH_P1"]},
        },
    )
    post_note = hooks.run_post_tool("execute_python_code", "{}", "ok", tmp_path)
    assert post_note is not None and "networks_schema violation" in post_note
    assert "edges" in post_note

    # Cas 3 : schéma conforme avec référence 'via' valide => OK
    _write_schema_ifc(
        model_ifc,
        payload={
            "networks": [
                {"id": "mv_1", "type": "mv_power", "geom": [[0, 0], [10, 0]]}
            ],
            "graph": {
                "nodes": ["DH_P1", "SUB"],
                "edges": [
                    {"u": "SUB", "v": "DH_P1", "type": "power_feed", "via": "mv_1"}
                ],
            },
        },
    )
    assert hooks.run_post_tool("execute_python_code", "{}", "ok", tmp_path) is None
    assert hooks.run_pre_finish() == []


def test_zip_audit_enforces_pdf_md_template_parity_and_provenance(
    tmp_path: Path,
) -> None:
    """
    @definition : Vérifie les hooks Z1 (PDF), Z2 (Markdown), Z3 (parité templates xlsx/dxf) et Z4 (provenance registre).
    @args/params : tmp_path (Path) - dossier temporaire pytest.
    @return : None.
    """
    import zipfile
    from src.ple_hybrid_harness import DeliverablePackager

    openpyxl = pytest.importorskip("openpyxl")
    pymupdf = pytest.importorskip("pymupdf")

    def _write_ascii_dxf(target: Path, layers: List[str], n_lines: int) -> None:
        """
        @definition : Écrit un fichier DXF ASCII minimal avec les calques et lignes demandés.
        @args/params : target (Path), layers (List[str]), n_lines (int).
        @return : None.
        """
        parts = ["0", "SECTION", "2", "TABLES", "0", "TABLE", "2", "LAYER"]
        for ly in layers:
            parts.extend(["0", "LAYER", "2", ly, "70", "0", "62", "7"])
        parts.extend(["0", "ENDTAB", "0", "ENDSEC", "0", "SECTION", "2", "ENTITIES"])
        for i in range(n_lines):
            ly = layers[i % len(layers)] if layers else "0"
            parts.extend(
                ["0", "LINE", "8", ly, "10", str(i), "20", "0", "11", str(i + 1), "21", "1"]
            )
        parts.extend(["0", "ENDSEC", "0", "EOF"])
        target.write_text("\n".join(parts) + "\n", encoding="utf-8")

    # Préparation des templates et des 8 documents actifs sous project/ + 1 archive
    tpl_dir = tmp_path / "templates"
    tpl_dir.mkdir(parents=True)
    tpl_xlsx = tpl_dir / "lateral_schedule_template.xlsx"
    wb_t = openpyxl.Workbook()
    ws_d = wb_t.active
    ws_d.title = "DeckZones"
    ws_d.append(["ZoneId", "DeckCode", "DemandPlf"])
    ws_s = wb_t.create_sheet("ShearWalls")
    ws_s.append(["WallId", "ReactionKip"])
    wb_t.save(tpl_xlsx)

    tpl_dxf = tpl_dir / "diaphragm_plan_template.dxf"
    _write_ascii_dxf(tpl_dxf, ["DIAPHRAGM_ZONE", "CHORD"], n_lines=6)

    active_names = [
        ("00_admin", "NDDC-AHJ-014_AHJ_Letter.pdf"),
        ("00_admin", "OBD-NDDC-A2_BOD.docx"),
        ("10_drawings", "A-101_Roof_Plan_RevC.dxf"),
        ("10_drawings", "S-201_Roof_Framing_RevC.dxf"),
        ("20_survey", "ALTA-2025-77_Survey.pdf"),
        ("30_structural", "EOR-NDDC-A2-S01_Criteria.pdf"),
        ("40_wind", "WT-2026-07_Wind_Study.pdf"),
        ("70_procurement", "CDS-B36_Diaphragm_Manual.xlsx"),
    ]
    initial_files = {
        "templates/lateral_schedule_template.xlsx",
        "templates/diaphragm_plan_template.dxf",
        "project/90_archive/Old_Rev0_SUPERSEDED.pdf",
    }
    for sub, fname in active_names:
        folder = tmp_path / "project" / sub
        folder.mkdir(parents=True, exist_ok=True)
        (folder / fname).write_text("active", encoding="utf-8")
        initial_files.add(f"project/{sub}/{fname}")
    arch = tmp_path / "project" / "90_archive"
    arch.mkdir(parents=True, exist_ok=True)
    (arch / "Old_Rev0_SUPERSEDED.pdf").write_text("obsolete", encoding="utf-8")
    # Ajout de fichiers fictifs pour activer le seuil min_rows=20
    initial_files.update({f"extra_{i}.pdf" for i in range(12)})

    out_dir = tmp_path / "output"
    out_dir.mkdir(parents=True)
    zip_path = out_dir / "submission.zip"
    stage = tmp_path / "_stage"
    stage.mkdir()

    # Cas 1 : PDF placeholder (62 o), MD court, xlsx sans ShearWalls, dxf sans CHORD, registre halluciné
    bad_pdf = stage / "calculations.pdf"
    bad_pdf.write_bytes(b"%PDF-1.4\n" + b"x" * 53)
    bad_md = stage / "design_basis.md"
    bad_md.write_text("# Design Basis\nShort placeholder.\n", encoding="utf-8")
    bad_xlsx = stage / "lateral_schedule.xlsx"
    wb_bad = openpyxl.Workbook()
    ws_bad = wb_bad.active
    ws_bad.title = "DeckZones"
    ws_bad.append(["ZoneId", "DeckCode", "DemandPlf"])
    ws_bad.append(["Z1", "B36", "=1+1"])
    ws_bad.append(["Z2", "Placeholder", "TBD"])
    wb_bad.save(bad_xlsx)
    bad_dxf = stage / "diaphragm_plan.dxf"
    _write_ascii_dxf(bad_dxf, ["DIAPHRAGM_ZONE"], n_lines=2)
    bad_reg = stage / "constraint_register.xlsx"
    wb_reg = openpyxl.Workbook()
    ws_reg = wb_reg.active
    ws_reg.append(["id", "source_doc", "clause", "value"])
    for i in range(1, 23):
        ws_reg.append([f"R{i:02d}", "Generic Criteria", f"{i}.1", "100"])
    wb_reg.save(bad_reg)

    with zipfile.ZipFile(zip_path, "w") as zf:
        for f in (bad_pdf, bad_md, bad_xlsx, bad_dxf, bad_reg):
            zf.write(f, arcname=f.name)

    packager = DeliverablePackager(tmp_path, initial_files=initial_files)
    bad = packager.validate_deliverables()
    assert bad["all_valid"] is False
    errs = bad["zip_errors"]
    assert any("placeholder or empty PDF" in e for e in errs)
    assert any("placeholder markdown deliverable" in e for e in errs)
    assert any("placeholder/TBD cell value" in e for e in errs)
    assert any("lateral_schedule.xlsx: template_parity violation" in e for e in errs)
    assert any("diaphragm_plan.dxf: template_parity violation" in e for e in errs)
    assert any("provenance violation" in e for e in errs)
    assert any("provenance coverage too narrow" in e for e in errs)

    # Cas 2 : livrables complets conformes aux templates et à >= 5 documents actifs
    good_pdf = stage / "calculations.pdf"
    doc = pymupdf.open()
    page = doc.new_page()
    body = "\n".join(
        [
            f"Calculation Line {i}: ASCE 7-22 roof diaphragm shear q_h = 34.5 psf, "
            "equilibrium verified within 0.1 percent, chord tension T = 18.2 kip."
            for i in range(1, 45)
        ]
    )
    page.insert_text((50, 50), body, fontsize=9)
    doc.save(str(good_pdf))
    doc.close()

    good_md = stage / "design_basis.md"
    good_md.write_text(
        "# Design Basis — Building A2 Lateral Package\n\n"
        + ("Structural wind diaphragm shear calculations and governing clauses. " * 25)
        + "\n```json\n{\"qh_psf\": 34.5}\n```\n",
        encoding="utf-8",
    )
    good_xlsx = stage / "lateral_schedule.xlsx"
    wb_good = openpyxl.load_workbook(str(tpl_xlsx))
    wb_good["DeckZones"].append(["Z1", "B36-20", "=100*1.5"])
    wb_good["ShearWalls"].append(["SW1", "=150"])
    wb_good.save(good_xlsx)
    good_dxf = stage / "diaphragm_plan.dxf"
    _write_ascii_dxf(good_dxf, ["DIAPHRAGM_ZONE", "CHORD"], n_lines=8)

    cited_ids = [
        "NDDC-AHJ-014",
        "OBD-NDDC-A2",
        "A-101",
        "S-201",
        "ALTA-2025-77",
        "EOR-NDDC-A2-S01",
        "WT-2026-07",
        "CDS-B36",
    ]
    good_reg = stage / "constraint_register.xlsx"
    wb_rg = openpyxl.Workbook()
    ws_rg = wb_rg.active
    ws_rg.append(["id", "source_doc", "clause", "value"])
    for i in range(1, 23):
        ws_rg.append([f"R{i:02d}", cited_ids[(i - 1) % len(cited_ids)], f"{i}.1", "115"])
    wb_rg.save(good_reg)

    with zipfile.ZipFile(zip_path, "w") as zf:
        for f in (good_pdf, good_md, good_xlsx, good_dxf, good_reg):
            zf.write(f, arcname=f.name)

    good = packager.validate_deliverables()
    assert good["all_valid"] is True, good["zip_errors"]
    assert good["zip_errors"] == []


def test_template_parity_enforces_preseeded_rows_and_sheet_formulas(
    tmp_path: Path,
) -> None:
    """
    @definition : Vérifie que _check_template_parity rejette les lignes pré-remplies manquantes/vides et l'écrasement des formules Excel.
    @args/params : tmp_path (Path) - dossier temporaire pytest.
    @return : None.
    """
    openpyxl = pytest.importorskip("openpyxl")
    from src.ple_hybrid_harness import DeliverablePackager

    templates_dir = tmp_path / "templates"
    templates_dir.mkdir(parents=True)
    tpl_xlsx = templates_dir / "conveyance_study_template.xlsx"

    # Template avec lignes pré-remplies C01/C02/C04/C06 et une feuille Cost à formule
    wb_tpl = openpyxl.Workbook()
    ws_circuits = wb_tpl.active
    ws_circuits.title = "Circuits"
    ws_circuits.append(["CircuitId", "LengthFt", "CostUsd"])
    for cid in ("C01", "C02", "C04", "C06"):
        ws_circuits.append([cid, None, None])
    ws_cost = wb_tpl.create_sheet("Cost")
    ws_cost.append(["Metric", "Value"])
    ws_cost.append(["TotalUsd", "=SUM(Circuits!C2:C5)"])
    ws_notes = wb_tpl.create_sheet("Instructions")
    ws_notes.append(["Step", "Detail"])
    ws_notes.append(["1", "Fill all circuit rows."])
    ws_notes.append(["2", "Keep formulas intact."])
    wb_tpl.save(tpl_xlsx)

    packager = DeliverablePackager(
        tmp_path,
        initial_files={"templates/conveyance_study_template.xlsx"},
    )

    # Cas 1 : C04 absent, C06 vide, formule Cost remplacée par un flottant statique
    bad_xlsx = tmp_path / "bad_conveyance_study.xlsx"
    wb_bad = openpyxl.Workbook()
    ws_bc = wb_bad.active
    ws_bc.title = "Circuits"
    ws_bc.append(["CircuitId", "LengthFt", "CostUsd"])
    ws_bc.append(["C01", 100.0, 5000.0])
    ws_bc.append(["C02", 120.0, 6000.0])
    ws_bc.append(["C06", None, None])
    ws_bcost = wb_bad.create_sheet("Cost")
    ws_bcost.append(["Metric", "Value"])
    ws_bcost.append(["TotalUsd", 11000.0])
    ws_bnotes = wb_bad.create_sheet("Instructions")
    ws_bnotes.append(["Step", "Detail"])
    wb_bad.save(bad_xlsx)
    target_bad = tmp_path / "conveyance_study.xlsx"
    bad_xlsx.replace(target_bad)

    bad_errors = packager._check_template_parity(target_bad)
    assert any(
        "missing or blank pre-seeded item rows" in e and "C04" in e and "C06" in e
        for e in bad_errors
    ), bad_errors
    assert any(
        "live Excel formulas '=...' from templates/conveyance_study_template.xlsx[Cost]" in e
        for e in bad_errors
    ), bad_errors

    # Cas 2 : toutes les lignes C01/C02/C04/C06 remplies et formule Cost préservée => OK
    wb_good = openpyxl.load_workbook(str(tpl_xlsx))
    ws_gc = wb_good["Circuits"]
    for row_idx, length_val, cost_val in (
        (2, 100.0, 5000.0),
        (3, 120.0, 6000.0),
        (4, 90.0, 4500.0),
        (5, 110.0, 5500.0),
    ):
        ws_gc.cell(row=row_idx, column=2, value=length_val)
        ws_gc.cell(row=row_idx, column=3, value=cost_val)
    wb_good.save(target_bad)

    assert packager._check_template_parity(target_bad) == []
