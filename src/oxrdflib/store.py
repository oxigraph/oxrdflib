from __future__ import annotations

import shutil
from pathlib import Path
from typing import (
    Any,
    Generator,
    Iterable,
    Iterator,
    Mapping,
)

import pyoxigraph as ox
from rdflib import Graph
from rdflib.graph import DATASET_DEFAULT_GRAPH_ID
from rdflib.plugins.sparql.sparql import Query, Update
from rdflib.query import Result
from rdflib.store import VALID_STORE, Store
from rdflib.term import Identifier, Node, URIRef, Variable

from ._converter import (
    from_ox,
    from_ox_graph_name,
    from_ox_triple,
    to_ox_graph_name,
    to_ox_quad,
    to_ox_quad_pattern,
    to_ox_term,
)
from ._type import _Quad, _Triple, _TriplePattern

__all__ = ["OxigraphStore"]


class OxigraphStore(Store):
    context_aware: bool = True
    formula_aware: bool = False
    transaction_aware: bool = False
    graph_aware: bool = True

    def __init__(
        self,
        configuration: str | None = None,
        identifier: Identifier | None = None,
        *,
        store: ox.Store | None = None,
    ) -> None:
        self._store = store
        self._prefix_for_namespace: dict[URIRef, str] = {}
        self._namespace_for_prefix: dict[str, URIRef] = {}
        super().__init__(configuration, identifier)

    def open(self, configuration: str | tuple[str, str], create: bool = False) -> int | None:
        if isinstance(configuration, tuple):
            raise TypeError("Oxigraph store configuration must be a filesystem path")
        path = Path(configuration)
        if self._store is not None:
            raise ValueError("The open function should be called before any RDF operation")
        if create and path.exists():
            raise ValueError(f"The directory {configuration} already exist")
        self._store = ox.Store(configuration)
        return VALID_STORE

    def close(self, commit_pending_transaction: bool = False) -> None:
        del self._store

    def destroy(self, configuration: str) -> None:
        shutil.rmtree(configuration)

    def gc(self) -> None:
        pass

    @property
    def _inner(self) -> ox.Store:
        if self._store is None:
            self._store = ox.Store()
        return self._store

    def add(
        self,
        triple: _Triple,
        context: Graph,
        quoted: bool = False,
    ) -> None:
        if quoted:
            raise ValueError("Oxigraph stores are not formula aware")
        self._inner.add(to_ox_quad(triple, context))
        super().add(triple, context, quoted)

    def addN(self, quads: Iterable[_Quad]) -> None:
        self._inner.extend([to_ox_quad(q) for q in quads])
        for quad in quads:
            (s, p, o, g) = quad
            super().add((s, p, o), g)

    def remove(
        self,
        triple: _TriplePattern,
        context: Graph | None = None,
    ) -> None:
        for q in self._inner.quads_for_pattern(*to_ox_quad_pattern(triple, context)):
            self._inner.remove(q)
        super().remove(triple, context)

    def triples(
        self,
        triple_pattern: _TriplePattern,
        context: Graph | None = None,
    ) -> Iterator[tuple[_Triple, Iterator[Graph | None]]]:
        try:
            return (
                (
                    from_ox_triple(q),
                    iter(((from_ox_graph_name(q.graph_name, self)),)),
                )
                for q in self._inner.quads_for_pattern(*to_ox_quad_pattern(triple_pattern, context))
            )
        except (TypeError, ValueError):
            return iter(())  # We just don't return anything

    def __len__(self, context: Graph | None = None) -> int:
        result = self._inner.query(
            "SELECT (COUNT(DISTINCT TRIPLE(?s, ?p, ?o)) AS ?c) WHERE { ?s ?p ?o }",
            use_default_graph_as_union=context is None,
            default_graph=to_ox_graph_name(context) if context is not None else None,
        )
        assert isinstance(result, ox.QuerySolutions)
        return int(next(result)[0].value)

    def contexts(self, triple: _Triple | None = None) -> Generator[Graph, None, None]:
        if triple is None:
            return (from_ox_graph_name(g, self) for g in self._inner.named_graphs())
        return (
            from_ox_graph_name(q.graph_name, self) for q in self._inner.quads_for_pattern(*to_ox_quad_pattern(triple))
        )

    def query(
        self,
        query: Query | str,
        initNs: Mapping[str, Any],
        initBindings: Mapping[str, Identifier],
        queryGraph: str,
        **kwargs: object,
    ) -> Result:
        if isinstance(query, Query):
            raise NotImplementedError("The already parsed Queries are not supported by Oxigraph store")
        for kwarg in kwargs:
            raise NotImplementedError(f"The parameter {kwarg} is not supported by Oxigraph store")
        result = self._inner.query(
            query,
            use_default_graph_as_union=queryGraph == "__UNION__",
            default_graph=(to_ox_graph_name(queryGraph) if isinstance(queryGraph, Node) else None),
            prefixes=dict(self._namespace_for_prefix, **initNs),
            substitutions={ox.Variable(k): to_ox_term(v) for k, v in initBindings.items()},
        )
        if isinstance(result, ox.QueryBoolean):
            out = Result("ASK")
            out.askAnswer = bool(result)
        elif isinstance(result, ox.QuerySolutions):
            out = Result("SELECT")
            out.vars = [Variable(v.value) for v in result.variables]
            # RDFLib's annotation omits unbound values and nested RDF 1.2 triples.
            out.bindings = ({v: from_ox(val) for v, val in zip(out.vars, solution)} for solution in result)  # ty: ignore[invalid-assignment]
        elif isinstance(result, ox.QueryTriples):
            out = Result("CONSTRUCT")
            out.graph = Graph()
            out.graph += (from_ox_triple(t) for t in result)
        else:
            raise TypeError(f"Unexpected query result: {result}")
        return out

    def update(
        self,
        update: Update | str,
        initNs: Mapping[str, Any],
        initBindings: Mapping[str, Identifier],
        queryGraph: str,
        **kwargs: object,
    ) -> None:
        if initBindings:
            raise NotImplementedError("initBindings are not supported by Oxigraph store")
        if queryGraph != DATASET_DEFAULT_GRAPH_ID:
            raise NotImplementedError(f"Only {DATASET_DEFAULT_GRAPH_ID} is supported by native Oxigraph store")
        if isinstance(update, Update):
            raise NotImplementedError("The already parsed Updates are not supported by Oxigraph store")
        for kwarg in kwargs:
            raise NotImplementedError(f"The parameter {kwarg} is not supported by Oxigraph store")
        self._inner.update(update, prefixes=dict(self._namespace_for_prefix, **initNs))

    def commit(self) -> None:
        # TODO: implement
        pass

    def rollback(self) -> None:
        # TODO: implement
        pass

    def add_graph(self, graph: Graph) -> None:
        self._inner.add_graph(to_ox_graph_name(graph))

    def remove_graph(self, graph: Graph) -> None:
        self._inner.remove_graph(to_ox_graph_name(graph))

    def bind(self, prefix: str, namespace: URIRef, override: bool = True) -> None:
        if not override and (prefix in self._namespace_for_prefix or namespace in self._prefix_for_namespace):
            return  # nothing to do
        self._delete_from_prefix(prefix)
        self._delete_from_namespace(namespace)
        self._namespace_for_prefix[prefix] = namespace
        self._prefix_for_namespace[namespace] = prefix

    def _delete_from_prefix(self, prefix: str) -> None:
        if prefix not in self._namespace_for_prefix:
            return
        namespace = self._namespace_for_prefix[prefix]
        del self._namespace_for_prefix[prefix]
        self._delete_from_namespace(namespace)

    def _delete_from_namespace(self, namespace: URIRef) -> None:
        if namespace not in self._prefix_for_namespace:
            return
        prefix = self._prefix_for_namespace[namespace]
        del self._prefix_for_namespace[namespace]
        self._delete_from_prefix(prefix)

    def prefix(self, namespace: URIRef) -> str | None:
        return self._prefix_for_namespace.get(namespace)

    def namespace(self, prefix: str) -> URIRef | None:
        return self._namespace_for_prefix.get(prefix)

    def namespaces(self) -> Iterator[tuple[str, URIRef]]:
        yield from self._namespace_for_prefix.items()
