from esgvoc.api.data_descriptors.data_descriptor import PlainTermDataDescriptor


class VerticalCoordinate(PlainTermDataDescriptor):
    """
    Coordinate type of a vertical grid (EMD v1.0 Section 7.11)

    Examples: "air_pressure", "height", "depth", "atmosphere_hybrid_sigma_pressure_coordinate"

    The coordinate types are CF standard names
    (or CF parametric vertical coordinates), except "z*".
    """
