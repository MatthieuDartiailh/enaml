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
* apply the action in a temporary snapshot;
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
* a passing "nonempty edit/action" assertion is insufficient.
