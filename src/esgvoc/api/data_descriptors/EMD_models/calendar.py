from esgvoc.api.data_descriptors.data_descriptor import PlainTermDataDescriptor


class Calendar(PlainTermDataDescriptor):
    """
    Calendar defining which dates are permitted (EMD v1.0 Section 7.2)

    Examples: "standard", "proleptic_gregorian", "noleap", "360_day"

    The calendars are the ones defined by the CF conventions.
    """
