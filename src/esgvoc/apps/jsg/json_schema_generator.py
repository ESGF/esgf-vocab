import json
from dataclasses import dataclass
from itertools import combinations, product
from pathlib import Path
from typing import Sequence

from jinja2 import Environment, FileSystemLoader
from sqlmodel import Session

from esgvoc.api import projects
from esgvoc.api.project_specs import CatalogProperty, LinkProperty
from esgvoc.core.constants import COMPOSITE_REQUIRED_KEY, DRS_SPECS_JSON_KEY, PATTERN_JSON_KEY
from esgvoc.core.service.user_state import UserState
from esgvoc.core.db.models.project import PCollection, PTerm, TermKind
from esgvoc.core.db.models.universe import UTerm
from esgvoc.core.exceptions import EsgvocException, EsgvocNotFoundError, EsgvocNotImplementedError, EsgvocValueError

KEY_SEPARATOR = ":"
TEMPLATE_DIR_NAME = "templates"
TEMPLATE_DIR_PATH = Path(__file__).parent.joinpath(TEMPLATE_DIR_NAME)
TEMPLATE_FILE_NAME = "template.jinja"
JSON_INDENTATION = 2


@dataclass
class _CatalogProperty:
    field_name: str
    field_value: dict
    is_required: bool


@dataclass
class _LinkProperty:
    """Processed link property ready for template rendering."""

    rel: str
    is_required: bool
    href_pattern: str | None
    title_const: str | None
    type_constraint: dict | None

    @property
    def has_constraints(self) -> bool:
        """Check if this link has any validation constraints beyond rel."""
        return self.href_pattern is not None or self.title_const is not None or self.type_constraint is not None


def _process_link_property(link_prop: LinkProperty) -> _LinkProperty:
    """Transform a LinkProperty into template-ready format."""
    # Process link_type: string → const, dict with enum → enum
    type_constraint = None
    if link_prop.link_type is not None:
        if isinstance(link_prop.link_type, str):
            type_constraint = {"const": link_prop.link_type}
        elif isinstance(link_prop.link_type, dict) and "enum" in link_prop.link_type:
            type_constraint = {"enum": link_prop.link_type["enum"]}

    return _LinkProperty(
        rel=link_prop.rel,
        is_required=link_prop.is_required,
        href_pattern=link_prop.link_pattern,
        title_const=link_prop.title,
        type_constraint=type_constraint,
    )


def _process_col_plain_terms(collection: PCollection, source_collection_key: str) -> tuple[str, list[str]]:
    property_values: set[str] = set()
    for term in collection.terms:
        property_key, value = _process_plain_term(term, source_collection_key)
        values = value if isinstance(value, list) else [value]
        for item in values:
            if item is None:
                continue
            if not isinstance(item, str):
                raise EsgvocValueError(
                    f"Expected a string in '{source_collection_key}' "
                    f"for term '{term.id}', got {type(item).__name__}"
                )
            property_values.add(item)
    return property_key, sorted(property_values)  # type: ignore


def _process_plain_term(term: PTerm, source_collection_key: str) -> tuple[str, list[str] | None]:
    if source_collection_key in term.specs:
        property_value = term.specs[source_collection_key]
    else:
        raise EsgvocNotFoundError(
            f"missing key {source_collection_key} for term {term.id} in " + f"collection {term.collection.id}"
        )
    # A JSON schema enum is always an array.
    if property_value is not None and not isinstance(property_value, list):
        property_value = [property_value]
    return "enum", property_value


def _process_col_composite_terms(
    collection: PCollection, project_session: Session
) -> tuple[str, list[str | dict], bool]:
    result: list[str | dict] = list()
    property_key = ""
    has_pattern = False
    for term in collection.terms:
        property_key, property_value, _has_pattern = _process_composite_term(term, project_session)
        if isinstance(property_value, list):
            result.extend(property_value)
        else:
            result.append(property_value)
        has_pattern |= _has_pattern
    return property_key, result, has_pattern


def _inner_process_composite_term(
    resolved_term: UTerm | PTerm, project_session: Session
) -> tuple[str | list, bool]:
    is_pattern = False
    match resolved_term.kind:
        case TermKind.PLAIN:
            result = resolved_term.specs[DRS_SPECS_JSON_KEY]
        case TermKind.PATTERN:
            result = resolved_term.specs[PATTERN_JSON_KEY].replace("^", "").replace("$", "")
            is_pattern = True
        case TermKind.COMPOSITE:
            _, result, is_pattern = _process_composite_term(resolved_term, project_session)
        case _:
            msg = f"unsupported term kind '{resolved_term.kind}'"
            raise EsgvocNotImplementedError(msg)
    return result, is_pattern


