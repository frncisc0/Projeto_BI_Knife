"""Relationship name matching must ignore accents, as Portuguese column names
are often typed with and without them in different files."""
import pandas as pd
import pytest

from app.analyzers.relationship_analyzer import _name_similarity, suggest_relationships


@pytest.mark.parametrize("column", ["indice_preco", "índice_preço", "Média_Nota", "média"])
def test_metric_columns_are_never_relationship_keys_with_or_without_accents(column):
    stores = pd.DataFrame({"loja": [f"L{i}" for i in range(1, 21)], column: range(1, 21)})
    sellers = pd.DataFrame({"vendedor": [f"V{i}" for i in range(1, 61)],
                            column: [1 + i % 20 for i in range(1, 61)]})
    relations = suggest_relationships({"lojas": stores, "vendedores": sellers}, [])
    assert [r for r in relations if r.source_column == column] == []


@pytest.mark.parametrize(("left", "right"), [("código_produto", "codigo_produto"), ("Região", "regiao")])
def test_names_differing_only_by_accents_are_identical(left, right):
    assert _name_similarity(left, right) == 1.0
