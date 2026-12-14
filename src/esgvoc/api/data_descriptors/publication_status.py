from esgvoc.api.data_descriptors.data_descriptor import PlainTermDataDescriptor


class PublicationStatus(PlainTermDataDescriptor):
    """
    Publication status of a dataset on ESGF

    Examples: "published", "in_publishing_queue", "retracted", "abandoned"

    Tracks the life cycle of a dataset,
    from its registration to its publication (or retraction).
    """
