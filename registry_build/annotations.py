"""Terms from a module version's annotations file (Turtle)."""

from rdflib import Graph, URIRef
from rdflib.namespace import RDF, RDFS, SKOS

LABELS = (RDFS.label, SKOS.prefLabel)


def terms(turtle, base):
    """The IRIs the file annotates with, each with its label in the file (empty when it has none).

    A term is an IRI used as an object, other than as an rdf:type, that the file does not describe as a
    subject with anything but a label (those are the file's own nodes). Sorted by IRI.
    """
    graph = Graph()
    graph.parse(data=turtle, format="turtle", publicID=base)
    described = {s for s, p, _ in graph if isinstance(s, URIRef) and p not in LABELS}
    found = {o for _, p, o in graph if isinstance(o, URIRef) and p != RDF.type and o not in described}
    result = []
    for iri in sorted(found):
        label = next((str(graph.value(iri, p)) for p in LABELS if graph.value(iri, p) is not None), "")
        result.append({"iri": str(iri), "label": label})
    return result
