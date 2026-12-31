"""Test the WindowSystem class."""
import pytest
import uuid

from ladybug_geometry.geometry3d import Point3D, Vector3D, Plane

from fairyfly.window import WindowSystem
from fairyfly.shape import Shape
from fairyfly.boundary import Boundary
from fairyfly.model import Model
from fairyfly.properties import WindowSystemProperties


SAMPLE_WINDOW_REPORT = """BERKELEY LAB WINDOW v7.5.11.0 Glazing System Thermal and Optical Properties 08/05/17 23:23:03


ID      : 61
Name    : DoublePaneBOD
Tilt    : 90.0
Glazings: 2
KEFF    : 0.0258
Width   : 0.948
Uvalue  : 0.25
SHGCc   : 0.38
SCc     : 0.43
Vtc     : 0.70
RHG     : 89.34



Layer Data for Glazing System '61 DoublePaneBOD'

ID     Name            D( ") Tsol  1 Rsol 2 Tvis  1 Rvis 2  Tir  1 Emis 2 Keff
------ --------------- ----- ---- ---- ---- ---- ---- ---- ---- ---- ---- ----
Outside
  6046 VE12M.VIR      #0.223 .383 .286 .449 .792 .060 .047 .000 .840 .040 .578  
       9 Air (10%) / Ar0.500 SF6:   0%      Ar:    0%                     .014  
   103 CLEAR_6.DAT    #0.225 .771 .070 .070 .884 .080 .080 .000 .840 .840 .578  
Inside
"""

SAMPLE_IDF = """!       Window Material/Construction file with spectral data in IDF format

WindowMaterial:Glazing,
Glass_6046_LayerAvg,                                 !- Layer name : VE12M.VIR
SpectralAverage,                                    !- Optical Data Type
,                                                   !- Spectral Data name
0.005660,                                           !- Thickness
0.383162,                                           !- Solar Transmittance
2.860160e-001,                                      !- Solar Front Reflectance
4.493056e-001,                                      !- Solar Back Reflectance
0.792062,                                           !- Visible Transmittance
0.060225,                                           !-Visible Front Reflectance
0.046788,                                           !-Visible Back reflectance
0.000000,                                           !- IR Transmittance
0.840000,                                           !-Front Emissivity
0.039682,                                           !-Back Emissivity
1.000000;                                           !-Conductivity

WindowMaterial:Glazing,
Glass_103_LayerAvg,                                 !- Layer name : CLEAR_6.DAT
SpectralAverage,                                    !- Optical Data Type
,                                                   !- Spectral Data name
0.005715,                                           !- Thickness
0.770675,                                           !- Solar Transmittance
6.997562e-002,                                      !- Solar Front Reflectance
7.023712e-002,                                      !- Solar Back Reflectance
0.883647,                                           !- Visible Transmittance
0.080395,                                           !-Visible Front Reflectance
0.080395,                                           !-Visible Back reflectance
0.000000,                                           !- IR Transmittance
0.840000,                                           !-Front Emissivity
0.840000,                                           !-Back Emissivity
1.000000;                                           !-Conductivity

WindowMaterial:GasMixture,
Gap_9_W_0_0127,                                  !- gap name Air (10) / Argon (90) mix
0.0127,                                          !- thickness
2,                                               !- Number of Gases in the mixture
Air,                                           !- Gas Name
0.10,                                            !- Fraction
Argon,                                           !- Gas Name
0.90;                                            !- Fraction

CONSTRUCTION,
GlzSys_62,                                    !- Glazing System name: BoDGlazing
Glass_6046_LayerAvg,                             !- glass name : VE12M.VIR
Gap_9_W_0_0127,                              !- gap name - Air (10) / Argon (90) Mix
Glass_103_LayerAvg;                             !- glass name : CLEAR_6.DAT
"""


def test_window_init():
    """Test initialization and default properties of WindowSystem."""
    ws = WindowSystem((6.0, 12.7, 6.0))
    str(ws)

    assert uuid.UUID(ws.identifier)
    assert ws.layer_thicknesses == (6.0, 12.7, 6.0)
    assert len(ws.layer_identifiers) == 3
    for lid in ws.layer_identifiers:
        assert uuid.UUID(lid)
    assert ws.layer_names == ws.layer_identifiers
    assert ws.position == Plane()
    assert ws.orientation == 'Up'
    assert ws.system_height == 150
    assert ws.spacer_height == 12.7
    assert ws.total_height == 162.7
    assert ws.fill_spacers is False
    assert ws.edge_of_glass_dim == 63.5
    assert ws.sight_line_to_glass_edge == 12.7
    assert isinstance(ws.properties, WindowSystemProperties)