def _accumulate_resolved_part(
    resolved_part: list, resolved_term: UTerm | PTerm, project_session: Session
) -> bool:
    tmp, has_pattern = _inner_process_composite_term(resolved_term, project_session)
    if isinstance(tmp, list):
        resolved_part.extend(tmp)
    else:
        resolved_part.append(tmp)
    return has_pattern


def _generate_combinations(items_parts: list[list], required_parts: list[bool]) -> list[list]:
    number_of_parts = len(items_parts)
    required_indexes = {index for index, required in enumerate(required_parts) if required}
    result = list()
    # Generate all the combination of item lists.
    # Some optional list may or may not be included.
    for r in range(1, number_of_parts + 1):
        # According to the doc, combination respect the list order.
        for index_subset in combinations(range(number_of_parts), r):
            # Only keep combinations with the required item lists.
            if required_indexes.issubset(index_subset):
                result.append([items_parts[index] for index in index_subset])
    return result


def _process_composite_term(
    term: UTerm | PTerm, project_session: Session
) -> tuple[str, list[str | dict], bool]:
    items_parts: list[list[str]] = list()
    required_parts: list[bool] = list()
    separator, parts = projects._get_composite_term_separator_parts(term)
    has_pattern = False
    for part in parts:
        resolved_term = projects._resolve_composite_term_part(part, project_session)
        resolved_part = list()
        if isinstance(resolved_term, Sequence):
            for r_term in resolved_term:
                has_pattern |= _accumulate_resolved_part(resolved_part, r_term, project_session)
        else:
            has_pattern = _accumulate_resolved_part(resolved_part, resolved_term, project_session)
        items_parts.append(resolved_part)
        required_parts.append(part[COMPOSITE_REQUIRED_KEY])
    property_values: list[str | dict] = list()
    combinations = _generate_combinations(items_parts, required_parts)
    for combination in combinations:
        for product_result in product(*combination):
            # Patterns terms are meant to be validated individually.
            # So their regex are defined as a whole (begins by a ^, ends by a $).
            # As the pattern is a concatenation of plain or regex, multiple ^ and $ can exist.
            # The later, must be removed.
            tmp = separator.join(product_result)
            if has_pattern:
                tmp = f"^{tmp}$"
                tmp = {"pattern": tmp}
            property_values.append(tmp)
    property_key = "anyOf" if has_pattern else "enum"
    return property_key, property_values, has_pattern


def _process_col_pattern_terms(collection: PCollection) -> tuple[str, str | list[dict]]:
    if len(collection.terms) == 1:
        term = collection.terms[0]
        property_key, property_value = _process_pattern_term(term)
    else:
        property_key = "anyOf"
        property_value = list()
        for term in collection.terms:
            pkey, pvalue = _process_pattern_term(term)
            property_value.append({pkey: pvalue})
    return property_key, property_value


def _process_pattern_term(term: PTerm) -> tuple[str, str]:
    return "pattern", term.specs[PATTERN_JSON_KEY]


