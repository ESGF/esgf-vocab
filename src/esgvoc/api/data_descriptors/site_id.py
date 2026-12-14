from esgvoc.api.data_descriptors.data_descriptor import PlainTermDataDescriptor


class SiteId(PlainTermDataDescriptor):
    """
    Identifier of an observation site

    Examples: "AR-SLu", "AT-Neu", "AT-WegenerNet-001"

    Used for site (in-situ) data.
    Each site also gives its location and coordinates (latitude, longitude).
    """
