from __future__ import annotations

from abc import ABC, abstractmethod
from typing import IO, Final, cast

from pyoxigraph import DefaultGraph, RdfFormat, parse
from rdflib import Graph
from rdflib.exceptions import ParserError
from rdflib.parser import (
    FileInputSource,
    InputSource,
    Parser,
    URLInputSource,
    create_input_source,
)

from oxrdflib._converter import from_ox_graph_name, from_ox_triple, to_ox_graph_name
from oxrdflib.store import OxigraphStore

__all__ = [
    "OxigraphJsonLdParser",
    "OxigraphN3Parser",
    "OxigraphNQuadsParser",
    "OxigraphNTriplesParser",
    "OxigraphRdfXmlParser",
    "OxigraphStreamingJsonLdParser",
    "OxigraphTriGParser",
    "OxigraphTurtleParser",
]


class _OxigraphParser(Parser, ABC):
    def parse(
        self,
        source: InputSource,
        sink: Graph,
        *,
        encoding: str | None = "utf-8",
        transactional: bool = True,
    ) -> None:
        if encoding not in (None, "utf-8"):
            raise ParserError(f"Only the 'utf-8' encoding is supported, '{encoding}' given")
        base_iri = sink.absolutize(source.getPublicId() or source.getSystemId() or "")
        if isinstance(source, URLInputSource):
            source = create_input_source(source.url, format=self._format.file_extension)
        path = None
        data = None
        if isinstance(source, FileInputSource):
            # FileInputSource requires a named file despite its broader annotation.
            path = source.file.name  # ty: ignore[missing-union-attribute]
        else:
            # PyOxigraph accepts the file-like byte streams returned by RDFLib.
            data = cast("IO[bytes] | None", source.getByteStream())

        if isinstance(sink.store, OxigraphStore):
            load = sink.store._inner.load if transactional else sink.store._inner.bulk_load
            load(data, self._format, path=path, base_iri=base_iri, to_graph=to_ox_graph_name(sink.identifier))
        else:
            sink.store.addN(
                (
                    *from_ox_triple(quad),
                    sink
                    if isinstance(quad.graph_name, DefaultGraph)
                    else from_ox_graph_name(quad.graph_name, sink.store),
                )
                for quad in parse(data, self._format, path=path, base_iri=base_iri)
            )

    @property
    @abstractmethod
    def _format(self) -> RdfFormat:
        pass


class OxigraphJsonLdParser(_OxigraphParser):
    _format: Final = RdfFormat.JSON_LD


class OxigraphStreamingJsonLdParser(_OxigraphParser):
    _format: Final = RdfFormat.STREAMING_JSON_LD


class OxigraphTurtleParser(_OxigraphParser):
    _format: Final = RdfFormat.TURTLE


class OxigraphNTriplesParser(_OxigraphParser):
    _format: Final = RdfFormat.N_TRIPLES


class OxigraphRdfXmlParser(_OxigraphParser):
    _format: Final = RdfFormat.RDF_XML


class OxigraphN3Parser(_OxigraphParser):
    _format: Final = RdfFormat.N3


class OxigraphNQuadsParser(_OxigraphParser):
    _format: Final = RdfFormat.N_QUADS


class OxigraphTriGParser(_OxigraphParser):
    _format: Final = RdfFormat.TRIG