class CatalogPropertiesJsonTranslator:
    def __init__(self, project_id: str) -> None:
        self.project_id = project_id
        # Project session can't be None here.
        self.project_session: Session = projects._get_project_session_with_exception(project_id)
        self.collections: dict[str, PCollection] = dict()
        for collection in projects._get_all_collections_in_project(self.project_session):
            self.collections[collection.id] = collection

    def __exit__(self, exception_type, exception_value, exception_traceback):
        self.project_session.close()
        if exception_type is not None:
            raise exception_value
        return True

    def _translate_property_value(
        self, catalog_property: CatalogProperty
    ) -> tuple[str | None, str | list[str] | list[str | dict] | None]:
        property_key: str | None
        property_value: str | list[str] | list[str | dict] | None

        # Properties unrelated to collections of project.
        if catalog_property.source_collection is None:
            property_key = None
            property_value = None
        elif catalog_property.source_collection not in self.collections:
            raise EsgvocNotFoundError(f"collection '{catalog_property.source_collection}' is not found")
        else:
            if catalog_property.source_collection_key is None:
                source_collection_key = DRS_SPECS_JSON_KEY
            else:
                source_collection_key = catalog_property.source_collection_key
            # An explicit key (e.g. description) is read from the terms as is,
            # whatever their kind: pattern and composite terms only define
            # their own value through regex and drs_name.
            reads_term_key = source_collection_key not in (DRS_SPECS_JSON_KEY, PATTERN_JSON_KEY)

            if catalog_property.source_collection_term is None:
                collection = self.collections[catalog_property.source_collection]
                term_kind = TermKind.PLAIN if reads_term_key else collection.term_kind
                match term_kind:
                    case TermKind.PLAIN:
                        property_key, property_value = _process_col_plain_terms(
                            collection=collection, source_collection_key=source_collection_key
                        )
                    case TermKind.COMPOSITE:
                        property_key, property_value, _ = _process_col_composite_terms(
                            collection=collection,
                            project_session=self.project_session,
                        )
                    case TermKind.PATTERN:
                        property_key, property_value = _process_col_pattern_terms(collection)
                    case _:
                        msg = f"unsupported term kind '{term_kind}'"
                        raise EsgvocNotImplementedError(msg)
            else:
                pterm_found = projects._get_term_in_collection(
                    session=self.project_session,
                    collection_id=catalog_property.source_collection,
                    term_id=catalog_property.source_collection_term,
                )
                if pterm_found is None:
                    raise EsgvocValueError(
                        f"term '{catalog_property.source_collection_term}' is not "
                        + f"found in collection '{catalog_property.source_collection}'"
                    )
                term_kind = TermKind.PLAIN if reads_term_key else pterm_found.kind
                match term_kind:
                    case TermKind.PLAIN:
                        property_key, property_value = _process_plain_term(
                            term=pterm_found, source_collection_key=source_collection_key
                        )
                    case TermKind.COMPOSITE:
                        property_key, property_value, _ = _process_composite_term(
                            term=pterm_found,
                            project_session=self.project_session,
                        )
                    case TermKind.PATTERN:
                        property_key, property_value = _process_pattern_term(term=pterm_found)
                    case _:
                        msg = f"unsupported term kind '{term_kind}'"
                        raise EsgvocNotImplementedError(msg)
        return property_key, property_value

    def translate_property(self, catalog_property: CatalogProperty) -> _CatalogProperty:
        property_key, property_value = self._translate_property_value(catalog_property)
        field_value = dict()
        if "array" in catalog_property.catalog_field_value_type:
            field_value["type"] = "array"
            root_property = dict()
            field_value["items"] = root_property
            root_property["type"] = catalog_property.catalog_field_value_type.split("_")[0]
            root_property["minItems"] = 1
        else:
            field_value["type"] = catalog_property.catalog_field_value_type
            root_property = field_value
            if "string" in catalog_property.catalog_field_value_type and catalog_property.source_collection is None:
                root_property["maxLength"] = 1064

        if (property_key is not None) and (property_value is not None):
            root_property[property_key] = property_value

        if catalog_property.catalog_field_name is None:
            attribute_name = catalog_property.source_collection
        else:
            attribute_name = catalog_property.catalog_field_name
        field_name = CatalogPropertiesJsonTranslator._translate_field_name(self.project_id, attribute_name)
        return _CatalogProperty(
            field_name=field_name, field_value=field_value, is_required=catalog_property.is_required
        )

    @staticmethod
    def _translate_field_name(project_id: str, attribute_name) -> str:
        return f"{project_id}{KEY_SEPARATOR}{attribute_name}"


def _merge_field_values(left: dict, right: dict) -> dict:
    if left.get("type") != right.get("type"):
        raise EsgvocValueError("Cannot merge different JSON types")
    if left.keys() != right.keys():
        raise EsgvocValueError("Cannot merge different constraint keywords")
    if left == right:
        return left
    # Array fields: merge the constraints of their items.
    if left.get("type") == "array":
        left_constraints = {k: v for k, v in left.items() if k != "items"}
        right_constraints = {k: v for k, v in right.items() if k != "items"}
        if left_constraints != right_constraints:
            raise EsgvocValueError("Cannot merge different array constraints")
        return {
            **left_constraints,
            "items": _merge_field_values(left["items"], right["items"]),
        }
    # Keep a single enum when only its values differ.
    if "enum" in left:
        left_constraints = {k: v for k, v in left.items() if k != "enum"}
        right_constraints = {k: v for k, v in right.items() if k != "enum"}

        if left_constraints == right_constraints:
            values = list(left["enum"])
            for value in right["enum"]:
                if value not in values:
                    values.append(value)

            return {**left_constraints, "enum": values}
    # General case: accept either definition.
    return {
        "type": left["type"],
        "anyOf": [
            {k: v for k, v in left.items() if k != "type"},
            {k: v for k, v in right.items() if k != "type"},
        ],
    }


