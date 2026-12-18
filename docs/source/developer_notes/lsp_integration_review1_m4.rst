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

Salsa and red-tree baseline
---------------------------

Milestone 4 adds richer providers over the existing Salsa analysis; it must
not introduce another syntax tree, resolver, completion-specific scope
walker, metadata scanner, or position-keyed response cache.  Completion
context, signature context, links, hover metadata, and inlay-hint locations
all derive from tracked parse/index/project queries and the owned records
they return.

For each request:

* cursor-to-token and enclosing syntax context come from the Salsa-cached
  token, scope, declaration, and occurrence indexes;
* typed extraction uses the shared syntax facade rather than feature-specific
  ancestry or direct-child helpers;
* a provider receives resolved symbol identity and owned range records, not a
  live ``SyntaxNode`` passed across provider or task boundaries;
* a request must not perform a whole-tree token, scope, declaration, or name
  search;
* project metadata is joined through M3's versioned symbol identity and is not
  reconstructed from unrelated source files;
* completion resolution, hover, links, signatures, and hints remain bound to
  document version, source fingerprint, parser target version, and project
  index generation.

The canonical red root is constructed once per normalized source/target key
and reused across same-source snapshot versions and requests.  A provider may
resolve a generation-qualified pointer against the matching parse result only
when an owned record is insufficient, but it must not rebuild the syntax
index or retain the resolved cursor after the request.  Cursor position,
requested range, and client capabilities are outer request parameters, not
tracked Salsa inputs; protocol responses must remain presentation values
materialized from shared semantic facts.

M4 precondition: Enaml intrinsic completion contexts
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

M4 inherits the corrected M1/M2 behavior for ``self``, attached component/child
IDs, and notification ``change``.  Member completion and hover must not first
be implemented over unresolved/dynamic placeholders.  M4 tests must cover
completion at ordinary bindings, child IDs referenced from siblings, an
``enamldef``-attached ID, inline ``::`` expressions, and multiline ``::``
blocks.  M4 may enrich these names with types or metadata, but M2 is responsible
for their existence, identity, visibility, and base semantic role.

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
results.  Each setting is an explicit Salsa input or part of one structured
analysis-configuration input.  A settings change must invalidate only queries
which declare that dependency, and equal derived results should be backdated.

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
document-wide name match.  Static metadata is a tracked project/configuration
query keyed by symbol identity, not an ambient registry read during a
completion callback.  This affects:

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

Hover is opt-in information, not a resolution diagnostic.  It must return no
hover for:

* Python or Enaml keywords;
* builtins which have no project declaration;
* unresolved ordinary names;
* unknown-dynamic names without a concrete provider or static declaration;
* unsatisfied or ambiguous ancestor requirements.

Return concise hover only for:

* implicit ``self`` and notification ``change``;
* a symbol with a sound declaration identity;
* an alias or member with a sound target identity;
* an ancestor requirement with one concrete visible provider.

For a known symbol, the primary information is the resolved symbol kind and a
link/range to its canonical declaration.  Avoid generic sentences such as
"resolves to a local declaration" or "cannot be proven statically"; those
states belong in diagnostics or semantic analysis only.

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
* request range and disabled hint categories;
* repeated requests for the same source/context sharing the tracked semantic
  facts while still returning request-version-correct LSP data.

M4.11: Prove every provider consumes the canonical index
---------------------------------------------------------

Keep provider boundaries layered but backed by one snapshot analysis:

#. compute one owned completion/signature request context from the cursor and
   cached token index;
#. obtain syntax and receiver shape from facade records;
#. resolve visible names, members, imports, and metadata by symbol identity;
#. combine provider results deterministically without rebuilding any index.

Add construction-iteration and dependency-boundary tests which prove:

* completion, hover, signatures, links, and hints do not increment the
  parse or syntax-index query execution counters;
* repeated full and range requests reuse the same source-keyed semantic-token
  records and signature even when the LSP document version advances without a
  source change;
* no feature-specific ``parse.syntax()`` call, whole-tree descendant search,
  or first-name lookup exists in those providers;
* one request produces one cursor/context record reused by all applicable
  completion layers;
* metadata and project records are rejected when document generation or
  project source fingerprint is stale;
* a changed analysis configuration invalidates only the dependent provider
  queries and not syntax parsing;
* a request for one document does not invalidate or reconstruct unrelated
  snapshot analysis;
* static metadata failure leaves syntax-only/local completion available
  without silently returning a success-shaped rich result.

The 10,000-line Milestone 1 request gates remain mandatory after the M4
providers are integrated.  Add M4-specific p95 fixtures for completion,
signature help, hover metadata, links, and inlay hints and report their
post-parse latency separately.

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
* malformed declarations do not prevent lookup of later valid declarations;
* M4.11 proves zero additional red-root/index construction for all request
  providers and no whole-tree descendant search in a per-token or
  per-completion-candidate callback;
* provider combinations produce the same identity and range when exercised
  through direct LSP requests and VS Code extension-host tests;
* stale completion data, metadata, links, and hints are rejected by snapshot
  and project generation rather than reattached to a same-range node;
* completion and hover preserve the M2 identities for attached IDs, ``self``,
  and notification ``change`` rather than reclassifying them as dynamic;
* cursor positions and ranges do not create long-lived Salsa cache entries;
  provider reuse is attributable to per-document semantic facts and project
  records;
* every newly implemented user-visible capability is added to the supported
  feature table in ``tools/vscode/README.md``.