def test_window_init_validation():
    """Test validation of WindowSystem inputs."""
    # read-only layer_thicknesses
    ws = WindowSystem((6.0, 12.7, 6.0))
    with pytest.raises(AttributeError):
        ws.layer_thicknesses = (5.0, 10.0, 5.0)

    # even number of layers
    with pytest.raises(AssertionError):
        WindowSystem((6.0, 12.7))

    # non-positive thickness
    with pytest.raises(AssertionError):
        WindowSystem((6.0, 0.0, 6.0))

    # invalid orientation
    with pytest.raises(AssertionError):
        WindowSystem((6.0,), orientation='Diagonal')

    # negative spacer_height
    with pytest.raises(AssertionError):
        WindowSystem((6.0, 12.7, 6.0), system_height=100, spacer_height=-1)

    # invalid layer_identifiers
    with pytest.raises(ValueError):
        WindowSystem((6.0,), layer_identifiers=('not-a-uuid',))

    with pytest.raises(AssertionError):
        WindowSystem((6.0, 12.7, 6.0), layer_identifiers=(str(uuid.uuid4()),))


def test_window_position_point3d():
    """Test passing a Point3D as position."""
    pt = Point3D(10, 20, 30)
    ws = WindowSystem((6.0,), position=pt)
    assert isinstance(ws.position, Plane)
    assert ws.position.o == pt
    assert ws.position.x == Vector3D(1, 0, 0)
    assert ws.position.y == Vector3D(0, 1, 0)
    assert ws.position.n == Vector3D(0, 0, 1)


def test_window_layer_names():
    """Test layer_names property."""
    ws = WindowSystem((6.0, 12.7, 6.0))
    assert ws.layer_names == ws.layer_identifiers

    ws.layer_names = ('Glass 1', 'Argon Gap', 'Glass 1')
    assert ws.layer_names == ('Glass 1', 'Argon Gap', 'Glass 1')
    shapes = ws.shapes
    assert shapes[0].display_name == 'Glass 1'
    assert shapes[1].display_name == 'Argon Gap'
    assert shapes[2].display_name == 'Glass 1'

    ws.layer_names = None
    assert ws.layer_names == ws.layer_identifiers


def test_window_shapes_up():
    """Test shapes and boundaries for Up orientation."""
    ws = WindowSystem((6.0, 12.0, 6.0), orientation='Up', system_height=150,
                      spacer_height=12.0, fill_spacers=True,
                      edge_of_glass_dim=63.5, sight_line_to_glass_edge=12.5)
    assert len(ws.glass_shapes) == 2
    assert len(ws.gap_shapes) == 1
    assert len(ws.spacer_shapes) == 1
    assert len(ws.shapes) == 4

    for shp in ws.shapes:
        assert isinstance(shp, Shape)
        assert shp.has_parent
        assert shp.parent is ws

    # outer glass: [0, 6] x [0, 162]
    g0 = ws.glass_shapes[0]
    assert g0.min == Point3D(0, 0, 0)
    assert g0.max == Point3D(6, 162, 0)

    # gap: [6, 18] x [12, 162]
    gap = ws.gap_shapes[0]
    assert gap.min == Point3D(6, 12, 0)
    assert gap.max == Point3D(18, 162, 0)

    # spacer: [6, 18] x [0, 12]
    spc = ws.spacer_shapes[0]
    assert spc.min == Point3D(6, 0, 0)
    assert spc.max == Point3D(18, 12, 0)

    # inner glass: [18, 24] x [0, 162]
    g1 = ws.glass_shapes[1]
    assert g1.min == Point3D(18, 0, 0)
    assert g1.max == Point3D(24, 162, 0)

    # boundaries
    ext = ws.exterior_boundaries
    assert len(ext) == 1
    assert isinstance(ext[0], Boundary)
    assert ext[0].length == pytest.approx(162)
    assert ext[0].min == Point3D(0, 0, 0)
    assert ext[0].max == Point3D(0, 162, 0)

    int_b = ws.interior_boundaries
    assert len(int_b) == 2
    assert int_b[0].length == pytest.approx(63.5)
    assert int_b[0].min == Point3D(24, 12.5, 0)
    assert int_b[0].max == Point3D(24, 76.0, 0)
    assert int_b[1].length == pytest.approx(162 - 76.0)
    assert int_b[1].min == Point3D(24, 76.0, 0)
    assert int_b[1].max == Point3D(24, 162, 0)


