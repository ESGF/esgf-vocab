from esgvoc.api.data_descriptors.data_descriptor import PatternTermDataDescriptor


class CitationUrl(PatternTermDataDescriptor):
    """
    URL of the citation page of the dataset

    Examples: "http://cera-www.dkrz.de/WDCC/meta/CMIP6/CMIP6.CMIP.IPSL.IPSL-CM6A-LR.historical"

    Defined by a regular expression.
    """
