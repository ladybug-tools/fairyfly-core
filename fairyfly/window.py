# coding: utf-8
"""Fairyfly WindowSystem."""
from __future__ import division
import math
import re
import uuid

from ladybug_geometry.geometry2d import Point2D
from ladybug_geometry.geometry3d import Point3D, Vector3D, LineSegment3D, Plane, Face3D

from ._base import _Base
from .shape import Shape
from .boundary import Boundary
from .properties import WindowSystemProperties
from .units import conversion_factor_to_meters
from .typing import valid_uuid, float_positive, float_in_range_excl


class WindowSystem(_Base):
    """A glazing system consisting of alternating layers of glass and gas gaps.

    Args:
        layer_thicknesses: A tuple or list of positive numbers for the thickness
            of each layer shape in model units. Must contain an odd number of
            values, where the first item is the outer-most pane of glass, the
            last item is the inner-most pane of glass, and items in between
            represent alternating layers of gas gaps and glass.
        layer_identifiers: An optional tuple or list of UUID identifiers that
            aligns with layer_thicknesses and notes the ID of each Shape
            contained within the glazing system. If None, a tuple of UUIDs
            will be generated. (Default: None).
        position: A ladybug_geometry Plane or Point3D that positions the Shape
            geometries in 3D space. If a Point3D is provided, it is converted
            into a Plane with that point as the origin and world XY axes.
            If None, a default world XY Plane() is used. (Default: None).
        orientation: Text string for the orientation of the window system.
            Must be one of: 'Up', 'Down', 'Left', 'Right'. (Default: 'Up').
        system_height: A positive number in model units for the height of the
            glazing system in the 3D scene exclusive of the spacer.
            (Default: 150, suitable for mm).
        spacer_height: A non-negative number in model units for the distance
            from the bottom of the glass pane to the end of the spacer.
            (Default: 12.7, suitable for mm).
        fill_spacers: Boolean to note whether the rectangular areas leftover by
            subtracting the spacer from the gas gaps should be filled with
            rectangular Shape objects representing the spacers. (Default: False).
        edge_of_glass_dim: A positive number in model units for the distance
            from the start of the frame to the start of the 'center of glass'
            zone. (Default: 63.5, suitable for mm).
        sight_line_to_glass_edge: A non-negative number in model units for the
            distance from the bottom of the inner glass pane to the end of the
            frame where the 'edge of glass' starts. (Default: 12.7, suitable
            for mm).
        identifier: Text string for a unique WindowSystem ID. Must be a UUID in
            the format xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx. If None, a UUID
            will automatically be generated. (Default: None).

    Properties:
        * identifier
        * display_name
        * therm_uuid
        * full_id
        * layer_thicknesses
        * layer_identifiers
        * layer_names
        * position
        * orientation
        * system_height
        * spacer_height
        * total_height
        * fill_spacers
        * edge_of_glass_dim
        * sight_line_to_glass_edge
        * glass_shapes
        * gap_shapes
        * spacer_shapes
        * shapes
        * exterior_boundaries
        * interior_boundaries
        * glazing_cavity_boundaries
        * properties
        * user_data
    """
    __slots__ = (
        '_layer_thicknesses', '_layer_identifiers', '_layer_names',
        '_position', '_orientation', '_system_height', '_spacer_height',
        '_fill_spacers', '_edge_of_glass_dim', '_sight_line_to_glass_edge'
    )

    ORIENTATIONS = ('Up', 'Down', 'Left', 'Right')

    def __init__(self, layer_thicknesses, layer_identifiers=None, position=None,
                 orientation='Up', system_height=150, spacer_height=12.7,
                 fill_spacers=False, edge_of_glass_dim=63.5,
                 sight_line_to_glass_edge=12.7, identifier=None):
        """Initialize WindowSystem."""
        _Base.__init__(self, identifier)

        # process layer_thicknesses (read-only)
        thicknesses = tuple(
            float_in_range_excl(t, 0, input_name='layer_thickness')
            for t in layer_thicknesses
        )
        assert len(thicknesses) >= 1 and len(thicknesses) % 2 == 1, \
            'WindowSystem layer_thicknesses must contain an odd number of values. ' \
            'Got {}.'.format(len(thicknesses))
        self._layer_thicknesses = thicknesses

        # process settable properties
        self.layer_identifiers = layer_identifiers
        self._layer_names = None
        self.position = position
        self.orientation = orientation
        self.system_height = system_height
        self.spacer_height = spacer_height
        self.fill_spacers = fill_spacers
        self.edge_of_glass_dim = edge_of_glass_dim
        self.sight_line_to_glass_edge = sight_line_to_glass_edge

        # initialize properties for extensions
        self._properties = WindowSystemProperties(self)

    @classmethod
    def from_dict(cls, data):
        """Initialize a WindowSystem from a dictionary.

        Args:
            data: A dictionary representation of a WindowSystem object.
        """
        try:
            assert data['type'] == 'WindowSystem', 'Expected WindowSystem dictionary. ' \
                'Got {}.'.format(data['type'])
            position = Plane.from_dict(data['position']) \
                if 'position' in data and data['position'] is not None else None
            win_sys = cls(
                layer_thicknesses=data['layer_thicknesses'],
                layer_identifiers=data.get('layer_identifiers'),
                position=position,
                orientation=data.get('orientation', 'Up'),
                system_height=data.get('system_height', 150),
                spacer_height=data.get('spacer_height', 12.7),
                fill_spacers=data.get('fill_spacers', False),
                edge_of_glass_dim=data.get('edge_of_glass_dim', 63.5),
                sight_line_to_glass_edge=data.get('sight_line_to_glass_edge', 12.7),
                identifier=data.get('identifier')
            )
            if 'layer_names' in data and data['layer_names'] is not None:
                win_sys.layer_names = data['layer_names']
            if 'display_name' in data and data['display_name'] is not None:
                win_sys.display_name = data['display_name']
            if 'user_data' in data and data['user_data'] is not None:
                win_sys.user_data = data['user_data']
            if 'properties' in data and \
                    data['properties']['type'] == 'WindowSystemProperties':
                win_sys.properties._load_extension_attr_from_dict(data['properties'])
            return win_sys
        except Exception as e:
            cls._from_dict_error_message(data, e)

    @classmethod
    def from_window_report(
            cls, report_str, position=None, orientation='Up', system_height=150,
            spacer_height=12.7, fill_spacers=False, edge_of_glass_dim=63.5,
            sight_line_to_glass_edge=12.7, identifier=None):
        """Initialize a WindowSystem from a Berkeley Lab WINDOW report string.

        Note that the resulting WindowSystem will always be in mm units and
        so if you are working in different units, you will need to
        scale the window system after creation. This can be done easily
        with the convert_to_units() method.

        Args:
            report_str: Text string with the contents of a Berkeley Lab WINDOW
                glazing system report (.txt file).
            position: A ladybug_geometry Plane or Point3D for positioning.
                (Default: None).
            orientation: Text string for orientation ('Up', 'Down', 'Left', 'Right').
                (Default: 'Up').
            system_height: A positive number for the system height in mm.
                (Default: 150).
            spacer_height: A non-negative number for the spacer height in mm.
                (Default: 12.7).
            fill_spacers: Boolean for whether to fill spacers with Shapes.
                (Default: False).
            edge_of_glass_dim: A positive number for edge of glass dimension in mm.
                (Default: 63.5).
            sight_line_to_glass_edge: A non-negative number for sight line to
                glass edge dimension in mm. (Default: 12.7).
            identifier: Optional UUID string for the WindowSystem. (Default: None).
        """
        lines = report_str.splitlines()
        sys_name = None
        unit_factor = 25.4  # default inches -> mm
        in_layers = False
        thicknesses = []
        names = []

        for line in lines:
            stripped = line.strip()
            if stripped.startswith('Name') and ':' in stripped and sys_name is None:
                sys_name = stripped.split(':', 1)[1].strip()
            elif 'ID' in line and 'Name' in line and 'D(' in line:
                if 'D(mm)' in line:
                    unit_factor = 1.0
                else:
                    unit_factor = 25.4
            elif stripped == 'Outside':
                in_layers = True
            elif stripped == 'Inside':
                break
            elif in_layers and stripped:
                match = re.match(r'^\s*\d+\s+(.*?)#?(\d*\.\d+)\s', line)
                if match:
                    names.append(match.group(1).strip())
                    thicknesses.append(float(match.group(2)) * unit_factor)

        assert len(thicknesses) >= 1, \
            'Failed to parse any glazing layers from WINDOW report.'
        win_sys = cls(
            layer_thicknesses=thicknesses,
            layer_identifiers=None,
            position=position,
            orientation=orientation,
            system_height=system_height,
            spacer_height=spacer_height,
            fill_spacers=fill_spacers,
            edge_of_glass_dim=edge_of_glass_dim,
            sight_line_to_glass_edge=sight_line_to_glass_edge,
            identifier=identifier
        )
        win_sys.layer_names = names
        if sys_name:
            win_sys.display_name = sys_name
        win_sys.properties.apply_properties_from_window_report(report_str)
        return win_sys

    @classmethod
    def from_idf(
            cls, idf_str, position=None, orientation='Up', system_height=150,
            spacer_height=12.7, fill_spacers=False, edge_of_glass_dim=63.5,
            sight_line_to_glass_edge=12.7, identifier=None):
        """Initialize a WindowSystem from an EnergyPlus IDF string.

        Note that the resulting WindowSystem will always be in mm units and
        so if you are working in different units, you will need to
        scale the window system after creation. This can be done easily
        with the convert_to_units() method.

        Args:
            idf_str: Text string with the contents of an IDF glazing system
                file (.idf file).
            position: A ladybug_geometry Plane or Point3D for positioning.
                (Default: None).
            orientation: Text string for orientation ('Up', 'Down', 'Left', 'Right').
                (Default: 'Up').
            system_height: A positive number for the system height in mm.
                (Default: 150).
            spacer_height: A non-negative number for the spacer height in mm.
                (Default: 12.7).
            fill_spacers: Boolean for whether to fill spacers with Shapes.
                (Default: False).
            edge_of_glass_dim: A positive number for edge of glass dimension in mm.
                (Default: 63.5).
            sight_line_to_glass_edge: A non-negative number for sight line to
                glass edge dimension in mm. (Default: 12.7).
            identifier: Optional UUID string for the WindowSystem. (Default: None).
        """
        # strip comments and split into IDF objects
        clean_lines = [re.sub(r'!.*', '', line) for line in idf_str.splitlines()]
        clean_text = ' '.join(clean_lines)
        objects = [obj.strip() for obj in clean_text.split(';') if obj.strip()]

        materials = {}
        const_name = None
        layer_names = []

        for obj in objects:
            fields = [f.strip() for f in obj.split(',')]
            obj_type = fields[0].upper()
            if obj_type == 'WINDOWMATERIAL:GLAZING':
                materials[fields[1]] = float(fields[4]) * 1000.0
            elif obj_type in ('WINDOWMATERIAL:GAS', 'WINDOWMATERIAL:GASMIXTURE'):
                materials[fields[1]] = float(fields[2]) * 1000.0
            elif obj_type == 'CONSTRUCTION':
                const_name = fields[1]
                layer_names = [f for f in fields[2:] if f]

        assert len(layer_names) >= 1, \
            'Failed to parse CONSTRUCTION layers from IDF string.'
        thicknesses = []
        for name in layer_names:
            assert name in materials, \
                'Material "{}" in CONSTRUCTION not found in IDF materials.'.format(name)
            thicknesses.append(materials[name])

        win_sys = cls(
            layer_thicknesses=thicknesses,
            layer_identifiers=None,
            position=position,
            orientation=orientation,
            system_height=system_height,
            spacer_height=spacer_height,
            fill_spacers=fill_spacers,
            edge_of_glass_dim=edge_of_glass_dim,
            sight_line_to_glass_edge=sight_line_to_glass_edge,
            identifier=identifier
        )
        win_sys.layer_names = layer_names
        if const_name:
            win_sys.display_name = const_name
        win_sys.properties.apply_properties_from_idf(idf_str)
        return win_sys

    @property
    def layer_thicknesses(self):
        """Get a tuple of positive floats for the thickness of each layer."""
        return self._layer_thicknesses

    @property
    def layer_identifiers(self):
        """Get or set a tuple of UUID identifiers aligning with layer_thicknesses."""
        return self._layer_identifiers

    @layer_identifiers.setter
    def layer_identifiers(self, value):
        if value is None:
            self._layer_identifiers = tuple(
                str(uuid.uuid4()) for _ in self._layer_thicknesses
            )
        else:
            ids = tuple(valid_uuid(v, 'layer_identifier') for v in value)
            assert len(ids) == len(self._layer_thicknesses), \
                'Length of layer_identifiers ({}) must match layer_thicknesses ({}).' \
                .format(len(ids), len(self._layer_thicknesses))
            self._layer_identifiers = ids

    @property
    def layer_names(self):
        """Get or set a tuple of text strings for the name of each layer."""
        if self._layer_names is None:
            return self._layer_identifiers
        return self._layer_names

    @layer_names.setter
    def layer_names(self, value):
        if value is None:
            self._layer_names = None
        else:
            names = tuple(str(v) for v in value)
            assert len(names) == len(self._layer_thicknesses), \
                'Length of layer_names ({}) must match layer_thicknesses ({}).' \
                .format(len(names), len(self._layer_thicknesses))
            self._layer_names = names

    @property
    def position(self):
        """Get or set a ladybug_geometry Plane positioning the WindowSystem."""
        return self._position

    @position.setter
    def position(self, value):
        if value is None:
            self._position = Plane()
        elif isinstance(value, Point3D):
            self._position = Plane(Vector3D(0, 0, 1), value)
        else:
            assert isinstance(value, Plane), \
                'Expected ladybug_geometry Plane or Point3D for position. Got {}.' \
                .format(type(value))
            self._position = value

    @property
    def orientation(self):
        """Get or set text for the orientation ('Up', 'Down', 'Left', 'Right')."""
        return self._orientation

    @orientation.setter
    def orientation(self, value):
        assert value in self.ORIENTATIONS, \
            'Invalid orientation "{}". Must be one of: {}.'.format(
                value, ', '.join(self.ORIENTATIONS))
        self._orientation = value

    @property
    def system_height(self):
        """Get or set a positive number for the height exclusive of the spacer."""
        return self._system_height

    @system_height.setter
    def system_height(self, value):
        self._system_height = float_in_range_excl(
            value, 0, input_name='system_height'
        )

    @property
    def spacer_height(self):
        """Get or set a non-negative number for the spacer height."""
        return self._spacer_height

    @spacer_height.setter
    def spacer_height(self, value):
        self._spacer_height = float_positive(value, input_name='spacer_height')

    @property
    def total_height(self):
        """Get the total height of the glazing system including the spacer."""
        return self._system_height + self._spacer_height

    @property
    def fill_spacers(self):
        """Get or set a boolean for whether spacers are filled with Shapes."""
        return self._fill_spacers

    @fill_spacers.setter
    def fill_spacers(self, value):
        self._fill_spacers = bool(value)

    @property
    def edge_of_glass_dim(self):
        """Get or set a positive number for the edge of glass dimension."""
        return self._edge_of_glass_dim

    @edge_of_glass_dim.setter
    def edge_of_glass_dim(self, value):
        self._edge_of_glass_dim = float_in_range_excl(
            value, 0, input_name='edge_of_glass_dim'
        )

    @property
    def sight_line_to_glass_edge(self):
        """Get or set a non-negative number for sight line to glass edge."""
        return self._sight_line_to_glass_edge

    @sight_line_to_glass_edge.setter
    def sight_line_to_glass_edge(self, value):
        self._sight_line_to_glass_edge = float_positive(
            value, input_name='sight_line_to_glass_edge'
        )

    @property
    def glass_shapes(self):
        """Get a list of Shape objects representing only the glass layers."""
        return [
            self._build_layer_shape(i)
            for i in range(0, len(self._layer_thicknesses), 2)
        ]

    @property
    def gap_shapes(self):
        """Get a list of Shape objects representing only the gas gap layers."""
        return [
            self._build_layer_shape(i)
            for i in range(1, len(self._layer_thicknesses), 2)
        ]

    @property
    def spacer_shapes(self):
        """Get a list of Shape objects representing only the spacers."""
        if not self._fill_spacers or self._spacer_height == 0 or \
                len(self._layer_thicknesses) == 1:
            return []
        return [
            self._build_spacer_shape(i)
            for i in range(1, len(self._layer_thicknesses), 2)
        ]

    @property
    def shapes(self):
        """Get all Shape objects from outer-most to inner-most, then spacers."""
        layer_shapes = [
            self._build_layer_shape(i)
            for i in range(len(self._layer_thicknesses))
        ]
        return layer_shapes + self.spacer_shapes

    @property
    def exterior_boundaries(self):
        """Get a list with a single Boundary along the exterior edge of outer glass."""
        h = self.total_height
        ori = self._orientation
        if ori == 'Up':
            p1, p2 = Point2D(0, 0), Point2D(0, h)
        elif ori == 'Down':
            p1, p2 = Point2D(0, 0), Point2D(0, -h)
        elif ori == 'Left':
            p1, p2 = Point2D(0, 0), Point2D(h, 0)
        else:  # Right
            p1, p2 = Point2D(0, 0), Point2D(-h, 0)

        seg = LineSegment3D.from_end_points(
            self._position.xy_to_xyz(p1), self._position.xy_to_xyz(p2)
        )
        bound = Boundary((seg,))
        bound.display_name = 'Exterior of Window'
        bounds = [bound]
        self.properties.apply_properties_to_exterior_boundaries(bounds)
        return bounds

    @property
    def interior_boundaries(self):
        """Get a list of two Boundary objects along the interior edge of inner glass."""
        h = self.total_height
        total_t = sum(self._layer_thicknesses)
        sight = self._sight_line_to_glass_edge
        eog = self._edge_of_glass_dim
        ori = self._orientation

        if ori == 'Up':
            x = total_t
            d1 = sight
            d2 = min(sight + eog, h)
            pts1 = (Point2D(x, d1), Point2D(x, d2))
            pts2 = (Point2D(x, d2), Point2D(x, h))
        elif ori == 'Down':
            x = total_t
            d1 = -sight
            d2 = max(-sight - eog, -h)
            pts1 = (Point2D(x, d1), Point2D(x, d2))
            pts2 = (Point2D(x, d2), Point2D(x, -h))
        elif ori == 'Left':
            y = -total_t
            d1 = sight
            d2 = min(sight + eog, h)
            pts1 = (Point2D(d1, y), Point2D(d2, y))
            pts2 = (Point2D(d2, y), Point2D(h, y))
        else:  # Right
            y = -total_t
            d1 = -sight
            d2 = max(-sight - eog, -h)
            pts1 = (Point2D(d1, y), Point2D(d2, y))
            pts2 = (Point2D(d2, y), Point2D(-h, y))

        seg1 = LineSegment3D.from_end_points(
            self._position.xy_to_xyz(pts1[0]), self._position.xy_to_xyz(pts1[1])
        )
        bound1 = Boundary((seg1,))
        bound1.display_name = 'Interior Edge of Glass'

        seg2 = LineSegment3D.from_end_points(
            self._position.xy_to_xyz(pts2[0]), self._position.xy_to_xyz(pts2[1])
        )
        bound2 = Boundary((seg2,))
        bound2.display_name = 'Interior Center of Glass'
        bounds = [bound1, bound2]
        self.properties.apply_properties_to_interior_boundaries(bounds)
        return bounds

    @property
    def glazing_cavity_boundaries(self):
        """Get a list of Boundary objects outlining each gas gap cavity."""
        bounds = []
        for i, gap_shape in enumerate(self.gap_shapes):
            for j, seg in enumerate(gap_shape.geometry.boundary_segments):
                bound = Boundary((seg,))
                bound._parent = self
                bound.display_name = 'Glazing Cavity Surface - Gap{}: Edge{}'.format(i+1, j+1)
                bounds.append(bound)
        self.properties.apply_properties_to_cavity_boundaries(bounds)
        return bounds

    @property
    def boundaries(self):
        """Get all Boundary objects ordered as exterior, interior, cavities."""
        return self.exterior_boundaries + self.interior_boundaries + \
            self.glazing_cavity_boundaries

    def move(self, moving_vec):
        """Move this WindowSystem along a vector.

        Args:
            moving_vec: A ladybug_geometry Vector3D with the direction and distance
                to move the window system.
        """
        self._position = self._position.move(moving_vec)
        self.properties.move(moving_vec)

    def rotate(self, axis, angle, origin):
        """Rotate this WindowSystem by a certain angle around an axis and origin.

        Args:
            axis: A ladybug_geometry Vector3D axis representing the axis of rotation.
            angle: An angle for rotation in degrees.
            origin: A ladybug_geometry Point3D for the origin around which the
                object will be rotated.
        """
        self._position = self._position.rotate(axis, math.radians(angle), origin)
        self.properties.rotate(axis, angle, origin)

    def rotate_xy(self, angle, origin):
        """Rotate this WindowSystem counterclockwise in the world XY plane.

        Args:
            angle: An angle in degrees.
            origin: A ladybug_geometry Point3D for the origin around which the
                object will be rotated.
        """
        self._position = self._position.rotate_xy(math.radians(angle), origin)
        self.properties.rotate_xy(angle, origin)

    def scale(self, factor, origin=None):
        """Scale this WindowSystem by a factor from an origin point.

        Args:
            factor: A number representing how much the object should be scaled.
            origin: A ladybug_geometry Point3D representing the origin from which
                to scale. If None, it will be scaled from the World origin (0, 0, 0).
        """
        self._position = self._position.scale(factor, origin)
        self._layer_thicknesses = tuple(t * factor for t in self._layer_thicknesses)
        self._system_height = self._system_height * factor
        self._spacer_height = self._spacer_height * factor
        self._edge_of_glass_dim = self._edge_of_glass_dim * factor
        self._sight_line_to_glass_edge = self._sight_line_to_glass_edge * factor
        self.properties.scale(factor, origin)

    def convert_to_units(self, target_units, current_units='Millimeters'):
        """Convert all of the geometry in this WindowSystem to certain units.

        This involves scaling the geometry, using the position as the origin
        to ensure the window stays in the same location.

        Args:
            target_units: Text for the units to which the WindowSystem geometry
                should be converted. Choose from the following:

                * Millimeters
                * Inches
                * Centimeters
                * Meters
                * Feet

            current_units: Text for the units the WindowSystem is currently in.
                (Default: Millimeters).
        """
        if current_units != target_units:
            scale_fac1 = conversion_factor_to_meters(current_units)
            scale_fac2 = conversion_factor_to_meters(target_units)
            scale_fac = scale_fac1 / scale_fac2
            self.scale(scale_fac, self.position.o)

    def to_dict(self, abridged=False, included_prop=None):
        """Return WindowSystem as a dictionary.

        Args:
            abridged: Boolean to note whether the extension properties of the
                object should be included in detail (False) or just referenced
                by identifier (True). (Default: False).
            included_prop: List of properties to filter keys that must be included
                in output dictionary.
        """
        base = {'type': 'WindowSystem'}
        base['identifier'] = self.identifier
        base['layer_thicknesses'] = list(self._layer_thicknesses)
        base['layer_identifiers'] = list(self._layer_identifiers)
        base['position'] = self._position.to_dict()
        base['orientation'] = self._orientation
        base['system_height'] = self._system_height
        base['spacer_height'] = self._spacer_height
        base['fill_spacers'] = self._fill_spacers
        base['edge_of_glass_dim'] = self._edge_of_glass_dim
        base['sight_line_to_glass_edge'] = self._sight_line_to_glass_edge
        if self._layer_names is not None:
            base['layer_names'] = list(self._layer_names)
        base['properties'] = self.properties.to_dict(abridged, included_prop)
        if self._display_name is not None:
            base['display_name'] = self.display_name
        if self.user_data is not None:
            base['user_data'] = self.user_data
        return base

    def _rect_face(self, x_min, x_max, y_min, y_max):
        """Create a rectangular Face3D in the WindowSystem position plane."""
        pts_2d = (
            Point2D(x_min, y_min),
            Point2D(x_max, y_min),
            Point2D(x_max, y_max),
            Point2D(x_min, y_max)
        )
        pts_3d = tuple(self._position.xy_to_xyz(pt) for pt in pts_2d)
        return Face3D(pts_3d, self._position)

    def _layer_rect_coords(self, index, is_spacer=False):
        """Get (x_min, x_max, y_min, y_max) for a layer or spacer at index."""
        cum_t = sum(self._layer_thicknesses[:index])
        t = self._layer_thicknesses[index]
        h = self.total_height
        sh = self._spacer_height if index % 2 == 1 else 0
        ori = self._orientation

        if ori == 'Up':
            x1, x2 = cum_t, cum_t + t
            y1, y2 = (0, sh) if is_spacer else (sh, h)
        elif ori == 'Down':
            x1, x2 = cum_t, cum_t + t
            y1, y2 = (-sh, 0) if is_spacer else (-h, -sh)
        elif ori == 'Left':
            y1, y2 = -(cum_t + t), -cum_t
            x1, x2 = (0, sh) if is_spacer else (sh, h)
        else:  # Right
            y1, y2 = -(cum_t + t), -cum_t
            x1, x2 = (-sh, 0) if is_spacer else (-h, -sh)
        return x1, x2, y1, y2

    def _build_layer_shape(self, index):
        """Build a Shape for the glass or gap layer at index."""
        face = self._rect_face(*self._layer_rect_coords(index, is_spacer=False))
        shape = Shape(face, self._layer_identifiers[index])
        if self._layer_names is not None:
            shape.display_name = self._layer_names[index]
        shape._parent = self
        self.properties.apply_properties_to_shape(shape, index)
        return shape

    def _build_spacer_shape(self, index):
        """Build a Shape for the spacer at gas gap index."""
        face = self._rect_face(*self._layer_rect_coords(index, is_spacer=True))
        shape = Shape(face)
        shape._parent = self
        self.properties.apply_properties_to_shape(shape, index)
        return shape

    def __copy__(self):
        new_obj = WindowSystem(
            self._layer_thicknesses, self._layer_identifiers, self._position,
            self._orientation, self._system_height, self._spacer_height,
            self._fill_spacers, self._edge_of_glass_dim,
            self._sight_line_to_glass_edge, self.identifier
        )
        new_obj._layer_names = self._layer_names
        new_obj._display_name = self._display_name
        new_obj._user_data = None if self.user_data is None else self.user_data.copy()
        new_obj._properties._duplicate_extension_attr(self._properties)
        return new_obj

    def __repr__(self):
        return 'WindowSystem: %s' % self.display_name
