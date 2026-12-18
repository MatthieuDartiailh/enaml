.. _lsp_integration_review1_m5:

=====================================
LSP integration review 1: Milestone 5
=====================================

This document is the milestone-specific companion to
:ref:`lsp_integration_review1`.  The central document contains the common
protocol foundations, implementation rules, shared test matrix, and final
review discipline which apply here.

Milestone 5 remediation
=======================

Salsa and red-tree baseline
---------------------------

Refactoring correctness depends on the Salsa identity/index boundary.  Rename,
references, file operations, code actions, syntax fixes, and code lenses must
operate on owned results from tracked symbol and occurrence queries, not on
freshly rediscovered source text, a second red tree, or position-keyed
response caches.

The Milestone 5 implementation must:

* prepare targets from the cached resolver and generation-qualified identity;
* collect references from M3's persisted semantic occurrence graph;
* obtain diagnostic, operator, delimiter, and declaration ranges from the
  shared syntax facade and snapshot index;
* retain no live ``SyntaxNode`` or ``SyntaxToken`` in action/lens/rename
  resolve data or asynchronous tasks;
* reject stale operation data by document version, source fingerprint, parser
  target version, project index generation, and diagnostic fingerprint;
* perform exact simulation against text plus the canonical tracked
  parse/syntax-index queries;
* use at most one fresh parse/one-red-root snapshot analysis for each complete
  candidate document simulation, never one parse per proposed edit or symbol;
* represent each simulated candidate as a new normalized source/target input
  in a simulation Salsa view, allowing repeated proposed states to reuse parse
  and analysis results without modifying live document inputs.

A simulated edit is a new parse generation.  Any resulting syntax pointers
belong only to that simulated snapshot and must not be substituted into the
original document state.  The returned workspace edit contains owned source
ranges and URIs only.  Protocol action/resolve IDs and document versions are
freshness records outside Salsa; they must select, not become dependencies of,
the underlying tracked analysis.

M5 precondition: refactor only modeled implicit and explicit IDs
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Rename and code assistance must distinguish declarations from synthetic
implicit names.  Attached ``enamldef`` IDs and child IDs are explicit
declarations and may be rename targets only when their identity and complete
reference set are sound.  ``self`` and notification ``change`` are implicit
context names; ``prepareRename`` must reject them rather than inventing a
rename declaration.  Code actions and syntax fixes must not replace or
remove these names while editing nearby operators or child headers.

M5.1: Implement refactoring methods on the Tower-LSP backend
-------------------------------------------------------------

Advertise and implement:

* ``prepareRename`` and ``textDocument/rename``;
* ``textDocument/codeAction``;
* ``codeAction/resolve``;
* ``workspace/willRenameFiles``;
* ``textDocument/codeLens`` and ``codeLens/resolve``;
* code-lens refresh where required by client capabilities.

Implement each standard request through the corresponding
``LanguageServer`` method.  Register a Tower-LSP custom method only for an
actual protocol extension, not for a standard LSP method.  The absence of a
valid operation must be represented by ``null``, an empty result, or an
explicit request error according to LSP semantics.  No feature may exist only
in a module-level test.

M5.2: Make prepare-rename sound
------------------------------

Before returning a rename range:

* resolve the occurrence to a stable symbol identity;
* reject keywords and comments;
* resolve imports through the project model;
* reject unresolved, ambiguous, circular, or dynamic targets;
* reject incomplete symbols whose complete reference set cannot be proven.

Add exact-range fixtures and one ``null`` fixture for every excluded category.

M5.3: Rework local and cross-file rename
-----------------------------------------

Build the rename edit set from semantic occurrence records.  Include only
occurrences whose resolved target identity equals the prepared identity.
Cross-file support must:

* update declarations and references;
* distinguish local imports and aliases;
* update re-exports and parent-requirement uses;
* preserve unrelated same-named scopes;
* return no edit when index coverage is incomplete.

Apply edits in reverse position order only after exact edit simulation.
Unicode and multiple-occurrence-on-one-line fixtures must compare complete
post-edit text.

