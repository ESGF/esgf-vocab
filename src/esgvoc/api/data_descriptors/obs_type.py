from esgvoc.api.data_descriptors.data_descriptor import PlainTermDataDescriptor


class ObsType(PlainTermDataDescriptor):
    """
    Type of observational dataset

    Examples: "insitu", "gridded_insitu", "satellite_retrieval", "reanalysis"

    Describes how an observational dataset was produced
    (e.g. site measurements, gridded in-situ measurements, satellite retrievals, reanalysis).
    Used by observational projects such as obs4MIPs.
    """
