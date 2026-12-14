from esgvoc.api.data_descriptors.data_descriptor import PlainTermDataDescriptor


class HasAuxUnc(PlainTermDataDescriptor):
    """
    Whether auxiliary uncertainty information is provided with the dataset

    Examples: "TRUE", "FALSE"

    "TRUE" when additional files containing uncertainty information are provided.
    See :py:class:`AuxUncertaintyId` for the kind of uncertainty information.
    """
