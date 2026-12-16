# Independent server extraction review

No regression found. Read-only production review against server/tls_server.original.py.

Diff preserves full-chunk byte/hash accounting and plaintext_read emission before buffering, framing and header limits. _parse_headers retains ASCII decoding, request-line comparison, header partition/normalization/duplicate order, exact ValueError messages, numeric checks and limits. None replaces only the invalid-request-line early return. _respond retains body_received before body equality/length validation, request_accepted before JSON serialization/send, exact status/header/body construction, and response_written after successful send. Both helper calls remain inside the original exception handlers.

Existing differential test passes: malformed framing/headers, partial body, EOF, read exceptions, extra bytes, payload mismatch, 200/503 and send failures. Comparison includes stats/hash, ordered events, exact response bytes, exception class/message.

Additional independent differential: 527 two-chunk boundary comparisons over all split points for normal and leading-zero lengths, plus-sign/short/long lengths, case-insensitive duplicate headers, embedded colon values, empty transfer encoding and whitespace in header name. All matched original.

Accepted limits: helper extraction adds traceback frames and does not claim identical wall-clock duration. The fixture's existing fixed-request and post-read byte accounting semantics remain intact. No production edits or network.
