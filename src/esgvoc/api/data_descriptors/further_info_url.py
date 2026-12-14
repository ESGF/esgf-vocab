from esgvoc.api.data_descriptors.data_descriptor import PatternTermDataDescriptor


class FurtherInfoUrl(PatternTermDataDescriptor):
    """
    URL of a web page giving further information about the dataset

    Examples: "https://furtherinfo.es-doc.org/CMIP6.IPSL.IPSL-CM6A-LR.historical.none.r1i1p1f1"

    Defined by a regular expression,
    e.g. CMIP6 further info URLs point to the ES-DOC further info service.
    """
