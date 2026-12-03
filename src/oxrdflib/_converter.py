from __future__ import annotations

from typing import cast

import pyoxigraph as ox
from rdflib import Graph
from rdflib.graph import DATASET_DEFAULT_GRAPH_ID
from rdflib.store import Store
from rdflib.term import BNode, Literal, Node, URIRef

from oxrdflib._type import _Quad, _Triple, _TriplePattern


def to_ox_graph_name(term: Graph | Node) -> ox.NamedNode | ox.BlankNode | ox.DefaultGraph:
    if isinstance(term, Graph):
        term = term.identifier
    if term == DATASET_DEFAULT_GRAPH_ID:
        return ox.DefaultGraph()
    return _to_ox_named_or_blank_node(term)


def to_ox_quad(quad: _Triple | _Quad, context: Graph | None = None) -> ox.Quad:
    if len(quad) == 4:
        s, p, o, context = quad
    else:
        s, p, o = quad
    return ox.Quad(
        _to_ox_named_or_blank_node(s),
        _to_ox_predicate(p),
        to_ox_term(o),
        to_ox_graph_name(context) if context is not None else None,
    )


def to_ox_quad_pattern(
    triple: _TriplePattern, context: Graph | None = None
) -> tuple[
    ox.NamedNode | ox.BlankNode | None,
    ox.NamedNode | None,
    ox.NamedNode | ox.BlankNode | ox.Literal | None,
    ox.NamedNode | ox.BlankNode | ox.DefaultGraph | None,
]:
    """Convert an rdflib quad pattern to an Oxigraph quad pattern."""
    (s, p, o) = triple
    return (
        _to_ox_named_or_blank_node(s) if s is not None else None,
        _to_ox_predicate(p) if p is not None else None,
        to_ox_term(o) if o is not None else None,
        to_ox_graph_name(context) if context is not None else None,
    )


def _to_ox_named_or_blank_node(term: Node) -> ox.NamedNode | ox.BlankNode:
    if isinstance(term, URIRef):
        return ox.NamedNode(term)
    if isinstance(term, BNode):
        return ox.BlankNode(term)
    if isinstance(term, Literal):
        raise TypeError(f"Expected an IRI or blank node, got {term!r}")
    raise ValueError(f"Unexpected rdflib term: {term!r}")


def _to_ox_predicate(term: Node) -> ox.NamedNode:
    if isinstance(term, URIRef):
        return ox.NamedNode(term)
    if isinstance(term, (BNode, Literal)):
        raise TypeError(f"Expected a predicate IRI, got {term!r}")
    raise ValueError(f"Unexpected rdflib term: {term!r}")


def to_ox_term(term: Node) -> ox.NamedNode | ox.BlankNode | ox.Literal:
    if isinstance(term, URIRef):
        return ox.NamedNode(term)
    if isinstance(term, BNode):
        return ox.BlankNode(term)
    if isinstance(term, Literal):
        return ox.Literal(
            term,
            language=term.language,
            datatype=ox.NamedNode(term.datatype) if term.datatype else None,
        )
    raise ValueError(f"Unexpected rdflib term: {term!r}")


def from_ox_graph_name(
    graph_name: ox.NamedNode | ox.BlankNode | ox.DefaultGraph,
    store: Store,
) -> Graph:
    if isinstance(graph_name, ox.NamedNode):
        return Graph(identifier=URIRef(graph_name.value), store=store)
    if isinstance(graph_name, ox.BlankNode):
        return Graph(identifier=BNode(graph_name.value), store=store)
    if isinstance(graph_name, ox.DefaultGraph):
        return Graph(identifier=DATASET_DEFAULT_GRAPH_ID, store=store)


def from_ox(
    term: ox.NamedNode | ox.BlankNode | ox.Literal | ox.Triple | None,
) -> URIRef | BNode | Literal | _Triple | None:
    if term is None:
        return None
    if isinstance(term, ox.NamedNode):
        return URIRef(term.value)
    if isinstance(term, ox.BlankNode):
        return BNode(term.value)
    if isinstance(term, ox.Literal):
        if term.language:
            return Literal(term.value, lang=term.language)
        return Literal(term.value, datatype=URIRef(term.datatype.value))
    if isinstance(term, ox.Triple):
        return from_ox_triple(term)


def from_ox_triple(triple: ox.Triple | ox.Quad) -> _Triple:
    # RDFLib's triple type does not model nested RDF 1.2 triples. Keep their tuple representation.
    return cast("_Triple", (from_ox(triple.subject), from_ox(triple.predicate), from_ox(triple.object)))
