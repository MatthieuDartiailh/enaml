.. _lsp_integration_plan:

=========================
Enaml LSP integration plan
=========================

This plan starts from the ``rust-parser-rowan`` branch and builds the Enaml
language server, a scope-aware analysis layer, and a VS Code client in small,
independently testable steps.  It complements
:ref:`lsp_parser_development_plan`: that document creates the lossless parser;
this document exposes the parser through LSP and the editor.

Planning rules
==============

Every numbered step is intended to be one mergeable change:

* one capability, one protocol method, or one narrowly connected piece of
  infrastructure is added at a time;
* a step has no hidden dependency on a later step;
* every step has an automated test which fails before the step and passes after
  it;
* a step which requires two unrelated changes must be split;
* protocol tests use recorded LSP requests and responses rather than testing
  only internal helper functions;
* editor behavior is additionally checked in VS Code where the client is part
  of the feature;
* performance work is not deferred until the end: each milestone states its
  maximum latency or data-size constraint;
* malformed and incomplete input is covered at every stage because an editor
  mostly asks the server to analyze unfinished code.

The first milestone intentionally produces a useful VS Code loop before
completion, navigation, or project-wide analysis.  Basic highlighting must not
wait for the semantic engine.

Architecture and boundaries
===========================

The planned implementation is divided into three independently testable
components:

``crates/enaml-lsp``
    A Rust library and executable implementing document state, analysis, and
    LSP transport.  The library is protocol-testable without starting a
    subprocess.

``tools/vscode``
    The VS Code extension.  It registers the Enaml language, starts and stops
    the server, provides a TextMate fallback grammar, and contributes settings
    and commands.  ``tools/vscode/README.md`` is the user-facing compatibility
    contract for setup, settings, currently supported features, and current
    limitations.

``tests/lsp``
    Cross-language fixtures and a protocol driver.  Fixtures assert LSP ranges,
    UTF-16 positions, diagnostics, tokens, edits, and locations independently
    of the VS Code UI.

The LSP server consumes the lossless Rowan tree from ``enaml-parser`` and never
uses the PyO3 AST-lowering path.  Rowan has two distinct representations in
this architecture:

``GreenNode``
    The immutable, lossless, structurally shared parser output owned by the
    snapshot's parse result.  It is the persistent syntax representation.

``SyntaxNode`` red view
    A transient cursor view created from the green tree.  It supplies absolute
    ranges, parent and ancestor links, sibling traversal, and token lookup.
    Typed Enaml syntax accessors should use this view for structural extraction.

The red view is not a second tree to persist alongside the green tree.  Red
nodes are Rowan cursors whose lifetimes may keep their parent paths resident;
the LSP must not store them in snapshots, project indexes, futures, or
cross-task state.  Index construction may hold one red root for one ordered
build, and a request may create a short-lived red root when it needs structural
navigation.  Results must be copied into owned ranges, kinds, identities, and
query records before that view is dropped.

When later code must remember a syntax location, it must use a
``SyntaxNodePtr`` or typed ``AstPtr`` together with the snapshot generation or
source fingerprint.  A pointer without its version identity is not a valid
cross-request reference.  The pointer is resolved against a newly created red
root of the matching snapshot; it is never treated as a live node.

This keeps parser lowering and editor analysis as separate dependency paths:

.. code-block:: text

   enaml-lexer -> enaml-syntax -> enaml-parser -> green tree
                                                    |
                                                    v
                                         transient Rowan red view
                                                    |
                                                    v
                                     owned syntax/semantic index -> protocol

   Python AST -X-> enaml-lsp

LSP implementation steps must preserve the following invariants:

* text edits and parser offsets are converted at one boundary;
* all positions sent to a client use UTF-16 line/column units;
* CRLF, Unicode, BOM-bearing, and PEP 263 encoded files have explicit tests;
* stale results from an earlier document version are never published;
* parse errors do not discard the previous useful project index;
* diagnostics and highlights do not require successful compilation;
* semantic analysis never guesses a concrete result for a runtime-generated
  dynamic name;
* a parent-scope requirement is represented separately from an ordinary
  unresolved name;
* persistent snapshot and project state contain owned green-backed data and
  indexes, never live red nodes or tokens;
* structural queries use the red view, typed syntax accessors, or versioned
  syntax pointers rather than line splitting or same-name matching;
* every syntax pointer or semantic identity is scoped to a document generation
  or source fingerprint and cannot be reused with an unrelated parse.

Every change which adds, removes, or changes an editor-visible LSP capability
must update ``tools/vscode/README.md`` in the same change.  The feature table
must describe reachable behavior rather than planned helper code, and the
change must include extension-host or executable protocol evidence for every
newly advertised capability.

Salsa-backed incremental analysis
=================================

The LSP will use Salsa as its incremental analysis database.  The parser remains
responsible for producing a green Rowan tree, and Salsa is responsible for
memoising the deterministic analyses derived from that tree.  Salsa is not a
replacement for the parser, Rowan, the protocol layer, or the persistent
project cache.

The primary unit of reuse is an unchanged document analysis, not an individual
LSP response.  The same indexed facts will feed symbols, semantic tokens,
completion, hover, definition, diagnostics, and later project-wide queries.
Request-position values and protocol result objects must not be Salsa inputs:
doing so would permit every cursor position or requested range to create a
long-lived cache entry while repeating the same underlying tree work.

Ownership and data boundaries
-----------------------------

The server has four distinct owners:

``DocumentStore`` or its replacement
    Owns the protocol liveness map: open documents, accepted LSP versions,
    generations, close state, and freshness checks.  It is allowed to refer to
    a Salsa document input, but must not contain a second parse or semantic
    index.

Salsa database
    Owns immutable inputs and memoised derived values.  Its inputs contain a
    stable file identity, normalized source text, parser target version, and
    workspace analysis configuration.  LSP document versions are deliberately
    not query dependencies: a newer version with identical normalized text
    must refresh publication freshness without discarding valid analysis.