def test_window_orientations():
    """Test Down, Left, and Right orientations."""
    # Down: origin is upper-left of outer pane, outer pane is left of others
    ws_down = WindowSystem((6.0, 12.0, 6.0), orientation='Down',
                           system_height=150, spacer_height=12.0,
                           fill_spacers=True)
    assert ws_down.glass_shapes[0].min == Point3D(0, -162, 0)
    assert ws_down.glass_shapes[0].max == Point3D(6, 0, 0)
    assert ws_down.gap_shapes[0].min == Point3D(6, -162, 0)
    assert ws_down.gap_shapes[0].max == Point3D(18, -12, 0)
    assert ws_down.spacer_shapes[0].min == Point3D(6, -12, 0)
    assert ws_down.spacer_shapes[0].max == Point3D(18, 0, 0)
    assert ws_down.exterior_boundaries[0].min == Point3D(0, -162, 0)
    assert ws_down.exterior_boundaries[0].max == Point3D(0, 0, 0)
    assert ws_down.interior_boundaries[0].max == Point3D(24, -12.7, 0)
    assert ws_down.interior_boundaries[0].length == pytest.approx(63.5)

    # Left: origin is upper-left of outer pane, outer pane faces upward
    ws_left = WindowSystem((6.0, 12.0, 6.0), orientation='Left',
                           system_height=150, spacer_height=12.0,
                           fill_spacers=True)
    assert ws_left.glass_shapes[0].min == Point3D(0, -6, 0)
    assert ws_left.glass_shapes[0].max == Point3D(162, 0, 0)
    assert ws_left.gap_shapes[0].min == Point3D(12, -18, 0)
    assert ws_left.gap_shapes[0].max == Point3D(162, -6, 0)
    assert ws_left.spacer_shapes[0].min == Point3D(0, -18, 0)
    assert ws_left.spacer_shapes[0].max == Point3D(12, -6, 0)
    assert ws_left.exterior_boundaries[0].min == Point3D(0, 0, 0)
    assert ws_left.exterior_boundaries[0].max == Point3D(162, 0, 0)
    assert ws_left.interior_boundaries[0].min == Point3D(12.7, -24, 0)
    assert ws_left.interior_boundaries[0].length == pytest.approx(63.5)

    # Right: origin is upper-right of outer pane, outer pane faces upward
    ws_right = WindowSystem((6.0, 12.0, 6.0), orientation='Right',
                            system_height=150, spacer_height=12.0,
                            fill_spacers=True)
    assert ws_right.glass_shapes[0].min == Point3D(-162, -6, 0)
    assert ws_right.glass_shapes[0].max == Point3D(0, 0, 0)
    assert ws_right.gap_shapes[0].min == Point3D(-162, -18, 0)
    assert ws_right.gap_shapes[0].max == Point3D(-12, -6, 0)
    assert ws_right.spacer_shapes[0].min == Point3D(-12, -18, 0)
    assert ws_right.spacer_shapes[0].max == Point3D(0, -6, 0)
    assert ws_right.exterior_boundaries[0].min == Point3D(-162, 0, 0)
    assert ws_right.exterior_boundaries[0].max == Point3D(0, 0, 0)
    assert ws_right.interior_boundaries[0].max == Point3D(-12.7, -24, 0)
    assert ws_right.interior_boundaries[0].length == pytest.approx(63.5)


