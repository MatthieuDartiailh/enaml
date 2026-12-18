.. _lsp_integration_review1_m3:

=====================================
LSP integration review 1: Milestone 3
=====================================

This document is the milestone-specific companion to
:ref:`lsp_integration_review1`.  The central document contains the common
protocol foundations, implementation rules, shared test matrix, and final
review discipline which apply here.

Milestone 3 remediation
=======================

Salsa and red-tree baseline
---------------------------

Milestone 3 extends the Salsa analysis database used by
``DocumentSnapshot``.  The process-local database now memoises parsing, line
indexes, and the canonical syntax index by normalized source text and parser
target version; equal source inputs share owned results even when their
protocol URIs or document versions differ.  Document versions, generations,
open/close state, and publication freshness remain outside Salsa.

The project layer must use the same query graph, not create a second parser or
project-specific snapshot cache.  For one normalized source/target key, the
canonical syntax-index query constructs one transient red root and produces
all owned token, syntax, scope, declaration, occurrence, parent-contract, and
symbol records.  A project with many files therefore has one cached red-root
analysis per source/target key, never one shared cross-file red tree and never
several independent red roots for one file.

The project service and background worker must:

* extend the ``DocumentSnapshot`` Salsa compatibility view for open and closed
  files rather than call ``parse.syntax()`` or build a parallel project
  traversal;
* represent every workspace file with one authoritative Salsa source input,
  selected from an open-document overlay, validated disk read, or validated
  persistent-cache record;
* consume the indexed syntax facade, symbol table, occurrence records, and
  generation-qualified syntax pointers produced by M2;
* retain no live ``SyntaxNode`` or ``SyntaxToken`` across a task, cache, or
  project-index boundary;
* persist owned ranges, identities, parser configuration, source fingerprints,
  and schema versions;
* reuse the open snapshot's canonical tracked analysis for project requests;
* perform disk reads, parsing, and index construction outside request threads;
* never recover project records from line splitting, source rereads, or
  same-name scans on the protocol path.

A closed-file index record is invalid for a new snapshot unless its document
identity, parser target version, source fingerprint, resolver/index schema, and
syntax-pointer generation all match.  Request-local cursor lookup may resolve
an owned range against a matching parse result, but it must not rebuild the
file's analysis.  Salsa memo entries and internals are process-local and are
not persistent-cache formats.

M3 prerequisite: manual Enaml baseline
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

M3 may consume the M2 baseline only after M1-R13 and M2-R23 are closed.  Those
items prove that a real VS Code session recognizes keywords, returns an
Outline, resolves attached ``enamldef``/child/template IDs, and treats
``self``/``change`` in notification blocks as sound implicit names.  Project
indexing must not normalize any of those names into unresolved or dynamic
records and then make that incorrect state persistent.

M3.1: Honor initialization workspace data
-----------------------------------------

Receive real ``InitializeParams`` in the Tower-LSP ``initialize`` method and
pass ``rootUri``, ``workspaceFolders``, client capabilities, and initialization
options to the server.  Do not re-parse initialization JSON or reconstruct
default parameters.  Support a client without workspace folders by applying
the documented single-root fallback.

Protocol tests must verify:

* root URI only;
* workspace folders only;
* both root and folders;
* overlapping roots;
* roots added and removed through ``didChangeWorkspaceFolders``;
* files belonging to multiple roots.

M3.2: Own an integrated project service
---------------------------------------

Attach one project service to the Tower-LSP backend.  It may be tested
separately as ``ProjectService``, but the backend must own the service and
invoke it from its typed ``LanguageServer`` methods.  It should own:

* workspace roots and configured discovery rules;
* the mapping from canonical file identity to Salsa input;
* open-document precedence and overlay-to-disk transitions;
* persistent-cache serialization and restoration into Salsa inputs;
* import and export graphs;
* reverse references;
* configuration inputs on which tracked project queries depend;
* a background index worker;
* cancellation and shutdown state.

Salsa input mutation is protocol/background-worker work; tracked project
queries must not read ambient workspace maps, filesystem state, or
configuration globals.  Feature helpers must be dependencies of this service
rather than independent APIs invoked only by unit tests.

M3.3: Implement a real background index lifecycle
------------------------------------------------