Green-backed parse result
    The result of the parse query.  It owns an immutable Rowan ``GreenNode``
    (directly or through the parser's ``Parse`` type) plus parser diagnostics
    and target-version facts.  It is shared by all analyses for that source.

Owned red-tree extraction
    The result of the syntax-index query.  It contains only owned, thread-safe
    records such as kinds, names, text ranges, parent indexes, scopes, symbols,
    token records, and versioned syntax pointers.  A tracked query result must
    never contain a red ``SyntaxNode``, ``SyntaxToken``, iterator, or cursor
    lifetime.

An indexed query may create one transient red root and perform one ordered
walk.  It must copy every fact needed by downstream queries before that root
is dropped.  Resolving an ``OwnedSyntaxPointer`` is allowed to create a new,
short-lived red root against the matching parse result, but pointer resolution
is not a way to carry a live red cursor through the database.

Input and query graph
---------------------

The initial database graph is:

.. code-block:: text

   FileId + normalized source + parser target
       |
       +--> parse_document ----------------> parser diagnostics
       |         |
       |         +--> syntax_index -------> owned tokens
       |                  |                 owned syntax/parent records
       |                  |                 scopes and declarations
       |                  |                 name occurrences
       |                  |                 folding and symbol relationships
       |                  +--> document facts
       |                  +--> scope/name index
       |                            |
       |                            +--> parent-scope contracts
       |                            +--> name resolutions
       |
       +--> line_index

   Analysis configuration
       |
       +--> semantic summary
       +--> dynamic diagnostics
       +--> completion policy

   syntax + scope + contract facts
       |
       +--> document symbols
       +--> folding ranges
       +--> semantic-token records
       +--> semantic classification signature
       +--> local and parent-scope diagnostics

``syntax_index`` is initially allowed to absorb the current
``SnapshotAnalysis`` and ``SymbolTable`` construction so the first migration
does not change semantics.  That extraction is the only query permitted to
make a full red-tree pass.  As a feature moves to the index, it must stop
calling ``parse().syntax().descendants()`` or scanning every token in its
request handler.  Frequently used facts should migrate from helper-specific
traversals into the owned index rather than creating a second memoised query
which independently traverses the full tree.

The owned index must expose efficient lookup operations which do not need a red
tree:

* token lookup at a byte offset, using sorted owned token records;
* ancestor lookup from a parent pointer or compact parent index for selection
  ranges and context classification;
* declaration and occurrence lookup by range;
* scope and visibility lookup by range;
* ordered child and declaration relationships for document symbols;
* foldable node ranges, including the last meaningful content line;
* instantiation records and owned owner/child relationships for parent-scope
  matching.

In particular, definition, hover, highlight, completion, and selection-range
requests should become lookups and joins over cached facts.  They may compute a
small response at the requested position, but that response must not require a
new full-file traversal.  Range semantic tokens should filter a cached ordered
semantic-token record set and convert it to the LSP delta representation;
they must not perform a second classification pass.

The tracked query implementations must be deterministic.  Their inputs are
source/configuration values, and their outputs are owned analysis values.
Thread-local request IDs, client capabilities, cancellation objects, elapsed
time, logs, and LSP response options are not tracked inputs.  LSP presentation
and protocol concerns stay in an outer request layer.

Invalidation and result reuse
-----------------------------

A source text or parser-target change updates the corresponding Salsa input
once.  Salsa then invalidates the affected parse and its dependants.  A text
edit invalidates that file, not every open file.  A workspace configuration
change invalidates only queries which declare a dependency on the changed
configuration.

Query outputs which are small, owned, and cheaply comparable should implement
equality so Salsa can stop propagation when a derived semantic result did not
change.  This is especially useful for ``semantic_classification_signature``,
parent-scope contracts, export indexes, and protocol-independent diagnostic
records.  The green parse and large structural indexes may use identity-based
results or opt out of deep equality when comparing them would cost as much as
the work being cached; any such opt-out must be confined and documented.

The following cases define the required invalidation behavior:

* a repeated request for unchanged text reuses parse, line, and syntax-index
  results;
* an edit in one document does not reparse or re-index an unrelated document;
* a whitespace or comment edit may reparse the file, but a semantic result with
  equal owned data is reused and must not trigger a semantic-token refresh;
* changing the target Python version re-runs parser and target-dependent
  queries, while leaving configuration-independent workspace file discovery
  unchanged;
* changing diagnostic policy re-runs diagnostics and token subtypes only where
  that policy is declared as a dependency;
* closing an overlay releases its open-document input after freshness-sensitive
  work is cancelled; a closed file may still be represented by a workspace
  file input if project analysis owns it;
* an old result remains valid only inside the request snapshot which created
  it and can never be published after the document generation changes.

Salsa memoisation is in-memory and process-local.  The Milestone 3 persistent
cache remains a separate, explicitly versioned serialization layer.  A server
restart may populate that layer into Salsa inputs or use a validated cached
analysis product; it must not assume Salsa's internal memoisation format is
stable.  Cache corruption, schema mismatch, and cache absence remain explicit
states rather than silently producing incomplete analysis.

Concurrency, cancellation, and protocol freshness
-------------------------------------------------

Protocol notifications are the only code allowed to mutate Salsa inputs.
Request handlers obtain a database snapshot associated with the current file
generation and execute blocking analysis on ``spawn_blocking``.  The async
transport and document map must not be held while a tracked query walks a
tree.

Input updates invalidate or cancel work performed against an older Salsa
revision.  Request-level cancellation remains an independent protocol concern:

* the wrapper checks the existing ``AnalysisControl`` before starting each
  expensive tracked query and before materialising a response;
* a cancelled request never publishes diagnostics, tokens, or semantic refresh
  state;
* shared memoised work must not be poisoned by one request's cancellation;
  partial indexes are never inserted into the cache;
* a long non-shared traversal checks cancellation at deterministic chunk
  boundaries, while Salsa revision cancellation protects long work from
  superseded inputs;
* after a blocking task returns, the existing URI generation, source identity,
  target version, and shutdown checks are repeated before publication.

Concurrent requests for the same unchanged input may share the same parse and
syntax index.  Tests must assert deterministic output and exactly one initial
full index build, not merely that two requests return equal values.

Project-wide extension
----------------------

The same graph expands to project analysis without caching protocol requests:

.. code-block:: text

   workspace roots + configuration
       |
       +--> discovered file set
                  |
                  +--> FileId source inputs
                  |         |
                  |         +--> parse_document
                  |         +--> syntax_index
                  |         +--> file_exports
                  |
                  +--> module/import graph
                            |
                            +--> resolved imports
                            +--> reverse references
                            +--> inherited members
                            +--> workspace symbols

Each ``FileId`` has one authoritative source.  For an open file that source is
the editor overlay; for a closed file it is the last validated disk read or a
validated persistent-cache record.  A watched-file event changes the one input
for that file, allowing Salsa to invalidate its exports and the provable
dependants.  An unrelated file must remain a cache hit.

Project queries must include configuration in their declared dependencies.
Import roots, Python search paths, include/exclude rules, target version, and
analysis schema version cannot be global ambient state read by a query.

Mergeable migration sequence
----------------------------

Salsa is introduced in small steps rather than by replacing the complete
analysis system at once.

.. list-table:: Salsa migration steps
   :header-rows: 1
   :widths: 7 49 44

   * - Step
     - Change
     - Automated acceptance test
   * - S.0
     - Add analysis query counters and establish a regression baseline for
       parse count, red-root count, token pass count, and repeated protocol
       requests.  Document which traversals are expected in each existing
       feature.
     - A 10,000-line fixture records the first and repeated request counts.
       Existing result fixtures and latency gates remain byte-for-byte and
       threshold-equivalent.
   * - S.1
     - Add a Salsa database module and a compatibility ``DocumentSnapshot``
       view.  Move normalized text, target version, and stable file identity
       into inputs without changing LSP behavior.  Source version and
       generation remain in protocol-owned state.
     - Snapshot, retarget, close, cancellation, malformed-input, Unicode, and
       out-of-order-version tests pass.  Two database snapshots of the same
       file input reuse the same parse and line-index results.
   * - S.2
     - Make parsing and line-index construction lazy tracked queries.  Remove
       eager semantic analysis from snapshot construction and retain the
       existing parser-diagnostic contract.
     - Repeated parser diagnostics do not rebuild a green tree.  A parser
       diagnostic request does not construct a symbol table, and an edit
       invalidates only the affected file's parse and line index.
   * - S.3
     - Replace the eager ``SnapshotAnalysis`` build with one ``syntax_index``
       tracked query which owns the ordered token, syntax-record, scope,
       declaration, and symbol data.  Keep its first version as a semantics-
       preserving extraction of ``SymbolTable``.
     - All existing analysis fixtures pass.  The first build creates exactly
       one red root and performs one node/token pass; every subsequent request
       for unchanged input performs zero full passes.
   * - S.4
     - Migrate document symbols, folding, selection, definition, hover,
       highlights, and completion to owned-index lookup.  Eliminate request
       paths which create a fresh red root or rescan every token.
     - Each feature is tested against the same 10,000-line fixture and asserts
       zero full traversals after the syntax index exists.  Stable pointer
       resolution remains covered by replacement and retarget tests.
   * - S.5
     - Memoise parent-scope contracts, parent matches, semantic-token records,
       semantic classification signatures, and semantic diagnostics as derived
       tracked queries.  Materialise full/range token responses and protocol
       diagnostics outside the cache.
     - Repeated full and range token requests classify once.  Whitespace-only
       changes with equal semantic records produce no refresh; semantic
       changes produce exactly one refresh and no stale publication.
   * - S.6
     - Move protocol request execution to database snapshots and add a checked
       cancellation/freshness boundary around tracked queries.  Preserve the
       existing stale-generation tests.
     - The cancellation race suite proves that an edit, close, retarget,
       shutdown, or explicit cancellation cannot publish an old result, and
       concurrent requests share the initial index build.
   * - S.7
     - Extend the graph to project exports, module resolution, reverse
       references, workspace symbols, inherited members, and dependency
       invalidation.  Add cache retention and memory limits for closed files.
     - A three-file dependency graph recomputes only the changed export and
       provable dependants.  A disconnected file remains a cache hit, and
       invalidation order is deterministic.
   * - S.8
     - Add the versioned persistent-cache adapter for validated, closed-project
       files.  Populate Salsa through the normal input boundary rather than
       exposing or persisting Salsa internals.
     - Corrupt, incompatible, and missing cache states are explicit and
       recoverable.  Reopening unchanged sources avoids parser/index
       construction for every cacheable file.

Salsa acceptance gates
----------------------

In addition to the existing milestone gates, Salsa-specific tests must verify
reuse rather than only latency:

* after an initial request on an unchanged 10,000-line document, any sequence
  of document symbols, folding ranges, selection ranges, completion,
  definition, hover, highlights, and semantic tokens creates no additional
  red root and performs no additional whole-document token traversal;
* a repeated cached full-file query remains below 10 ms at p95 on the primary
  development platform, excluding JSON-RPC serialization;
* a one-file edit does not increment parse or syntax-index counters for any
  unrelated open or indexed file;
* when the semantic signature is unchanged, no
  ``workspace/semanticTokens/refresh`` notification is sent;
* all counters and timings omit document text, identifiers, URIs, and paths
  from production telemetry;
* memory use is bounded for request positions and ranges: the database stores
  per-document facts and per-project facts, not a cache entry for every LSP
  position.

The latency threshold may be tightened, but the zero-whole-document-rescan
assertion is the primary correctness condition for the caching work.  Failing
cache hits must be diagnosed explicitly rather than hidden behind a second
uncached implementation.

Milestone 0: protocol, highlighting, and VS Code smoke loop
===========================================================

The exit condition for this milestone is an editor loop in which VS Code
recognizes ``.enaml``, highlights an incomplete file, launches the server, and
shows parser diagnostics without running an Enaml application.

.. list-table:: Milestone 0 steps
   :header-rows: 1
   :widths: 7 51 42

   * - Step
     - Change
     - Automated acceptance test
   * - 0.1
     - Add ``enaml-lsp`` to the Cargo workspace with a library and a no-op
       executable.  Neither LSP protocol types nor a transport are required by
       this step.
     - ``cargo test -p enaml-lsp`` and ``enaml-lsp --version`` succeed; the
       workspace ``cargo check`` remains green.
   * - 0.2
     - Add a TextMate grammar under ``tools/vscode/syntaxes`` covering Python
       tokens, Enaml keywords, ``enamldef``/template declarations, declarations,
       child identifiers, and all binding operators.
     - Grammar unit tests tokenise a representative valid file and an
       incomplete operator block; expected scopes are checked for every Enaml
       construct.
   * - 0.3
     - Add the minimal VS Code extension manifest.  Register ``.enaml`` as the
       ``enaml`` language and attach the TextMate grammar and a conservative
       language configuration for comments, brackets, and indentation.
     - Extension-host tests load a ``.enaml`` fixture, assert the language
       identifier, and observe the expected TextMate token scopes.
   * - 0.4
     - Add conversion functions between parser byte offsets and LSP UTF-16
       positions, including line-ending handling.
     - Table-driven tests cover ASCII, non-BMP Unicode, combining text, CRLF,
       final newlines, invalid ranges, and round trips at every UTF-16
       boundary.
   * - 0.5
     - Add an owned document snapshot containing URI, version, decoded UTF-8
       text, and a parse result.  No mutable cache is shared with protocol
       handlers.
     - A fixture with a coding cookie and Unicode round-trips through the
       snapshot, and the snapshot reports stable Rowan text and diagnostics.
   * - 0.6
     - Add an in-process protocol harness and implement ``initialize``,
       ``initialized``, ``shutdown``, and ``exit``.  Advertise only implemented
       capabilities.
     - A scripted handshake asserts capabilities and that premature or
       repeated shutdown requests obey LSP rules.
   * - 0.7
     - Add stdin/stdout transport to the executable, with framing, malformed
       message handling, and logs directed to stderr or a file.
     - A subprocess test sends ``Content-Length`` messages and verifies
       responses and exit codes without contaminating stdout.
   * - 0.8
     - Implement full-text ``textDocument/didOpen``, ``didChange``, ``didClose``,
       and document version replacement.  Reparse only the replaced document.
     - Protocol tests verify parse updates, close removal, out-of-order
       versions, and that a closed document cannot be queried.
   * - 0.9
     - Implement ``textDocument/publishDiagnostics`` for parser and target
       Python-version diagnostics, including severity and stable source ranges.
     - A valid document publishes an empty list; malformed fixtures assert
       exact messages, ranges, versions, and clearing after repair.
   * - 0.10
     - Launch ``enaml-lsp`` from the VS Code extension.  Resolve the executable
       in order from a user setting, a bundled path, and ``PATH``; never invoke
       a shell.
     - Mock-launcher tests verify each resolution path and argument list.  An
       extension-host smoke test launches the real test server.
   * - 0.11
     - Add the VS Code output channel and settings for trace level, extra
       environment, and ``enaml-lsp`` path.  Add commands to restart the server
       and open its log.
     - Extension unit tests assert command registration and redacted settings;
       the restart command is observed to terminate and relaunch the process.
   * - 0.12
     - Advertise and implement full-document semantic tokens for lexical roles:
       comments, strings, numbers, Enaml keywords, Python keywords, operators,
       and declarations visible from syntax nodes.
     - A multiline semantic-token fixture decodes the relative token format,
       asserts exact ranges and types, and covers an incomplete document.
   * - 0.13
     - Add a single VS Code end-to-end fixture containing a valid ``enamldef``,
       a malformed binding, and an unfinished child body.
     - The extension-host test asserts TextMate activation, semantic-token
       responses, and diagnostics before and after fixing the binding.

Milestone 0 performance gate
----------------------------

For a 1 MiB document on the primary development platform, open-to-first-parser-
diagnostic must be below 500 ms, and full semantic tokens must be below 150 ms
after parsing.  These thresholds are measured by a repeatable benchmark test;
they may be tightened but not silently removed.

Milestone 1: Rowan-backed document intelligence
===============================================

This milestone adds cheap syntax intelligence that does not depend on a
workspace index.  Each request must return useful data for incomplete syntax.

.. list-table:: Milestone 1 steps
   :header-rows: 1
   :widths: 7 51 42

   * - Step
     - Change
     - Automated acceptance test
   * - 1.1
     - Add typed Rowan queries for declarations, child definitions, bindings,
       attributes/events, aliases, declarative functions, and templates.
     - Snapshot tests assert one stable query result per construct and no
       result from a similarly spelled construct in a Python expression.
   * - 1.2
     - Implement document symbols for Enaml top-level definitions and Python
       module-level definitions.  Include accurate selection ranges.
     - A symbol fixture asserts the complete hierarchy and ranges, including
       duplicate names and incomplete declarations.
   * - 1.3
     - Extend document symbols with child definitions, declarations, bindings,
       and declarative functions.  Use the Enaml tree as the nesting model.
     - A nested component fixture asserts parent/child symbol relationships
       and stable fallback names for anonymous children.
   * - 1.4
     - Implement selection range from token to expression, binding/declaration,
       child, and ``enamldef`` or template.
     - Cursor tests assert the full expansion chain at operators, identifiers,
       indentation, and malformed syntax.
   * - 1.5
     - Implement folding ranges for Python blocks and Enaml child, template,
       and operator blocks without requiring valid syntax around the block.
     - A fixture compares exact folding ranges and verifies a missing
       ``DEDENT`` still folds to end of file.
   * - 1.6
     - Implement document highlights for the same syntactic declaration and
       its local references inside one Enaml body.
     - Fixtures cover shadows, duplicate declarations, IDs, attributes, and
       references inside binding expressions.
   * - 1.7
     - Add semantic token subtypes for component class, child identifier,
       attribute declaration, attribute use, event, alias, template, declarative
       function, and binding operator.
     - A fixture verifies each subtype and checks that the TextMate fallback is
       cleanly overridden rather than producing duplicate tokens.
   * - 1.8
     - Implement range semantic tokens using the same classifier as full tokens.
     - For every full-token fixture, range requests at interior boundaries
       return precisely the intersecting tokens with valid delta encoding.
   * - 1.9
     - Add semantic-token refresh notification plumbing and invoke it after a
       classification-relevant document or configuration change.
     - The in-process client records exactly one refresh per affected change
       and none after whitespace-only edits with unchanged classification.
   * - 1.10
     - Add server-side request cancellation for document requests before any
       expensive operation.  Cancelled requests must not publish diagnostics or
       tokens for a newer version.
     - A blocking test cancels a request, advances the document version, and
       verifies no stale response or notification is emitted.

Milestone 1 performance gate
----------------------------

Document symbols, folding, highlights, and range selection on a 10,000-line
file must return below 50 ms after its parse is available.  Full semantic tokens
must remain linear in source length and allocate no token type outside the
advertised legend.

Milestone 2: local names and parent-scope contracts
==================================================

This is the minimum semantic model for Enaml.  A name is resolved against
lexical locals, the bound object's members, declaration-local names,
ancestor-provided names, then module globals.  Unresolved names which can be
provided by an ancestor are recorded as requirements, not treated as ordinary
undefined Python names.

.. list-table:: Milestone 2 steps
   :header-rows: 1
   :widths: 7 51 42

   * - Step
     - Change
     - Automated acceptance test
   * - 2.1
     - Build a file-local symbol table for Python functions, classes, imports,
       assignments, arguments, comprehensions, and exception targets.
     - Python/Enaml scope fixtures assert symbol kind, declaration range, and
       visibility at each name use.
   * - 2.2
     - Add Enaml declarations to the symbol table: ``attr``, ``event``, ``const``,
       alias, child ID, ``func``, override, and template parameter.
     - One fixture per declaration asserts declaration and shadowing behavior;
       duplicate declaration diagnostics remain out of scope here.
   * - 2.3
     - Model the implicit ``self`` namespace for bindings and declarative
       function bodies.
     - Fixtures prove that an implicit member reference and ``self.member``
       resolve to the same declaration while local assignment shadows the
       implicit member.
   * - 2.4
     - Model template parameters, const values, generated IDs, and template
       instantiations as a distinct scope.
     - Positive and negative name-resolution fixtures cover valid generated
       IDs, missing IDs, variadic arguments, and invalid bindings.
   * - 2.5
     - Add a name-resolution result enum distinguishing local, ``self``,
       child/alias, ancestor requirement, global/import, unknown dynamic, and
       unresolved states.
     - A table-driven resolver test asserts the state and source declaration,
       or requirement owner, for every name in a scope ladder fixture.
   * - 2.6
     - Infer the set of ancestor-scope requirements for each ``enamldef`` and
       template.  A requirement includes name, use ranges, and whether a member
       type is known.
     - A contract snapshot lists exactly one requirement per name and all use
       ranges for repeated references.
   * - 2.7
     - Apply Enaml conservative-analysis rules at definition sites: do not emit
       an undefined-name diagnostic for a name represented as an ancestor
       requirement.
     - A fixture containing only a child definition publishes no undefined-name
       error for ``model`` and records ``model`` in the definition contract.
   * - 2.8
     - Match child requirements to declarations visible in a concrete parent
       instantiation.
     - Fixtures cover a satisfied parent member, an unsatisfied root
       requirement, an intermediate ancestor provider, and a shadowed provider.
   * - 2.9
     - Emit a diagnostic only at concrete instantiation sites where a required
       parent name cannot be supplied.  Add related information at the child
       use that created the requirement.
     - Protocol fixtures assert diagnostic and related ranges for root,
       direct-parent, and grandparent cases.
   * - 2.10
     - Add semantic-token types for ancestor-provided and requirement names.
       Keep unresolved ordinary names separate.
     - A token fixture distinguishes a parent-provided name, a local model
       member, an unknown dynamic name, and an ordinary undefined name.
   * - 2.11
     - Implement hover for local, Enaml, and required-parent names.  Explain
       requirement origin, known provider, or absence of a visible provider.
     - Hover tests assert concise text and links/ranges for each resolution
       state, including an uninstantiated definition.
   * - 2.12
     - Implement go-to-definition within the current file.  For an instantiation
       whose provider is unambiguous, a required-parent use navigates to the
       provider declaration.
     - Fixtures cover zero, one, and multiple candidate providers; ambiguous
       cases return no definition plus a diagnostic rather than a guessed link.
   * - 2.13
     - Add completion for names visible in the current Enaml scope and parent
       scopes.  Label required names as ancestor-provided in completion detail.
     - Completion fixtures verify visibility, filtering, insertion text, and
       exclusion of declarations after an enclosing scope ends.
   * - 2.14
     - Add a conservative diagnostic mode for dynamic names which cannot be
       proven statically.  The default is no false-positive error, with an
       optional hint when explicitly enabled.
     - Configuration tests verify the diagnostic count in normal and strict
       modes for the same dynamic fixture.

Milestone 2 exit demonstration
------------------------------

The following contract must work without running Python:

.. code-block:: enaml

   enamldef ChildView(Label):
       text << model.title

   enamldef MainView(Window):
       attr model: Person
       ChildView:
           pass

``model`` is highlighted as an ancestor-provided name in ``ChildView``.  Hover
describes the requirement, go-to-definition from the concrete child usage
selects ``MainView.model``, and no undefined-name error is emitted.  Removing
``MainView.model`` produces one instantiation-site diagnostic with related
information at ``model.title``.

Milestone 3: project model and cross-file navigation
====================================================

Workspace features may be delivered only after the single-document scope model
is stable.  The project model is a persistent index over open and closed files;
workspace changes invalidate only affected entries.

.. list-table:: Milestone 3 steps
   :header-rows: 1
   :widths: 7 51 42

   * - Step
     - Change
     - Automated acceptance test
   * - 3.1
     - Discover workspace roots and honor editor-provided workspace folders and
       ``didChangeWorkspaceFolders``.
     - Workspace protocol tests assert addition, removal, overlapping roots,
       and files belonging to multiple folders.
   * - 3.2
     - Add deterministic project-file discovery for ``.enaml`` and ``.py``.
       Honour configured include/exclude globs and ignore a symlink loop.
     - Temp-directory tests assert the exact indexed file set and stable
       ordering.
   * - 3.3
     - Persist a per-file export index containing Enaml and Python declarations
       and source fingerprints.
     - Re-indexing an unchanged fixture reuses its entry; changing one file
       replaces only that file's exports.
   * - 3.4
     - Resolve absolute and relative imports between Python and Enaml files
       using configured interpreter/search paths.
     - Import fixtures cover package, namespace package, same-directory,
       missing module, cycles, and ambiguous path cases.
   * - 3.5
     - Resolve ``from ... import ...`` aliases and re-exports without executing
       project code.
     - Resolution tests assert source declarations for direct, aliased,
       wildcard where supportable, and circular re-exports.
   * - 3.6
     - Implement cross-file go-to-definition and type definition for Enaml
       definitions, templates, Python classes/functions, and imported symbols.
     - A fixture graph asserts locations for declarations, aliases, and
       inherited Enaml bases across files.
   * - 3.7
     - Implement workspace symbols with the same symbol-kind mapping as document
       symbols and bounded result counts.
     - Query fixtures assert prefix/fuzzy matching, kind, container name,
       location, and the configured result limit.
   * - 3.8
     - Add a reverse-reference index and implement document/project references.
       Include declaration-only control at call sites.
     - Multi-file fixtures assert references, aliases, imports, definitions,
       child requirements, and template instantiations.
   * - 3.9
     - Implement inherited-member lookup for single-inheritance Enaml
       definitions and ordinary Python base classes available in the index.
     - Fixtures cover overrides, missing bases, cycles, and multiple Python
       bases without attempting unavailable runtime introspection.
   * - 3.10
     - Implement type hierarchy preparation, supertypes, and subtypes.
     - Hierarchy fixtures assert one Enaml parent chain and all indexed direct
       children; unknown external bases remain unknown leaves.
   * - 3.11
     - Subscribe to watched-file changes and invalidate dependants
       transitively but publish only diagnostics whose result changed.
     - A change propagation test observes the invalidation set for a model,
       intermediary import, and unrelated file.
   * - 3.12
     - Add persistent cache versioning keyed by parser/index schema version.
       Corrupt and incompatible cache entries are discarded explicitly.
     - Tests tamper with one cache record and change the schema version;
       indexing recovers without a crash or success-shaped fallback.
   * - 3.13
     - Add an explicitly logged background-index lifecycle and progress
       reporting, with cancellation on shutdown and workspace removal.
     - Protocol tests assert initial, partial, and completed progress plus
       cancellation; no indexing task survives server shutdown.

Milestone 3 performance gate
----------------------------

An initial index of 1,000 files must remain usable: single-file requests may
wait no more than 100 ms for an in-memory lock, and disk I/O occurs outside LSP
request threads.  A one-file edit invalidates only the file and its provable
dependants.  Reopening the same project on unchanged sources must avoid
reparsing all cached files.

Milestone 4: completion, signatures, hover, and documentation
=============================================================

Completion features build in layers so a failure in one provider does not
suppress syntax-only or local-scope completions.

.. list-table:: Milestone 4 steps
   :header-rows: 1
   :widths: 7 51 42

   * - Step
     - Change
     - Automated acceptance test
   * - 4.1
     - Add keyword and syntactic completion at module, Enaml body, child body,
       binding, operator, and template-instantiation positions.
     - Context fixtures assert offered and forbidden keywords at every
       syntactic position, including incomplete colons and operators.
   * - 4.2
     - Add completion for local and imported Python names.
     - Completion tests assert deterministic ranking, filtering, alias text,
       container name, and kind for open and closed workspace files.
   * - 4.3
     - Add completion for component classes, ``enamldef`` bases, and templates.
     - Fixtures assert only valid declaration kinds at each completion
       position and include base-class compatibility where known.
   * - 4.4
     - Add member completion for ``self``, child IDs, aliases, and known parent
       scopes after ``.`` or in a binding context.
     - Fixtures cover inherited members, shadowing, unknown external classes,
       and a provider without a known member type.
   * - 4.5
     - Add attribute/event type data and completion documentation from Atom or
       static Enaml class metadata available to the server.
     - Metadata fixtures assert type, default, read-only status, and event
       details without importing or executing project modules.
   * - 4.6
     - Implement completion resolve for documentation and additional edits;
       unresolved completion must still be insertable.
     - Protocol tests issue resolve after the source file changes and verify
       version-safe behavior or an explicit resolve failure.
   * - 4.7
     - Implement signature help for Python calls and declarative functions.
     - Parameter-list fixtures cover positional, keyword, ``*args``,
       ``**kwargs``, overload selection, and incomplete calls.
   * - 4.8
     - Extend signature help to template declarations and instantiations.
     - Fixtures cover default/specialized parameters, variadic template
       arguments, generated IDs, too few/many arguments, and half-typed input.
   * - 4.9
     - Enrich hover with declared type, declaration documentation, inherited
       origin, and binding-operator semantics.
     - Hover snapshots assert stable Markdown, source ranges, and plain-text
       fallback for clients without markup support.
   * - 4.10
     - Implement document links for supported local modules, documentation
       resources, style selectors, and resource paths.
     - Link fixtures assert target URI, range, escaping, missing-target
       behavior, and non-link strings.
   * - 4.11
     - Add inlay hints for inferred static types and explicit parent-scope
       providers.  Hints are disabled by default and individually configurable.
     - Hint fixtures assert labels, positions, tooltips, client offsets, and
       absence inside a request-disabled category.

Milestone 5: refactoring and code assistance
===========================================

Refactoring is introduced only for symbols with sound static identity.  Dynamic
or runtime-generated names must be reported as non-renamable instead of guessed.

.. list-table:: Milestone 5 steps
   :header-rows: 1
   :widths: 7 51 42

   * - Step
     - Change
     - Automated acceptance test
   * - 5.1
     - Implement ``prepareRename`` for local and project-indexed Enaml/Python
       symbols, excluding keywords, imports which cannot be resolved, and
       ambiguous dynamic names.
     - Fixtures assert the exact rename range and null result at every
       excluded category.
   * - 5.2
     - Implement file-local rename for local symbols and child IDs.
     - Workspace-edit tests apply every edit and compare the resulting text,
       including Unicode offsets and multiple occurrences on one line.
   * - 5.3
     - Extend rename across Enaml and Python files for references with complete
       index coverage.
     - Multi-file edits include declaration, imports, aliases, re-exports, and
       parent-requirement uses; unresolved cases retain a no-op result.
   * - 5.4
     - Add rename-conflict diagnostics before returning edits, rather than
       producing an invalid shadowing result.
     - Tests introduce conflicts in each lexical scope and assert an explicit
       request error and unchanged files.
   * - 5.5
     - Implement will-rename-files for supported ``.enaml``/``.py`` moves and
       corresponding imports.
     - File-operation fixtures compare exact edits for package, relative, and
       direct-module imports, while unsupported cases return no edits.
   * - 5.6
     - Add code actions for adding one missing import when the candidate symbol
       is unique in the index.
     - A diagnostic is converted to one edit; ambiguous candidates create no
       action and never choose the first alphabetical result.
   * - 5.7
     - Add narrowly targeted syntax fixes: insert a missing colon or operator
       counterpart, close a delimiter, and add ``pass`` to an empty child body.
     - Snapshot tests apply each action and parse the repaired result without
       diagnostics.
   * - 5.8
     - Add operator conversion actions only where semantics are safe to explain:
       assignment to default binding, and one-direction bindings to explicit
       alternatives.  Preview text describes the behavior change.
     - Fixtures assert availability, resulting parse, and absence of an
       action for invalid targets.
   * - 5.9
     - Implement code-action resolve to load import information or workspace
       edits lazily.  A stale diagnostic must fail resolution explicitly.
     - Protocol tests resolve fresh and stale actions and verify no partial
       edits escape.
   * - 5.10
     - Implement code lenses for reference counts and template instantiation
       counts, disabled by default.
     - Lens fixtures assert locations and counts; resolve is marked invalid
       after the indexed symbol changes.

Milestone 6: formatting and on-type behavior
============================================

Formatting is deliberately later than semantic analysis because indentation is
semantically meaningful in Enaml.  The formatter must be conservative and must
never rewrite unknown or error-containing subtrees.

.. list-table:: Milestone 6 steps
   :header-rows: 1
   :widths: 7 51 42

   * - Step
     - Change
     - Automated acceptance test
   * - 6.1
     - Define and test a canonical Enaml formatting contract, including
       indentation width, blank lines, operator spacing, and unchanged region
       boundaries.  Do not yet expose formatting.
     - Golden fixtures run as an internal API and assert exact text plus
       byte-for-byte preservation of unsupported constructs.
   * - 6.2
     - Add full-document formatting to clean, parseable documents only.
     - A protocol test applies the edit and verifies identical second-pass
       output; a malformed file returns no edit.
   * - 6.3
     - Add range formatting constrained to complete Rowan subtrees.  The range
       is expanded explicitly when the requested range splits a token or
       hierarchy level.
     - Range tests assert the returned edit range and no changes outside the
       selected complete child/body.
   * - 6.4
     - Add formatting options for tab/space and indent width and reject
       conflicting editor options rather than mix indentation.
     - Option fixtures assert diagnostics/logging and deterministic output for
       every supported combination.
   * - 6.5
     - Add on-type indentation after Enaml colons and binding operators while
       excluding string/comment positions.
     - Editing fixtures assert no edit, one indentation edit, and a dedent
       suggestion at representative cursor positions.
   * - 6.6
     - Add bracket/operator on-type formatting with all edits based on an
       error-tolerant current-tree parse.
     - Randomized malformed-document tests assert no out-of-range edits and
       that applying edits never deletes source text.

Milestone 7: VS Code productization
===================================

The extension is present from Milestone 0; this milestone makes its delivery
and failure handling production-ready.

.. list-table:: Milestone 7 steps
   :header-rows: 1
   :widths: 7 51 42

   * - Step
     - Change
     - Automated acceptance test
   * - 7.1
     - Add a development command to build ``enaml-lsp``, start an extension
       host, and load the repository's Enaml fixtures.
     - A CI script launches the command headlessly and checks the selected
       language/server states.
   * - 7.2
     - Add extension settings for workspace search paths, Python target version,
       diagnostics mode, semantic highlighting, inlay hints, formatting, code
       lenses, and cache location.
     - Schema tests validate defaults, deprecated names, and every setting sent
       in ``workspace/configuration`` responses.
   * - 7.3
     - Add settings-change handling.  Restart only for process configuration;
       update analysis configuration in place where safe.
     - Extension tests record process starts and server configuration
       notifications for each setting category.
   * - 7.4
     - Add actionable startup errors for a missing executable, protocol version
       mismatch, failed handshake, and repeated crash.
     - Each simulated failure produces the expected output-channel entry and
       VS Code notification without an infinite restart loop.
   * - 7.5
     - Add commands to show the Enaml component outline, copy the resolved
       server path, restart, and clear the analysis cache.
     - Command tests assert registrations, confirmation for destructive cache
       clearing, and exact command arguments.
   * - 7.6
     - Package platform binaries and select the correct binary without a shell
       script.
     - Package tests enumerate supported targets and verify an extension
       archive launches from a path containing spaces.
   * - 7.7
     - Add VSIX signing/release inputs without coupling normal pull-request
       builds to Marketplace credentials.
     - CI proves unsigned pull-request artifacts build and the release job
       fails clearly before publication when credentials are absent.
   * - 7.8
     - Publish extension and server version compatibility data and display an
       update-required error for unsupported combinations.
     - Handshake fixtures cover matching, newer-server, older-server, and
       pre-release versions.

Milestone 8: specialized Enaml tools
====================================

These capabilities are optional custom features after standard LSP behavior is
reliable.  Each uses LSP commands or a documented ``enaml/*`` extension method;
none changes the core protocol implementation.

.. list-table:: Milestone 8 steps
   :header-rows: 1
   :widths: 7 51 42

   * - Step
     - Change
     - Automated acceptance test
   * - 8.1
     - Expose a read-only component-tree model with stable node IDs and source
       locations.
     - Tree fixtures assert every child, generated template child, and
       anonymous node, plus stable IDs across an unrelated text edit.
   * - 8.2
     - Add a binding-graph endpoint showing LHS, operator, static RHS
       dependencies, and generated-handler boundaries.
     - Graph snapshots cover all operators and block bindings; unknown dynamic
       dependencies are labelled unknown rather than omitted.
   * - 8.3
     - Add a parent-scope explanation endpoint listing each ancestor candidate,
       provider declaration, and shadowing relationship.
     - Fixture responses exactly explain the exit demonstration and ambiguous
       provider cases.
   * - 8.4
     - Add an expanded-template model which retains template source locations
       and parameter substitutions.
     - Expansion fixtures cover defaults, specialized parameters, generated
       IDs, variadic arguments, cycles, and incomplete instantiations.
   * - 8.5
     - Validate style selectors and known pseudo-classes/pseudo-elements against
       indexed component kinds.
     - Selector fixtures assert no diagnostics for unknown extension-defined
       selectors and precise diagnostics for statically known invalid ones.
   * - 8.6
     - Add a live-preview command that invokes a separately sandboxed Enaml
       process; the LSP process must never instantiate project code itself.
     - Subprocess tests cover valid preview, compile failure, timeout, process
       termination, and no orphan after closing VS Code.
   * - 8.7
     - Add preview refresh with dependency fingerprints so an edit to a used
       Python or Enaml file schedules one bounded update.
     - Dependency tests assert coalescing, cancellation, one final refresh, and
       no refresh for unrelated files.
   * - 8.8
     - Add an optional debugger mapping for generated binding functions and
       notification handlers.
     - Source-map fixtures assert round trips from generated function position
       to Enaml operator block and back where available.

Milestone 9: reliability and release
===================================

.. list-table:: Milestone 9 steps
   :header-rows: 1
   :widths: 7 51 42

   * - Step
     - Change
     - Automated acceptance test
   * - 9.1
     - Add property tests for every request over arbitrary valid, truncated, and
       malformed Rowan trees.
     - No request panics, emits an out-of-range position, or changes parser
       source text after a fixed number of generated cases.
   * - 9.2
     - Add fuzz targets for JSON-RPC framing, UTF-16 conversions, document
       edits, cancellation, and protocol response serialization.
     - The CI smoke corpus runs each target without sanitizer failures or
       hangs and retains minimized regressions.
   * - 9.3
     - Add a LSP conformance fixture covering initialization, open/change/close,
       diagnostics, completion, hover, definitions, references, rename, and
       semantic tokens.
     - The fixture runs against the executable and asserts a versioned,
       normalized transcript.
   * - 9.4
     - Add structured metrics for parse, analysis, index, and response latency
       behind an opt-in setting.  Exclude source text and identifiers by
       default.
     - Metric tests assert names, units, cardinality limits, disabling, and
       redaction of all user source and path data.
   * - 9.5
     - Add crash reporting that records only the server state needed to
       reproduce a parser/query failure and explicitly excludes source unless
       the user opts in.
     - A forced-panic fixture asserts sanitized output, required version data,
       and no source text under the default configuration.
   * - 9.6
     - Add release packaging checks for server binaries, VSIX contents, licenses,
       checksums, and manifest/server versions.
     - A release dry run verifies every supported artifact and refuses a
       version or license mismatch.

Testing layers
==============

The following layers are mandatory and intentionally overlap:

Unit tests
    Test position conversion, Rowan queries, scopes, index invalidation, and
    formatting without serialization.

LSP library tests
    Invoke a typed server implementation and assert typed request/response data.
    They do not use VS Code.

Subprocess protocol tests
    Drive the real executable over stdin/stdout, including framing, versions,
    cancellation, shutdown, and crash handling.

Fixture conformance tests
    Store concise source fixtures plus normalized expected LSP results under
    ``tests/lsp``.  Markers are defined in a single fixture-format document.

VS Code extension tests
    Test language registration, TextMate scopes, process launch, commands,
    configuration, and semantic highlighting in the extension host.

End-to-end smoke tests
    Open a real fixture in VS Code, observe diagnostics and semantic tokens,
    navigate to a parent-scope provider, and repair an error.

Performance tests
    Measure one named operation per milestone against a checked-in large
    fixture.  Report median and tail latency, then fail only on the documented
    gate.

First release cut
=================

The first publishable release is complete when Milestones 0, 1, and 2 pass,
cross-file definition and references from Milestone 3 are present, and the VS
Code extension can be built from the repository.  It must provide at least:

* ``.enaml`` registration and basic TextMate highlighting;
* Rowan-backed semantic highlighting;
* parser and target-version diagnostics;
* local and ancestor-scope highlighting;
* parent-scope requirement analysis and diagnostics at concrete instantiations;
* hover, current-file definition, project definition for unambiguous imports,
  document symbols, selection ranges, folding, and references;
* completion for visible names, components, templates, and parent-provided
  names;
* full VS Code launch, tracing, restart, and actionable failure reporting;
* protocol, subprocess, extension-host, and cross-platform packaging tests.

Live preview, formatting, code lenses, call hierarchy, and debugger integration
are deliberately not blockers for the first release.