All edits for one target in one candidate document are simulated in one
tracked candidate analysis.  A provider must not create a query keyed by every
individual proposed edit or by every symbol occurrence.

M5.4: Produce conflict errors without partial edits
---------------------------------------------------

Before returning a workspace edit, test the proposed name in every affected
lexical scope.  Detect:

* shadowing or redeclaration conflicts;
* import-binding collisions;
* Enaml member and child-ID collisions;
* conflicts between project exports and aliases.

Return one explicit request error describing the first actionable conflict.
Do not emit a partial workspace edit.  Protocol tests must prove the source
files remain unchanged.

M5.5: Correct Windows and cross-file workspace edit URIs
--------------------------------------------------------

Use the shared path-to-URI implementation for every edit.  Assert
``file:///C:/...`` for drive paths and canonical percent-escaping.  Every edit
must point to the document containing the edit, not the moved document's old
or new resource.

M5.6: Resolve file moves as module moves
----------------------------------------

For ``willRenameFiles``:

* identify old and new module names relative to package roots;
* record the importer URI with each edit;
* update every exact import module token;
* preserve direct, aliased, from-import, and relative-dot forms;
* handle directory moves and unchanged stems;
* return no edits for unsupported or ambiguous transformations.

Build a dry-run edit model first, merge overlaps explicitly, and reparse the
result before returning edits.

M5.7: Generate uniquely resolvable missing imports
--------------------------------------------------

Use project resolution to find candidates.  Return an action only when one
symbol and one import path are uniquely valid.  Derive the import from package
boundaries and the source document's module, including relative imports when
appropriate.  Ambiguous candidates and unresolvable module paths produce no
action.

M5.8: Correct narrow syntax fixes
---------------------------------

For delimiter, colon, operator, and empty-body fixes:

* base indentation on the target Rowan node;
* place ``pass`` one level inside an Enaml child;
* replace exact token ranges, not lines of similar text;
* apply the action in a temporary source input and query result;
* reparse and reject the action if the target diagnostic remains or unrelated
  diagnostics are introduced.

M5.9: Correct operator conversion actions
-----------------------------------------

Use parsed operator ranges.  Convert valid bindings with expressions, including
half-typed expressions where the intended operator is unambiguous.  Preview
text must state the semantic effect.  Exclude invalid or semantics-changing
targets.

M5.10: Resolve and version code actions
---------------------------------------

Return lightweight code actions when expensive import or workspace data can be
deferred.  Encode source document version and diagnostic fingerprint in
resolve data.  On resolution:

* reject stale diagnostics explicitly;
* recompute or load the referenced semantic data;
* construct the complete workspace edit atomically;
* emit no partial edits on failure.

Resolve data must be owned and serializable.  It may name a Salsa source key,
symbol identity, diagnostic fingerprint, and project revision, but must not
contain a database handle, tracked-object lifetime, red node, or red token.

M5.11: Derive code lenses from indexed references
-------------------------------------------------

Code lenses must:

* normalize document URI and indexed path consistently;
* use parsed Enaml declarations and template identities;
* count resolved references or template instantiations, not text substrings;
* retain the indexed symbol fingerprint and source version;
* validate those values during ``codeLens/resolve``;
* disappear or explicitly invalidate after a semantic change.

Normal ``enamldef`` declarations must not receive template lenses.

M5.12: Wire code-lens configuration
-----------------------------------

Read and update the VS Code code-lens setting.  When disabled, do not advertise
or return lenses.  When enabled, refresh affected lenses after index changes.
Advertise ``resolveProvider`` only if stale-lens validation is implemented.

M5.13: Apply exact edit and protocol tests
------------------------------------------

For every refactoring and assistance action:

* apply the full returned workspace edit;
* compare resulting source text, not edit presence;
* include Unicode and multiple edits on one line;
* test declaration, alias, re-export, and parent-requirement cases;
* test stale resolution;
* test ambiguous and unresolved no-op cases;
* parse and, where appropriate, reanalyze the result;
* verify the operation is reachable by the advertised protocol method.

