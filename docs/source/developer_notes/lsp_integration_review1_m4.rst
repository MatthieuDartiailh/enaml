.. _lsp_integration_review1_m4:

=====================================
LSP integration review 1: Milestone 4
=====================================

This document is the milestone-specific companion to
:ref:`lsp_integration_review1`.  The central document contains the common
protocol foundations, implementation rules, shared test matrix, and final
review discipline which apply here.

Milestone 4 remediation
=======================

M4.1: Advertise only operational completion capabilities
--------------------------------------------------------

Advertise ``completionItem/resolve`` only when the Tower-LSP backend
implements the matching typed method and returns version-safe data.  After
fixing the implementation, set ``resolveProvider`` consistently and add a
transcript which receives a completion, changes the source, and resolves the
item.  The result must be version-safe or an explicit resolve error.

M4.2: Wire inlay and other analysis settings
--------------------------------------------

Pass initialization and configuration options for:

* type inlay hints;
* parent-provider hints;
* diagnostics mode;
* categories disabled by a request;
* semantic highlighting.

Each option must have an independently testable setter or configuration
method.  Enabling one category must not silently enable every category.
Configuration changes must trigger refreshes or republish only the affected
results.

M4.3: Partition completion providers by syntax context
------------------------------------------------------

Determine the completion context once.  At a member access:

* offer only members and valid receiver-derived fallbacks;
* do not add keywords, lexical locals, or unrelated global exports;
* treat an unknown receiver as empty or explicitly conservative.

At declaration and binding positions, apply the syntactic provider first, then
merge local, imported, Enaml, and project layers with a deterministic rank.
Failure in one provider must not suppress syntax-only results.

M4.4: Parse import bindings for completion and links
-----------------------------------------------------

Replace splitting and file-stem rules with a shared import-binding parser:

* direct imports expose the alias or the first dotted component;
* ``from`` imports expose the alias or imported name;
* all comma-separated and parenthesized items are retained;
* ranges point to the original or exposed token as appropriate;
* duplicate candidates are resolved or deduplicated by symbol identity.

Apply the same parser to completion and document links.

M4.5: Attach completion and hover metadata to identity
------------------------------------------------------

Carry Atom/Enaml static metadata with declaration identity and exact range.
Lookup must use the declaration selected by the resolver, never the first
document-wide name match.  This affects:

* type and default display;
* read-only and event information;
* inherited origin;
* documentation;
* completion resolve data;
* inlay-hint source positions.

M4.6: Implement semantic signature selection
--------------------------------------------

Parse call arguments and declaration parameters structurally.  Match named
arguments to names and account for:

* positional-only parameters;
* keyword-only parameters;
* defaults;
* ``*args`` and ``**kwargs``;
* overload candidates;
* incomplete calls;
* templates, generated IDs, specialized parameters, and variadics.

A malformed declaration must be skipped without aborting the search for later
valid declarations.

M4.7: Correct document-link ranges and targets
----------------------------------------------

Convert every byte offset with the shared position conversion utility.  Parse
imported module tokens separately and resolve each link against project roots
and packages.  Resource and documentation strings must be escaped correctly,
and a missing target must omit the target rather than form a misleading link.

M4.8: Place inlay hints from declaration ranges
-----------------------------------------------

Derive hint positions from the resolved declaration's exact token range.  Do
not search the complete document for the first occurrence of a name.  Preserve
document URI, request range, declaration range, client positions, tooltip
target, and the enabled category.

M4.9: Enrich hover without ambiguous metadata
---------------------------------------------

Hover must use the resolved symbol's:

* declared and inherited type;
* declaration documentation;
* inherited origin;
* ancestor-provider state;
* binding-operator explanation.

Produce deterministic Markdown and a plain-text fallback.  A same-named
symbol in another component must never supply metadata.

M4.10: Restore completion, signature, link, and hint coverage
------------------------------------------------------------

Add protocol fixtures for:

* every syntactic completion position;
* open and closed workspace imports;
* aliased direct imports;
* compatible and incompatible component bases;
* inherited, shadowed, and unknown members;
* all signature parameter kinds and incomplete calls;
* stale completion resolution;
* links following Unicode source text;
* request range and disabled hint categories.

Milestone 4 exit gate
---------------------

Milestone 4 is complete when protocol clients can request and resolve
completion, obtain signature help for the active parameter, receive
identity-correct hover and links, and opt into correctly positioned hints.
Feature availability and settings must agree across capabilities, the
Tower-LSP backend, and VS Code.

The Milestone 4 follow-up must not rely on same-name metadata lookup or
successful helper returns.  Review evidence must prove:

* completion resolution is advertised only when the client can actually send
  and receive a resolution request;
* dot completion excludes invalid global and keyword providers;
* aliases are completed under the name that is actually bound;
* metadata belongs to the resolved symbol range and scope;
* every setting has an observable protocol effect and a production caller;
* repeated names produce correctly positioned hints;
* links and hints retain UTF-16 ranges with preceding Unicode;
* links, hover, and hint ranges use snapshot-normalized text and exact
  protocol positions for BOM/CRLF fixtures;
* malformed declarations do not prevent lookup of later valid declarations.
