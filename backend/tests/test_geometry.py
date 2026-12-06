import math

from app.geometry.engine import GeometryEngine
from app.services.demo import demo_block_with_hole, demo_table


def test_block_hole_volume_and_bounds():
    engine = GeometryEngine()
    model = demo_block_with_hole()
    shape = engine.build(model)
    assert shape.isValid()
    assert math.isclose(shape.Volume(), 60 * 40 * 10 - math.pi * 10 * 10 * 10, rel_tol=0.01)
    mesh = engine.mesh(shape, 0.5)
    assert all(math.isclose(mesh["bounds"][axis], expected, abs_tol=1e-5) for axis, expected in {"x": 60.0, "y": 40.0, "z": 10.0}.items())


def test_table_rebuild_changes_diameter():
    engine = GeometryEngine()
    small = engine.mesh(engine.build(demo_table(1000)), 0.8)
    large = engine.mesh(engine.build(demo_table(1200)), 0.8)
    assert large["bounds"]["x"] > small["bounds"]["x"]


def test_invalid_reference_is_rejected():
    from app.schemas import ModelDocument, Operation
    import pytest
    model = ModelDocument(operations=[Operation(id="a", type="box", parameters={"length": 1, "width": 1, "height": 1})], outputs=["missing"])
    with pytest.raises(ValueError):
        GeometryEngine().build(model)


def test_step_and_stl_exports_are_readable(tmp_path):
    engine = GeometryEngine()
    model = demo_block_with_hole()
    step = engine.export(model, "step")
    stl = engine.export(model, "stl")
    assert step.stat().st_size > 1000
    assert stl.stat().st_size > 100
    imported = __import__("cadquery").importers.importStep(str(step))
    assert imported.val().isValid()
