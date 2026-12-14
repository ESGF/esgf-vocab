from esgvoc.api.data_descriptors.data_descriptor import PlainTermDataDescriptor


class SubExperiment(PlainTermDataDescriptor):
    """
    Sub-experiment of an experiment

    Examples: "none", "s1960", "s2015"

    Mostly used by decadal prediction experiments,
    where the sub-experiment identifies the initialisation date
    (e.g. "s1960" means initialised near the end of year 1960).
    "none" is used when the :py:class:`Experiment` has no sub-experiments.
    """
