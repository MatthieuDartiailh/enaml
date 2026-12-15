.. _lsp_integration_review1_m1:

=====================================
LSP integration review 1: Milestone 1
=====================================

This document is the milestone-specific companion to
:ref:`lsp_integration_review1`.  The central document contains the common
protocol foundations, implementation rules, shared test matrix, and final
review discipline which apply here.

Milestone 1 remediation
=======================

M1.1: Observe Tower-LSP cancellation during requests
----------------------------------------------------

Use Tower-LSP's asynchronous request service as the single request executor.
Do not add another input loop or request worker around it.  For expensive
analysis, copy the immutable document snapshot and source version, and yield or
check a cooperative cancellation signal at operation boundaries.  The backend
must use the cancellation mechanism exposed by its Tower-LSP/runtime stack
rather than parsing ``$/cancelRequest`` itself.

Before sending a response or notification:

#. check the Tower-LSP/runtime cancellation state;
#. check that the document still exists;
#. check that the snapshot version is still current;
#. check that shutdown has not begun.

Diagnostics and semantic tokens for an obsolete version must be dropped.
Cancellation must not remove or mutate the new version's state.

Acceptance tests:

* start an intentionally blocked request, then send ``$/cancelRequest``;
* start a request, then advance the document version;
* close a document while a request is running;
* assert no stale response or notification is emitted;
* verify an unrelated document request can still complete;
* verify the Tower-LSP service remains responsive while expensive work runs.

M1.2: Scope document highlights by declaration identity
-------------------------------------------------------

Resolve the cursor occurrence before collecting highlights.  Use the resolved
declaration identity and:

* collect references from only the declaration's lexical scope;
* respect child and function shadowing;
* exclude sibling component bodies;
* classify the declaration as a write and uses as reads;
* handle duplicate declarations deterministically without crossing identities.

Acceptance fixtures must include two same-named children, shadowed attributes,
IDs, function arguments, Python locals, and references in binding expressions.

M1.3: Classify semantic subtypes structurally
---------------------------------------------

Remove document-global sets of attribute, event, alias, child, and declaration
names.  Classify a use from its enclosing Rowan scope and the symbol resolver.
The classifier must retain:

* declaration range and kind;
* use range and resolution kind;
* token modifiers where advertised;
* exact lexical parent for operator classification.

Add fixtures proving that the same spelling in two components and in Python
code produces different token types.

M1.4: Correct binding-operator recognition
------------------------------------------

Build the binding-operator set from the parser's actual ``OperatorExpr``
syntax.  Cover ``=``, ``:=``, ``<<``, ``>>``, ``::``, and ``=>`` only where
they occur in valid or recoverable Enaml binding syntax.  Do not classify a
Python shift, walrus, or comparison merely because its token spelling matches.

Tests must cover:

* every supported operator;
* a valid operator followed by an incomplete expression;
* Python operators outside Enaml bindings;
* similarly spelled tokens in comments and strings;
* exact token range in Unicode source.

M1.5: Make refresh comparison classification-based
--------------------------------------------------

Do not compare delta-encoded semantic-token arrays to determine whether a
classification changed.  Compare a classification signature independent of
whitespace and absolute offsets.  A token signature may include declaration
identity, semantic type, modifiers, and the stable token ordering, but not
line-start deltas.

Tests must verify:

* edits before the first token do not refresh;
* indentation-only edits do not refresh;
* whitespace inside a line does not refresh;
* declaration or operator changes cause one refresh;
* one request produces at most one refresh for one semantic change.

M1.6: Implement semantic refresh as a server request
---------------------------------------------------

Negotiate ``workspace.semanticTokens.refreshSupport``.  When supported, assign
the refresh to the Tower-LSP client API and process the returned result.  Do
not manually construct a server request or response ID; Tower-LSP must own the
server-to-client request correlation.  If not supported, record the
classification change without sending the request.

Add a ``workspace/didChangeConfiguration`` path for settings which affect
classification, and apply the same "one affected change, one refresh" rule.

M1.7: Restore Milestone 1 conformance and performance tests
----------------------------------------------------------

For each advertised document feature, use recorded request/response fixtures
for symbols, selection ranges, folding, highlights, full tokens, and range
tokens.  Include incomplete Rowan trees and exact UTF-16 intersections.

Add the 10,000-line performance fixture and measure:

* document symbols;
* selection range;
* folding;
* document highlights;
* full semantic tokens.

The four navigation features must stay below 50 ms after parsing, and full
tokens must remain linear without advertising unclassified token types.

Milestone 1 exit gate
---------------------

Milestone 1 is complete when document features return correct scope-sensitive
results on incomplete syntax, cancellation can interrupt a running request,
obsolete versions never produce output, and semantic refresh follows the LSP
request form and capability negotiation.

The Milestone 1 follow-up is rejected if:

* cancellation is tested only by sending it before the request starts;
* a helper mutates the cancellation set without exercising Tower-LSP
  ``$/cancelRequest`` delivery;
* stale-result suppression is inferred from store behavior rather than
  observing protocol output;
* semantic types are asserted only for an identifier spelling, not for its
  resolved scope and exact range;
* a refresh test counts a JSON method string but does not model the required
  server-to-client request and client response;
* exact range-token intersections do not include Unicode or CRLF;
* changing one open document cancels or changes results for another document;
* a normalized snapshot is bypassed by direct source-splitting or fresh
  decoding at a feature boundary.
