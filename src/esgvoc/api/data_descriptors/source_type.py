from esgvoc.api.data_descriptors.data_descriptor import PlainTermDataDescriptor


class SourceType(PlainTermDataDescriptor):
    """
    Type of model configuration used to produce the dataset

    Examples: "AOGCM", "AGCM", "AER", "BGC", "CHEM"

    The terms identify the model components that were active in the simulation
    (e.g. a coupled atmosphere-ocean model, interactive aerosols, biogeochemistry).
    A dataset can combine several source types (e.g. "AOGCM AER BGC").
    """
