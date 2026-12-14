from esgvoc.api.data_descriptors.data_descriptor import PlainTermDataDescriptor


class AuxUncertaintyId(PlainTermDataDescriptor):
    """
    Kind of auxiliary uncertainty information provided with the dataset

    Examples: "sd", "stderr", "lbnd", "ubnd", "nobs"

    Identifies the uncertainty measure (e.g. standard deviation, standard error,
    lower or upper bound, number of observations) stored in auxiliary files.
    Only relevant when :py:class:`HasAuxUnc` is "TRUE".
    """
