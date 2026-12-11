"""Optional IFC geometry check on a fully synthetic solid."""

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

    # Ajout d'un IfcBuilding -> doit passer
    model_no_bldg.createIfcBuilding("b1", Name="DH_P1")
    model_no_bldg.write(str(ifc_path))
    accepted = packager.validate_deliverables()
    assert accepted["all_valid"] is True
    assert accepted["ifc_errors"] == []