def test_window_single_pane_and_zero_spacer():
    """Test single-pane window and zero spacer height."""
    ws_single = WindowSystem((6.0,), fill_spacers=True)
    assert len(ws_single.glass_shapes) == 1
    assert ws_single.gap_shapes == []
    assert ws_single.spacer_shapes == []
    assert len(ws_single.shapes) == 1

    ws_zero = WindowSystem((6.0, 12.0, 6.0), spacer_height=0, fill_spacers=True)
    assert ws_zero.spacer_shapes == []
    assert ws_zero.gap_shapes[0].min == Point3D(6, 0, 0)
    assert ws_zero.gap_shapes[0].max == Point3D(18, 150, 0)


def test_window_transforms():
    """Test move, rotate, rotate_xy, and scale methods."""
    ws = WindowSystem((6.0, 12.0, 6.0), system_height=150, spacer_height=12.0,
                      edge_of_glass_dim=60.0, sight_line_to_glass_edge=10.0)
    ws_m = ws.duplicate()
    ws_m.move(Vector3D(10, 20, 0))
    assert ws_m.position.o == Point3D(10, 20, 0)
    assert ws_m.glass_shapes[0].min == Point3D(10, 20, 0)

    ws_r = ws.duplicate()
    ws_r.rotate_xy(90, Point3D(0, 0, 0))
    assert ws_r.position.x.x == pytest.approx(0, abs=1e-6)
    assert ws_r.position.x.y == pytest.approx(1, abs=1e-6)

    ws_r3 = ws.duplicate()
    ws_r3.rotate(Vector3D(1, 0, 0), 90, Point3D(0, 0, 0))
    assert ws_r3.position.n.y == pytest.approx(-1, abs=1e-6)

    ws_s = ws.duplicate()
    ws_s.scale(2)
    assert ws_s.layer_thicknesses == (12.0, 24.0, 12.0)
    assert ws_s.system_height == 300.0
    assert ws_s.spacer_height == 24.0
    assert ws_s.total_height == 324.0
    assert ws_s.edge_of_glass_dim == 120.0
    assert ws_s.sight_line_to_glass_edge == 20.0


def test_window_dict_and_duplicate():
    """Test duplicate, to_dict, and from_dict round-trip."""
    ws = WindowSystem(
        (5.66, 12.7, 5.715),
        position=Point3D(1, 2, 3),
        orientation='Left',
        system_height=200,
        spacer_height=15,
        fill_spacers=True,
        edge_of_glass_dim=65,
        sight_line_to_glass_edge=14
    )
    ws.display_name = 'CustomWindow'
    ws.layer_names = ('Outer', 'Gap', 'Inner')
    ws.user_data = {'note': 'test'}

    ws_dup = ws.duplicate()
    assert ws_dup is not ws
    assert ws_dup.to_dict() == ws.to_dict()

    ws_from = WindowSystem.from_dict(ws.to_dict())
    assert ws_from.to_dict() == ws.to_dict()
    assert ws_from.display_name == 'CustomWindow'
    assert ws_from.layer_names == ('Outer', 'Gap', 'Inner')
    assert ws_from.user_data == {'note': 'test'}


def test_window_from_window_report():
    """Test WindowSystem.from_window_report."""
    ws = WindowSystem.from_window_report(
        SAMPLE_WINDOW_REPORT, system_height=180, fill_spacers=True
    )
    assert ws.display_name == 'DoublePaneBOD'
    assert len(ws.layer_thicknesses) == 3
    assert ws.layer_thicknesses[0] == pytest.approx(0.223 * 25.4)
    assert ws.layer_thicknesses[1] == pytest.approx(0.500 * 25.4)
    assert ws.layer_thicknesses[2] == pytest.approx(0.225 * 25.4)
    assert ws.layer_names == ('VE12M.VIR', 'Air (10%) / Ar', 'CLEAR_6.DAT')
    assert ws.system_height == 180
    assert ws.fill_spacers is True


def test_window_from_idf():
    """Test WindowSystem.from_idf."""
    ws = WindowSystem.from_idf(
        SAMPLE_IDF, system_height=180, fill_spacers=True
    )
    assert ws.display_name == 'GlzSys_62'
    assert len(ws.layer_thicknesses) == 3
    assert ws.layer_thicknesses[0] == pytest.approx(5.66)
    assert ws.layer_thicknesses[1] == pytest.approx(12.7)
    assert ws.layer_thicknesses[2] == pytest.approx(5.715)
    assert ws.layer_names == (
        'Glass_6046_LayerAvg', 'Gap_9_W_0_0127', 'Glass_103_LayerAvg'
    )
    assert ws.system_height == 180
    assert ws.fill_spacers is True


