from esgvoc.api.data_descriptors.data_descriptor import PlainTermDataDescriptor


class ComponentType(PlainTermDataDescriptor):
    """
    Type of a model component (EMD v1.0 Section 7.1)

    Examples: "atmosphere", "ocean", "sea_ice", "land_surface", "AOGCM"

    Identifies the part of the Earth system (or the kind of model)
    that a model component represents.
    """
