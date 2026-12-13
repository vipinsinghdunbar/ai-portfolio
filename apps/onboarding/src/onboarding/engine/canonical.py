"""Canonical form of converted UBL for hashing and determinism checks (P1-5).

Canonical XML 2.0 (C14N 2.0) of the element tree, so the hash ignores serialisation details
such as the XML declaration, attribute quoting and indentation that pretty printing adds.
"""

from __future__ import annotations

import hashlib

from lxml import etree


def canonical_bytes(xml: bytes | etree._Element) -> bytes:
    """C14N 2.0 bytes of ``xml`` (a serialised document or an element)."""
    if isinstance(xml, bytes):
        parser = etree.XMLParser(
            remove_blank_text=True, resolve_entities=False, no_network=True, load_dtd=False
        )
        xml = etree.fromstring(xml, parser)
    # lxml-stubs lacks the C14N 2.0 keyword arguments; the call returns bytes.
    return etree.tostring(xml, method="c14n2", strip_text=True)  # type: ignore[call-overload,no-any-return]


def canonical_sha256(xml: bytes | etree._Element) -> str:
    """Hex SHA-256 of the canonical form."""
    return hashlib.sha256(canonical_bytes(xml)).hexdigest()


__all__ = ["canonical_bytes", "canonical_sha256"]