def test_window_glazing_cavity_boundaries():
    """Test glazing_cavity_boundaries for single, double, and triple glazing."""
    ws_single = WindowSystem((6.0,))
    assert ws_single.glazing_cavity_boundaries == []

    ws_double = WindowSystem((6.0, 12.0, 6.0), system_height=150, spacer_height=12.0)
    cav_2 = ws_double.glazing_cavity_boundaries
    assert len(cav_2) == 4
    for bnd in cav_2:
        assert isinstance(bnd, Boundary)
        assert bnd.has_parent
        assert bnd.parent is ws_double
    assert sum(b.length for b in cav_2) == pytest.approx(2 * (12.0 + 150.0))

    ws_triple = WindowSystem((6.0, 12.0, 6.0, 12.0, 6.0))
    cav_3 = ws_triple.glazing_cavity_boundaries
    assert len(cav_3) == 8


def test_window_properties_apply_hooks():
    """Test WindowSystemProperties apply_properties_* extension hooks."""
    class _MockExt(object):
        def __init__(self):
            self.shapes = []
            self.ext_bounds = None
            self.int_bounds = None
            self.cav_bounds = None

        def apply_properties_to_shape(self, shape, index):
            self.shapes.append((shape, index))

        def apply_properties_to_exterior_boundaries(self, boundaries):
            self.ext_bounds = boundaries

        def apply_properties_to_interior_boundaries(self, boundaries):
            self.int_bounds = boundaries

        def apply_properties_to_cavity_boundaries(self, boundaries):
            self.cav_bounds = boundaries

        def apply_properties_from_window_report(self, report_str):
            self.report_str = report_str

        def apply_properties_from_idf(self, idf_str):
            self.idf_str = idf_str

    ws = WindowSystem((6.0, 12.0, 6.0), fill_spacers=True)
    mock_ext = _MockExt()
    ws.properties.mock = mock_ext

    shapes = ws.shapes
    assert len(shapes) == 4
    assert [idx for _, idx in mock_ext.shapes] == [0, 1, 2, 1]

    ext = ws.exterior_boundaries
    assert mock_ext.ext_bounds == ext

    int_b = ws.interior_boundaries
    assert mock_ext.int_bounds == int_b

    cav_b = ws.glazing_cavity_boundaries
    assert mock_ext.cav_bounds == cav_b

    ws.properties.apply_properties_from_window_report(SAMPLE_WINDOW_REPORT)
    assert mock_ext.report_str == SAMPLE_WINDOW_REPORT

    ws.properties.apply_properties_from_idf(SAMPLE_IDF)
    assert mock_ext.idf_str == SAMPLE_IDF


def test_model_window_systems():
    """Test Model integration with window_systems."""
    ws1 = WindowSystem((6.0, 12.0, 6.0), system_height=150, spacer_height=12.0)
    ws2 = WindowSystem((6.0, 12.0, 6.0), position=Point3D(50, 0, 0))

    model = Model(None, None, [ws1], units='Millimeters')
    assert model.window_systems == (ws1,)
    assert model.min == Point3D(0, 0, 0)
    assert model.max == Point3D(24, 162, 0)

    model.add_window_system(ws2)
    assert len(model.window_systems) == 2
    assert model.window_systems_by_identifier([ws2.identifier]) == [ws2]

    model.move(Vector3D(10, 0, 0))
    assert model.window_systems[0].position.o == Point3D(10, 0, 0)

    model.scale(2)
    assert model.window_systems[0].system_height == 300.0

    # duplicate and to_dict / from_dict
    m_dup = model.duplicate()
    assert m_dup.to_dict() == model.to_dict()
    m_from = Model.from_dict(model.to_dict())
    assert m_from.to_dict() == model.to_dict()

    # from_objects
    m_obj = Model.from_objects([ws1.duplicate()])
    assert len(m_obj.window_systems) == 1

    # duplicate identifier check
    model.add_window_system(ws1.duplicate())
    with pytest.raises(ValueError):
        model.check_duplicate_window_system_identifiers()

    model.remove_window_systems([ws2.identifier])
    assert len(model.window_systems) == 2