M5.14: Prove refactoring consumes the canonical identity/index pipeline
-----------------------------------------------------------------------

Add a shared operation-validation layer before edits or actions are returned:

#. resolve the requested occurrence from the snapshot index;
#. load the complete target identity and semantic occurrence set;
#. validate completeness, document/project generations, and conflicts;
#. construct one owned dry-run edit model;
#. simulate every affected candidate document through the canonical
   tracked parse/syntax-index queries;
#. recheck identities, diagnostics, and exact resulting text;
#. serialize only owned edits, URIs, and versioned resolve data.

Construction-iteration and source/dependency-boundary tests must prove:

* prepare-rename, rename, code actions, file moves, syntax fixes, and lenses
  do not execute the original source key's red-root or token/symbol-index
  queries again;
* operation implementation modules contain no whole-tree spelling scan,
  line-based edit, or ``parse.syntax()`` outside the canonical simulation
  boundary;
* one candidate document simulation performs exactly one red-root build, one
  node pass, and one token pass;
* repeated or equivalent edits in one document share that one simulated Salsa
  result;
* action/lens/rename resolve data contains no live red cursor and is invalid
  after any required snapshot or project generation changes;
* unrelated documents do not invalidate a valid operation;
* stale, ambiguous, and incomplete operations return an error or no-op without
  performing a speculative edit on the live document;
* resolving an action or lens does not mutate the live analysis database until
  the caller independently accepts and publishes a document/workspace change;
* unrelated project inputs do not cancel or invalidate a live operation
  unless one of its declared tracked dependencies changed.

Milestone 5 performance tests must measure identity lookup, occurrence
collection, edit simulation, and post-edit reanalysis separately.  The
operation must remain bounded by the affected identity and document edit set;
it must not degrade into a workspace-wide name or source rescan.

Milestone 5 exit gate
---------------------

Milestone 5 is complete only when clients can perform sound local and project
rename, receive conflict errors instead of destructive edits, request
file-move edits, resolve code actions safely, and receive accurate opt-in code
lenses.  All text edits must be exact, URI-correct, Unicode-correct, and based
on semantic identity.

The Milestone 5 follow-up is rejected unless every action is both reachable and
applied in tests.  In particular:

* rename tests must apply all edits and compare complete resulting text;
* comments, strings, siblings, and shadowed scopes must remain unchanged;
* unresolved and ambiguous rename targets must return the required no-op or
  error, not a first result;
* all workspace-edit URIs must be valid on Windows and point to the importer
  document that contains the edit;
* code actions must be tested fresh and stale through ``codeAction/resolve``;
* file-move tests must include qualified, relative, package, and directory
  moves;
* lens counts must derive from the semantic reference index and pass through
  ``codeLens/resolve`` invalidation;
* a change to an unrelated document must not invalidate or stale a valid
  rename, action, or lens result;
* all applied edits and ranges remain exact on normalized BOM/CRLF/Unicode
  source;
* M5.14 proves zero additional syntax/index construction for the original
  snapshot and exactly one canonical simulation build per candidate document;
* equivalent candidate text reuses the same Salsa parse/index results, while
  operation freshness remains governed by document/project generations;
* no operation carries a live red node or unqualified syntax pointer into
  asynchronous resolve state, project cache data, or workspace edits;
* rename distinguishes explicit attached IDs from implicit ``self``/``change``
  and never edits a synthetic context name;
* fixtures cover a rename from an attached Enaml ID through sibling references
  and a separate null result for ``self`` and notification ``change``;
* every rename, action, move, fix, and lens is demonstrated through its typed
  Tower-LSP method and, where exposed by VS Code, through an extension-host
  request or command;
* stale and unrelated-document overlap tests prove the operation generation
  checks independently;
* newly advertised refactoring/configuration features are added to the
  supported-feature table in ``tools/vscode/README.md`` in the same change;
* a passing "nonempty edit/action" assertion is insufficient.