Replace status-only methods with an owned worker or task queue.  The worker
must:

* start after initialization and workspace discovery;
* index outside request threads;
* emit explicit progress begin/report/end messages;
* produce logs with document counts and elapsed time but no source text;
* cancel affected work on root removal;
* cancel and join remaining tasks on shutdown;
* leave no task alive after exit.

Use the Tower-LSP client to expose progress.  The backend must not claim
progress for work which was never spawned.

M3.4: Index structural module exports
-------------------------------------

Restrict file exports to module-level declarations:

* Python classes, functions, assignments, and imports;
* Enaml definitions and templates;
* explicit re-exports supported by the resolver.

Nested methods, function locals, inner classes, and component members must be
available to local analysis but not to the module export table.  Every export
must retain declaration range, source fingerprint, and symbol identity.

``file_exports`` is a tracked query over the canonical syntax index and project
analysis configuration.  It must return owned, cheaply comparable records so
an edit whose exports are unchanged can be backdated by Salsa.

M3.5: Complete import and re-export resolution
----------------------------------------------

Build import edges from Rowan syntax rather than line splitting.  Support:

* direct and aliased imports;
* every name in comma-separated and parenthesized imports;
* relative and package imports;
* namespace packages and configured search paths;
* cycles and ambiguous paths;
* direct, aliased, and supported wildcard re-exports.

Each unresolved or ambiguous edge must carry explicit status.  Do not choose
the first match by ordering.  Workspace roots and search paths are Salsa
inputs, and import resolution results depend on them explicitly.

M3.6: Store semantic reference records
---------------------------------------

Replace request-time source rereads and text matching with persisted occurrence
records:

* declaration or reference role;
* target symbol identity;
* source range;
* import alias identity;
* parent requirement identity;
* child or template instantiation target.

References can then answer without disk I/O or lock waits on the request path.
``semantic_references`` is a tracked derived query over file export and
occurrence records.  The persistent cache may serialize its owned output, but
must repopulate the query graph instead of becoming a separate request-time
reference index.  ``includeDeclaration`` is a response-time filter and must be
implemented exactly, including aliased imports.

M3.7: Build path-based dependency invalidation
---------------------------------------------

Derive dependency edges from resolved imports.  Updating one file's Salsa input
must invalidate its exports, edges, and only its provable transitive
dependants.  Handle relative imports, package initializers, re-exports, and
cycles.  Project queries must return comparable owned values where practical
so unchanged exports and diagnostics are backdated.  Publish a diagnostic only
if the diagnostic result changed.

Tests must record the exact invalidation set for:

* a directly imported file;
* a re-export intermediary;
* an unrelated file;
* a package initializer;
* a cyclic component.

M3.8: Correct declaration-first navigation
------------------------------------------

Navigation must resolve the cursor's symbol before interpreting its base:

* an Enaml declaration navigates to its own declaration;
* a base expression navigates to the base declaration;
* an instantiation can navigate to the definition and a second operation can
  navigate to its type definition;
* aliases and re-exports preserve the exposed and underlying locations.

Protocol tests must assert exact ranges rather than only non-empty results.
The resolved cursor occurrence may be an untracked request argument; the
cross-file target, export, and hierarchy facts it joins must remain tracked
source/project queries.

M3.9: Correct inherited member and hierarchy lookup
---------------------------------------------------

Select the requested declaration node and inspect only its body and base list.
Do not merge members from unrelated types in the same file.  Preserve
single-inheritance Enaml behavior, cycles, missing external bases, overrides,
and multiple ordinary Python bases as explicit states.

Type hierarchy must return:

* the one known parent chain;
* all indexed direct children;
* unknown external leaves without guessing.

M3.10: Version and validate persistent cache entries
----------------------------------------------------

Include parser, syntax, resolver, and index schema versions in the cache key.
Store:

* source fingerprint;
* schema version;
* export and dependency records;
* explicit corruption or compatibility status.

Corrupt or incompatible data must be logged or returned through a typed
recovery path, discarded, and rebuilt.  It must not silently produce an empty
success-shaped project.  Restoring a valid record means populating normal
Salsa source/project inputs; no Salsa memo table or internal ID may be
serialized.  Test tampering and schema changes.

M3.11: Integrate every project protocol method
----------------------------------------------

