# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Gianluca Nardin (@UMMgl)
"""Bounded requests to, and readers for, the fixed upstream endpoints.

Every body is read in chunks and the download is aborted as soon as it goes over
the limit, instead of being buffered whole and checked afterwards.

Every request goes through ``get_within_origins``: redirects are followed by hand,
at most ``MAX_REDIRECTS`` hops, and only towards the origins allowed for that kind
of request, so an upstream answer cannot send Home Assistant to another host.
The allowed origins are declared next to each base URL:

* ARPAV REST API (weather observations, forecast bulletins, air quality, sky
  brightness): ``ARPAV_API_ORIGINS`` here, from ``const.API_BASE``;
* ARPAV hydrometric XML documents: ``hydro_coordinator`` (``hydro.XML_BASE``);
* aviationweather.gov METAR API: ``metar.ALLOWED_ORIGINS`` (``metar.API_BASE``).
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
import json
import re
from typing import Any
from urllib.parse import urljoin, urlsplit

import aiohttp

from .const import API_BASE

# the largest JSON listings (the ARPAV station and municipality lists) are a few
# hundred kB: 10 MiB leaves a wide margin and still bounds memory
MAX_JSON_RESPONSE_BYTES = 10 * 1024 * 1024

_CHUNK_BYTES = 64 * 1024

REDIRECT_STATUSES = frozenset({301, 302, 303, 307, 308})
MAX_REDIRECTS = 5

Origin = tuple[str, str, int]
# the same test aiohttp applies in ``ClientResponse.json``
_JSON_CONTENT_TYPE = re.compile(r"^application/(?:[\w.+-]+?\+)?json")


class ResponseTooLargeError(aiohttp.ClientPayloadError, ValueError):
    """The body of a response exceeds the allowed size.

    It is an ``aiohttp.ClientError``, so every caller that already treats a failed
    request as an unusable answer treats an oversized one the same way.
    """


async def read_limited(response: aiohttp.ClientResponse, max_bytes: int) -> bytes:
    """Read a response body, aborting as soon as it exceeds ``max_bytes``.

    The limit applies to the decoded body, so it also bounds compressed responses.
    A declared ``Content-Length`` over the limit is refused without reading; a
    missing or understated one is caught by counting the bytes received.
    """
    declared = response.headers.get("Content-Length")
    if declared is not None and declared.isdigit() and int(declared) > max_bytes:
        raise ResponseTooLargeError("response too large")

    body = bytearray()
    async for chunk in response.content.iter_chunked(_CHUNK_BYTES):
        # checked before appending: an over-limit chunk is never retained
        if len(body) + len(chunk) > max_bytes:
            raise ResponseTooLargeError("response too large")
        body.extend(chunk)
    return bytes(body)


async def read_json_limited(
    response: aiohttp.ClientResponse, max_bytes: int | None = None
) -> Any:
    """Read and decode a JSON body, refusing bodies bigger than ``max_bytes``.

    The default limit is ``MAX_JSON_RESPONSE_BYTES``.

    It behaves like ``ClientResponse.json``: a response that is not declared as
    JSON raises ``aiohttp.ContentTypeError`` and an empty body gives ``None``.
    """
    content_type = response.headers.get("Content-Type", "").lower()
    if not _JSON_CONTENT_TYPE.match(content_type):
        raise aiohttp.ContentTypeError(
            response.request_info,
            response.history,
            status=response.status,
            message=f"Attempt to decode JSON with unexpected mimetype: {content_type}",
            headers=response.headers,
        )

    body = (
        await read_limited(response, MAX_JSON_RESPONSE_BYTES if max_bytes is None else max_bytes)
    ).strip()
    if not body:
        return None
    return json.loads(body.decode(response.charset or "utf-8"))


def url_origin(url: str) -> Origin | None:
    """Return (scheme, host, port) of an https URL.

    None when the URL is not https, has userinfo, has no host or is malformed: such
    a URL is never an allowed origin.
    """
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError:
        return None
    if parts.scheme != "https" or not parts.hostname:
        return None
    if parts.username is not None or parts.password is not None:
        return None
    return parts.scheme, parts.hostname, 443 if port is None else port


def allowed_origins(*base_urls: str) -> frozenset[Origin]:
    """Return the origins of fixed base URLs, refusing any that is not a valid https URL."""
    origins = set()
    for base_url in base_urls:
        origin = url_origin(base_url)
        if origin is None:
            raise ValueError(f"not a valid https base URL: {base_url}")
        origins.add(origin)
    return frozenset(origins)


ARPAV_API_ORIGINS = allowed_origins(API_BASE)


@asynccontextmanager
async def get_within_origins(
    session: aiohttp.ClientSession,
    url: str,
    origins: frozenset[Origin],
    *,
    timeout: aiohttp.ClientTimeout | None = None,
) -> AsyncIterator[aiohttp.ClientResponse]:
    """GET ``url`` and yield the final response, keeping every hop within ``origins``.

    Redirects are followed by hand (``allow_redirects=False``), at most
    ``MAX_REDIRECTS`` hops, and every URL, the first one included, must be https,
    without userinfo, on one of ``origins`` (same host and port). Any other
    destination raises ``aiohttp.InvalidURL`` before it is requested; a redirect
    without ``Location`` or past the hop limit raises ``aiohttp.ClientError``. Both
    are ``aiohttp.ClientError``, so callers handle them as any failed request.

    The yielded response is the first that is not a redirect, whatever its status:
    the caller checks the status and reads the body (with ``read_limited`` or
    ``read_json_limited``) as before. ``timeout`` applies to each hop, so a chain of
    redirects lasts at most ``MAX_REDIRECTS + 1`` times it; without ``timeout`` the
    session default applies.
    """
    kwargs: dict[str, Any] = {"allow_redirects": False}
    if timeout is not None:
        kwargs["timeout"] = timeout
    for _ in range(MAX_REDIRECTS + 1):
        if url_origin(url) not in origins:
            raise aiohttp.InvalidURL(url)
        async with session.get(url, **kwargs) as response:
            if response.status in REDIRECT_STATUSES:
                location = response.headers.get("Location")
                if not location:
                    raise aiohttp.ClientError("redirect without Location")
                url = urljoin(url, location)
                continue
            yield response
            return
    raise aiohttp.ClientError("too many redirects")