def _catalog_properties_json_processor(
    property_translator: CatalogPropertiesJsonTranslator, properties: list[CatalogProperty]
) -> list[_CatalogProperty]:
    grouped: dict[str, list[_CatalogProperty]] = {}
    for spec in properties:
        prop = property_translator.translate_property(spec)
        grouped.setdefault(prop.field_name, []).append(prop)
    result = []
    for name, definitions in grouped.items():
        first = definitions[0]
        merged_value = first.field_value
        for current in definitions[1:]:
            # Check the compatibility with the first definition.
            try:
                checked_value = _merge_field_values(first.field_value, current.field_value)
            except EsgvocValueError as e:
                raise EsgvocValueError(f"cannot merge the definitions of '{name}': {e}") from e
            # Merge the alternatives without comparing their transformed forms.
            if merged_value == first.field_value:
                merged_value = checked_value
            else:
                merged_value = {
                    "type": first.field_value["type"],
                    "anyOf": [
                        definition.field_value for definition in definitions
                    ],
                }
                break
        result.append(
            _CatalogProperty(
                field_name=name,
                field_value=merged_value,
                is_required=any(prop.is_required for prop in definitions),
            )
        )

    return result


def generate_json_schema(project_id: str) -> dict:
    """
    Generate json schema for the given project.

    :param project_id: The id of the given project.
    :type project_id: str
    :returns: The root node of a json schema.
    :rtype: dict
    :raises EsgvocValueError: On wrong information in catalog_specs.
    :raises EsgvocNotFoundError: On missing information in catalog_specs.
    :raises EsgvocNotImplementedError: On unexpected operations resulted in wrong information in catalog_specs).
    :raises EsgvocException: On json compliance error.
    """
    project_specs = projects.get_project(project_id)
    if project_specs is not None:
        catalog_specs = project_specs.catalog_specs
        if catalog_specs is not None:
            env = Environment(loader=FileSystemLoader(TEMPLATE_DIR_PATH))  # noqa: S701
            template = env.get_template(TEMPLATE_FILE_NAME)
            extension_specs = dict()
            for catalog_extension in catalog_specs.catalog_properties.extensions:
                catalog_extension_name = catalog_extension.name.replace("-", "_")
                extension_specs[f"{catalog_extension_name}_extension_version"] = catalog_extension.version
            # drs_dataset_id_regex = project_specs.drs_specs[DrsType.DATASET_ID].regex
            dataset_id_regex = catalog_specs.catalog_properties.regex_id
            title_regex = catalog_specs.catalog_properties.regex_title
            property_translator = CatalogPropertiesJsonTranslator(project_id)
            catalog_dataset_properties = _catalog_properties_json_processor(
                property_translator, catalog_specs.dataset_properties
            )

            catalog_file_properties = _catalog_properties_json_processor(
                property_translator, catalog_specs.file_properties
            )
            del property_translator

            # Process link properties
            catalog_link_properties = [
                _process_link_property(lp) for lp in catalog_specs.link_properties
            ]
            required_link_rels = [lp.rel for lp in catalog_specs.link_properties if lp.is_required]

            state = UserState.load()
            snapshot_version = state.get_active(project_id) or project_specs.version
            stac_version = snapshot_version if snapshot_version.startswith("v") else f"v{snapshot_version}"
            json_raw_str = template.render(
                project_id=project_specs.drs_name,
                catalog_version=stac_version,
                dataset_id_regex=dataset_id_regex,
                title_regex=title_regex,
                catalog_dataset_properties=catalog_dataset_properties,
                catalog_file_properties=catalog_file_properties,
                catalog_link_properties=catalog_link_properties,
                required_link_rels=required_link_rels,
                **extension_specs,
            )
            # Json compliance checking.
            try:
                result = json.loads(json_raw_str)
                return result
            except Exception as e:
                raise EsgvocException(f"JSON error: {e}. Dump raw:\n{json_raw_str}") from e
        else:
            raise EsgvocNotFoundError(f"catalog properties for the project '{project_id}' " + "are missing")
    else:
        raise EsgvocNotFoundError(f"unknown project '{project_id}'")

def get_schema_version(project_id: str) -> str:
    """
    Return the snapshot version used for the schema of the given project.

    :param project_id: The id of the given project.
    :type project_id: str
    :returns: The active snapshot version string (e.g. 'dev-latest', 'v1.2.1').
    :rtype: str
    :raises EsgvocNotFoundError: If the project or its catalog specs are not found.
    """
    project_specs = projects.get_project(project_id)
    if project_specs is not None:
        catalog_specs = project_specs.catalog_specs
        if catalog_specs is not None:
            state = UserState.load()
            version = state.get_active(project_id) or project_specs.version
            return version if version.startswith("v") else f"v{version}"
        else:
            raise EsgvocNotFoundError(
                f"catalog properties for the project '{project_id}' are missing"
            )
    else:
        raise EsgvocNotFoundError(f"unknown project '{project_id}'")

def pretty_print_json_node(obj: dict) -> str:
    """
    Serialize a dictionary into json format.

    :param obj: The dictionary.
    :type obj: dict
    :returns: a string that represents the dictionary in json format.
    :rtype: str
    """
    return json.dumps(obj, indent=JSON_INDENTATION)