Advertise and implement:

* cross-file ``textDocument/definition``;
* ``textDocument/typeDefinition``;
* ``workspace/symbol``;
* document and project ``textDocument/references``;
* ``prepareTypeHierarchy``;
* ``typeHierarchy/supertypes``;
* ``typeHierarchy/subtypes``;
* watched-file and workspace-folder notifications;
* progress and cancellation messages.

Implement these as typed Tower-LSP ``LanguageServer`` methods, using Tower-LSP
custom methods only where the LSP extension is not part of the trait.  The same
service and persisted reference graph must back each method.  Cancellation
and client progress must flow through Tower-LSP and Tokio rather than a
parallel RPC dispatcher.

M3.12: Restore the Milestone 3 performance gate
------------------------------------------------

Use a 1,000-file project fixture to assert:

* request threads wait no more than 100 ms for an in-memory lock;
* no project request performs source disk I/O;
* a one-file edit invalidates only its provable dependants;
* reopening an unchanged project reuses fingerprints and does not reparse all
  cached files;
* unrelated files remain Salsa cache hits;
* cache-hit requests do not reconstruct the syntax index;
* background indexing remains cancellable.

M3.13: Prove the project layer preserves the canonical snapshot index
----------------------------------------------------------------------

The project layer must add cross-file graph data, not a competing syntax
analysis.  All persisted exports, dependencies, occurrences, inherited
members, hierarchy records, and syntax locations must be derived from the
canonical M2 snapshot index or from records computed from its single red-root
build.

Add instrumentation and source/dependency-boundary tests proving:

* one red root, one full node pass, and one full token pass per normalized
  file source/target key, including when equal content is represented by
  different URI/version wrappers;
* no project module calls ``parse.syntax()`` outside the canonical
  ``syntax_index`` tracked query;
* open-document project requests do not increment snapshot/index construction
  counters;
* closed-file indexing uses the same builder and produces the same export and
  occurrence identities as an equivalent open document;
* project-index and cache types contain owned records only, with no live Rowan
  red nodes or tokens;
* every persisted pointer is generation-qualified and parser-target-aware;
* protocol document-version changes with unchanged normalized text retain the
  Salsa parse/index memo while still advancing publication freshness;
* definition, references, workspace symbols, inherited members, and hierarchy
  consume one integrated persisted index rather than ad hoc source traversal.

The 1,000-file gate must report parser, red-root/index construction, cache
reuse, background indexing, and request latency separately.  A cache hit which
reconstructs a parallel syntax index does not count as reuse.

Milestone 3 exit gate
---------------------

Milestone 3 is complete only when a real client can initialize with workspace
folders, wait for an observed indexing lifecycle, navigate and search across
files, query references and hierarchy, change a file, and see targeted
invalidation.  No project feature may exist only as an unattached helper.

The Milestone 3 follow-up is rejected if background indexing is represented
only by a status field, counters, or a unit-test helper.  Review evidence must
include:

* a spawned Tokio task observed through Tower-LSP progress;
* the exact task cancellation path on root removal and shutdown;
* protocol requests for every advertised project capability;
* reference counts from persisted semantic occurrences, not source reads or
  substring scans;
* exact invalidation sets through resolved dependency edges;
* cache corruption and schema-version recovery with an observable log or
  explicit result;
* unrelated workspace changes do not invalidate an indexed file's in-flight
  request;
* M3.13's one-red-root, owned-record, and no-live-node invariants are enforced
  by counters and source/dependency-boundary tests;
* unchanged open or cached files have zero additional parser or index
  construction on definition, references, workspace-symbol, member, and
  hierarchy requests;
* equal project source/configuration queries return the same tracked result
  identity, while changed dependencies invalidate only their reachable
  dependants;
* a project cache schema change invalidates only records whose schema differs
  and cannot downgrade to an unqualified range/name lookup;
* every newly implemented user-visible capability updates
  ``tools/vscode/README.md`` in the same change;
* M1-R13 and M2-R23 extension-host evidence passes before project indexing;
* a real 1,000-file benchmark or an explicitly blocked environment reason.

An implementation which passes only because helpers are called directly, which
creates a second project syntax index, or which stores/resolves live red nodes
does not satisfy Milestone 3.
