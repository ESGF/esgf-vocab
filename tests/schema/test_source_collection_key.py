"""
Unit tests for catalog properties with an explicit source_collection_key
(e.g. obs4MIPs variant_info fed by the description of the variant_label
pattern terms, WCRP-ESMO/obs4MIPs_CVs#44).

No DB needed: the project collections and terms are stubbed.
"""

from types import SimpleNamespace

import pytest

from esgvoc.api import projects
from esgvoc.api.project_specs import CatalogProperty
from esgvoc.apps.jsg.json_schema_generator import CatalogPropertiesJsonTranslator
from esgvoc.core.db.models.project import TermKind
from esgvoc.core.exceptions import EsgvocNotFoundError


def _pattern_term(term_id: str, regex: str, description: str) -> SimpleNamespace:
    term = SimpleNamespace(
        id=term_id,
        kind=TermKind.PATTERN,
        specs={"id": term_id, "regex": regex, "description": description},
    )
    term.collection = SimpleNamespace(id="variant_label")
    return term


@pytest.fixture
def variant_label_terms() -> list[SimpleNamespace]:
    return [
        _pattern_term("be", "^BE$", "Best Estimate"),
        _pattern_term("rip", "^r\\d+i\\d+p\\d+$", "rip description"),
    ]


@pytest.fixture
def translator(variant_label_terms) -> CatalogPropertiesJsonTranslator:
    collection = SimpleNamespace(
        id="variant_label", term_kind=TermKind.PATTERN, terms=variant_label_terms
    )
    translator = CatalogPropertiesJsonTranslator.__new__(CatalogPropertiesJsonTranslator)
    translator.project_id = "obs4mips"
    translator.project_session = None
    translator.collections = {"variant_label": collection}
    return translator


def _property(**kwargs) -> CatalogProperty:
    return CatalogProperty(
        source_collection="variant_label",
        catalog_field_value_type="string",
        is_required=False,
        **kwargs,
    )


def test_pattern_collection_without_key_uses_regex(translator):
    prop = translator.translate_property(_property())
    assert prop.field_name == "obs4mips:variant_label"
    assert prop.field_value == {
        "type": "string",
        "anyOf": [{"pattern": "^BE$"}, {"pattern": "^r\\d+i\\d+p\\d+$"}],
    }


def test_pattern_collection_with_regex_key_uses_regex(translator):
    prop = translator.translate_property(_property(source_collection_key="regex"))
    assert "anyOf" in prop.field_value


def test_pattern_collection_with_key_uses_term_values(translator):
    prop = translator.translate_property(
        _property(catalog_field_name="variant_info", source_collection_key="description")
    )
    assert prop.field_name == "obs4mips:variant_info"
    assert prop.field_value == {"type": "string", "enum": ["Best Estimate", "rip description"]}


def test_pattern_term_with_key_uses_term_value(translator, variant_label_terms, monkeypatch):
    monkeypatch.setattr(projects, "_get_term_in_collection", lambda **_: variant_label_terms[0])
    prop = translator.translate_property(
        _property(source_collection_term="be", source_collection_key="description")
    )
    assert prop.field_value == {"type": "string", "enum": ["Best Estimate"]}


def test_pattern_collection_with_missing_key_raises(translator):
    with pytest.raises(EsgvocNotFoundError, match="missing key"):
        translator.translate_property(_property(source_collection_key="unknown"))
