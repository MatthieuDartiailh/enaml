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
* open-document precedence;
* the persistent per-file index;
* import and export graphs;
* reverse references;
* invalidation state;
* a background index worker;
* cancellation and shutdown state.

Feature helpers must be dependencies of this service rather than independent
APIs invoked only by unit tests.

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
the first match by ordering.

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
``includeDeclaration`` must be implemented exactly, including aliased imports.

M3.7: Build path-based dependency invalidation
---------------------------------------------

Derive dependency edges from resolved imports.  Invalidate a changed file and
only its provable transitive dependants.  Handle relative imports, package
initializers, re-exports, and cycles.  Publish a diagnostic only if the
diagnostic result changed.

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
success-shaped project.  Test tampering and schema changes.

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
* background indexing remains cancellable.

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
* a real 1,000-file benchmark or an explicitly blocked environment reason.

An implementation which passes only because helpers are called directly does
not satisfy Milestone 3.
