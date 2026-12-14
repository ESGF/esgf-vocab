from esgvoc.api.data_descriptors.data_descriptor import PatternTermDataDescriptor


class Date(PatternTermDataDescriptor):
    """
    Date, defined by a regular expression

    The accepted date format is given by the regular expression of each term.
    See also :py:class:`DirectoryDate` for the date included in data paths.
    """
