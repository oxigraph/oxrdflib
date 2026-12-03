from __future__ import annotations

from abc import ABC, abstractmethod
from typing import IO, Final

from pyoxigraph import RdfFormat, serialize
from rdflib import Dataset
from rdflib.serializer import Serializer

from oxrdflib._converter import to_ox_graph_name, to_ox_quad
from oxrdflib.store import OxigraphStore

__all__ = [
    "OxigraphJsonLdSerializer",
    "OxigraphN3Serializer",
    "OxigraphNQuadsSerializer",
    "OxigraphNTriplesSerializer",
    "OxigraphRdfXmlSerializer",
    "OxigraphTriGSerializer",
    "OxigraphTurtleSerializer",
]


class _OxigraphSerializer(Serializer, ABC):
    def serialize(
        self,
        stream: IO[bytes],
        base: str | None = None,
        encoding: str | None = None,
        **kwargs: object,
    ) -> None:
        if encoding not in (None, "utf-8"):
            raise ValueError(f"RDF files are always utf-8 encoded, I was passed: {encoding}")
        base_iri = base or self.store.base
        prefixes = {prefix: str(namespace) for prefix, namespace in self.store.namespaces()}
        if isinstance(self.store.store, OxigraphStore):
            self.store.store._inner.dump(
                stream,
                format=self._format,
                from_graph=None if isinstance(self.store, Dataset) else to_ox_graph_name(self.store.identifier),
                base_iri=base_iri,
                prefixes=prefixes,
            )
        else:
            serialize(
                (to_ox_quad(q) for q in self.store), stream, format=self._format, base_iri=base_iri, prefixes=prefixes
            )

    @property
    @abstractmethod
    def _format(self) -> RdfFormat:
        pass


class OxigraphJsonLdSerializer(_OxigraphSerializer):
    _format: Final = RdfFormat.JSON_LD


class OxigraphN3Serializer(_OxigraphSerializer):
    _format: Final = RdfFormat.N3


class OxigraphTurtleSerializer(_OxigraphSerializer):
    _format: Final = RdfFormat.TURTLE


class OxigraphNTriplesSerializer(_OxigraphSerializer):
    _format: Final = RdfFormat.N_TRIPLES


class OxigraphRdfXmlSerializer(_OxigraphSerializer):
    _format: Final = RdfFormat.RDF_XML


class OxigraphNQuadsSerializer(_OxigraphSerializer):
    _format: Final = RdfFormat.N_QUADS


class OxigraphTriGSerializer(_OxigraphSerializer):
    _format: Final = RdfFormat.TRIG
