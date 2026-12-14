from esgvoc.api.data_descriptors.data_descriptor import PatternTermDataDescriptor


class Regex(PatternTermDataDescriptor):
    """
    Generic term defined by a regular expression

    Examples: "cc_by_4.0", "cmip6-terms-of-use", "time_unit", "freetext"

    Used by projects for values that are not taken from a closed list
    but must match a pattern (e.g. license statements, time units, free text).
    """
