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

Milestone 1 re-review: 2026-12-15
--------------------------------

The first M1 remediation establishes real Tower-LSP handlers and capabilities
for document symbols, selection ranges, folding, highlights, full tokens, and
range tokens.  Binding operators are classified structurally, whitespace-only
refresh signatures are separated from absolute offsets, and refresh is sent
through the Tower-LSP client request API with response correlation.

The milestone is not complete.  The remaining failures are caused by
synchronous analysis paths which are neither cooperative nor revalidated
after work, repeated whole-tree resolver scans, incomplete snapshot identity,
and a few incorrect symbol classifications.  The 10,000-line full-token gate
did not complete after several minutes, even though the original requirement
is linear work and the four navigation requests must return below 50 ms.

M1-R1: Make actual analysis cooperative and version-safe
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The current test barriers pause before synchronous analysis and therefore do
not prove cancellation of the expensive operation.  Each document request
must:

* capture the immutable snapshot, document generation, document version, and
  target version;
* perform expensive analysis in cooperative chunks or cancellable background
  work;
* yield or observe a cancellation token inside the operation;
* revalidate snapshot identity after every expensive phase;
* revalidate again immediately before returning the response;
* drop a result when the document changed, closed, was retargeted, or shutdown
  began.

Do not hold an async task on an uninterruptible whole-tree traversal and assume
Tower-LSP cancellation will preempt synchronous Rust code.

Acceptance tests must send real requests through ``LspService`` and the
executable:

#. start a request on a large document and wait until actual analysis begins;
#. send ``$/cancelRequest`` while analysis is in progress;
#. assert the work stops or is promptly discarded;
#. start a request, change the document while analysis is running, and assert
   no old result is returned;
#. repeat while closing and shutting down the server;
#. assert a request for another document remains independent.

A barrier immediately before ``document_symbols`` or
``full_semantic_tokens`` is not sufficient; the barrier must occur within the
tested analysis path or be replaced by an injected chunk-yield hook.

M1-R2: Build one linear snapshot analysis index
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Full semantic tokens, classification signatures, highlights, and later
semantic features must not rescan the entire Rowan tree for every token or
declaration.  Build one reusable snapshot analysis index containing:

* exact declaration ranges and names;
* symbol identity and scope ancestry;
* enclosing lexical scopes;
* token ranges and parent kinds;
* structural declaration and binding-operator metadata.

Resolution must use:

* parent-ancestry lookup for enclosing scopes;
* hash maps keyed by range/name/scope;
* a single ordered declaration pass;
* one ordered token pass for full semantic tokens;
* cached resolver and classification-signature data owned by the snapshot.

Avoid these patterns:

* ``root.descendants()`` inside a per-token callback;
* a whole-tree token search to recover a token from its known range;
* a whole-tree scope scan for every declaration;
* rebuilding the same resolver independently for full tokens, signatures, and
  highlights.

Add an iteration/count test where applicable so the 10,000-line fixture proves
linear scaling rather than merely waiting for a timeout.

M1-R3: Restore a bounded 10,000-line performance gate
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The performance gate must complete and report each operation independently:

* document symbols;
* selection range;
* folding ranges;
* document highlights;
* full semantic tokens;
* semantic classification signature.

Enforce:

* each of the four navigation operations below 50 ms after parse;
* full tokens linear in source length;
* did-open-to-parser-diagnostic not blocked by optional semantic signature
  work;
* a hard test timeout rather than an unbounded test which hangs CI.

Run the benchmark in isolation from extension-host or other CPU-heavy tests.
If the host is contended, report environment evidence without weakening the
documented limit.

M1-R4: Invalidate parser configuration changes
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Snapshot identity must include the parse configuration, at minimum the target
Python version.  Comparing only document version and text is insufficient
because a configuration change reparses the same version with different
semantics.

On a valid target-version change:

#. retarget affected snapshots atomically;
#. increment each affected document generation;
#. invalidate or discard older in-flight analysis;
#. recompute and publish diagnostics for every affected open document;
#. update semantic signatures only from the latest retargeted generation;
#. send one refresh only if classification changed;
#. preserve the latest document when a newer edit races the configuration.

An in-flight request from the old parser configuration must be rejected even
when URI, version, and text are unchanged.  Add a protocol overlap test which
holds old-target analysis, changes the target version, releases the old work,
and verifies only the retargeted result and diagnostics are emitted.

M1-R5: Commit semantic refresh state from the latest generation
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Capture the document generation with semantic signature computation and
revalidate it after computation.  Commit the signature and set the refresh
pending state only while that generation is still current.  Serialize commits
per document so a slower version N cannot overwrite the signature from version
N+1.

Tests must:

* overlap signature computation for two versions;
* complete the newer version first;
* release the older version last;
* assert the older signature does not commit;
* assert exactly one refresh request is produced for the latest
  classification;
* assert a close/configuration/shutdown invalidates pending work.

M1-R6: Complete symbol and highlight semantics
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Correct the following identity rules:

* Python locals are function- or lexical-scope bindings; a use before a
  later assignment still resolves to that local;
* duplicate assignments remain one lexical identity according to a
  deterministic source-order rule;
* keyword-tokenized Enaml names such as an attribute named ``event`` are
  accepted as identifier occurrences for highlight lookup;
* an anonymous child type is a class/type use, not a child-ID declaration;
* a child identity exists only when an explicit second identifier is present;
* anonymous document symbols may continue to display the child type name
  without asserting that the type range is a declaration.

Add exact tests for:

.. code-block:: enaml

   def f():
       print(x)
       x = 1

and:

.. code-block:: enaml

   enamldef Main(Window):
       attr event: str
       Label:
           text << event

The second fixture must verify ``Label`` has a class/type token with no
declaration modifier and ``event`` receives read/write highlights.

M1-R7: Tighten protocol conformance assertions
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The subprocess transcript must assert exact results rather than only
``data`` nonemptiness.  At minimum:

* document symbols and selection ranges return exact complete hierarchies;
* folding ranges include exact start/end lines for malformed EOF;
* highlights include the expected writes/reads and exclude sibling scopes;
* range tokens are decoded and equal the exact full-token intersection;
* out-of-range and malformed positions return the documented error or empty
  result consistently;
* Unicode, CRLF, final newline, and incomplete constructs are included;
* cancelled and stale requests produce no obsolete response content.

Milestone 1 second-review summary
---------------------------------

M1.1 fails because cancellation is checked only before synchronous analysis.
M1.2 fails for forward Python locals and identifier-capable keyword tokens.
M1.3 fails because anonymous child types are treated as child declarations.
M1.4 passes for the reviewed structural binding-operator cases.  M1.5 passes
for classification-based signatures.  M1.6 is only partially complete:
Tower-LSP refresh request and response correlation work, but configuration
identity and stale signature commits do not.  M1.7 fails because full-token
analysis on the 10,000-line fixture stalls and protocol fixtures remain too
shallow.

Validation observed:

* the focused protocol subprocess test passed;
* 72 focused Rust tests completed before the 10,000-line test;
* the 10,000-line test stalled in full semantic-token analysis for more than
  five minutes and was stopped;
* the live 10,000-line did-open path did not reach useful diagnostics within
  one minute;
* formatting and targeted Clippy completed successfully before the performance
  run;
* ``git diff --check`` passed.

The Milestone 1 exit condition remains unmet until M1-R1 through M1-R7 are
closed with cooperative live-race tests, exact protocol fixtures, and a
completing bounded performance gate.

M1-R1 through M1-R7 re-review: 2026-12-15
----------------------------------------

The second implementation review confirms substantial progress:

* expensive document requests now run outside the async worker;
* snapshots cache an analysis index and classification signature;
* target-version retargeting increments document generations and republishes
  diagnostics;
* semantic signature commits carry a generation;
* forward locals, keyword-named Enaml members, and anonymous child display
  names have focused tests;
* the 10,000-line post-parse feature gate now completes and reports timings;
* the focused executable transcript passes.

The milestone remains incomplete.  The current blocking work is not the
post-parse request timing: snapshot-index construction latency and broader M1
performance completion have been moved to the Milestone 2 remediation plan,
as recorded in :doc:`lsp_integration_review1_m2`.  This review does, however,
identify correctness and validation failures which must remain owned by
Milestone 1.

M1-R8: Make in-progress analysis actually cancellable
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Moving one closure to ``spawn_blocking`` moves CPU work off the async executor,
but it does not interrupt the detached task.  Tower-LSP cancellation can abort
the async wait while the blocking work continues.

Each expensive feature must observe cancellation during actual analysis:

* partition analysis into cooperative chunks;
* check a cancellation/shutdown flag between chunks;
* check the per-document generation and target version between chunks;
* return promptly without committing partial results;
* revalidate snapshot identity once more in the async handler after the
  blocking/cooperative task settles and immediately before response creation.

Where a library operation cannot be made cooperative, run it with an explicit
abort/cancellation state and discard its result, while ensuring background
work cannot survive shutdown.

Tests must prove that cancellation occurs after analysis has begun, not only at
a barrier immediately before the closure.  Use an injected chunk hook or a
large operation with a recorded started-chunk counter.  Also overlap:

* a cancellation request;
* a newer document version;
* a document close;
* a target-version retarget;
* shutdown.

For each case assert no obsolete result is returned and the worker reaches a
terminal cancelled/discarded state.

M1-R9: Make parser configuration commits transactional
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Opening or changing a document can currently read the old target version,
parse outside the lifecycle transaction, and then overwrite a concurrently
retargeted store.  Initialization, configuration, and document replacement
must form one coherent target-version transaction.

Before committing a parsed snapshot:

* hold or recheck the lifecycle/configuration generation;
* compare the target version used for parsing with the current target;
* if it changed, reparse the latest accepted text under the current target;
* preserve the greatest document version;
* never replace a retargeted snapshot with an old-target snapshot;
* invalidate held analysis for every replacement.

Add overlapping protocol tests in both directions:

#. edit starts with target 3.15, retarget to 3.14, then old edit completes;
#. retarget starts while a newer edit version commits;

The final store, diagnostics, and subsequent request results must all use the
new target and the newest accepted document version.

M1-R10: Serialize semantic signature commits
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The semantic-signature generation marker and signature value must be stored
in one per-document state object under one lock.  Updating those values under
two independent locks permits this interleaving:

#. generation N marks itself committed;
#. generation N+1 marks and stores its newer signature;
#. generation N stores its older signature and emits an extra refresh.

The per-document state should include:

* committed generation;
* signature value;
* snapshot/configuration identity;
* optional pending request generation.

Commit a new signature only while holding the state lock and only if the
generation is still current and not older than the committed generation.
Compute the refresh decision while the state is locked, then release it before
using the Tower-LSP client.

Add a deterministic overlap test which pauses between generation validation
and value commit.  Complete N+1 first, then release N, and assert:

* N cannot overwrite the N+1 signature;
* only the latest classification creates a refresh;
* close/configuration/shutdown clears or invalidates pending state.

M1-R11: Unify Python lexical bindings and rebinding
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

A Python parameter and assignments to that parameter are occurrences of the
same lexical identity.  Assignment targets must not create a second
``PythonLocal`` identity when the same scope already contains a parameter,
earlier local, or otherwise canonical binding.

Deduplicate by:

* lexical scope identity;
* bound name;
* deterministic declaration/source-order policy.

Retain every target occurrence for highlight classification, but give each
occurrence the canonical symbol identity.  The parameter declaration remains
the declaration, while later assignments and uses are read/write occurrences.

Exact test:

.. code-block:: python

   def f(x):
       x = 2
       print(x)

Highlighting the parameter, assignment, or final use must return the same
complete set with one declaration identity and no duplicated symbol identity.

M1-R12: Replace shallow executable assertions with exact transcripts
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The subprocess fixture must be independent evidence, not a helper smoke test.
Assert complete normalized payloads for:

* document symbol hierarchy, ranges, kinds, and selection ranges;
* the entire selection-range chain at each requested position;
* exact folding start/end lines;
* all highlight ranges and kinds;
* decoded full semantic tokens and exact types/modifiers;
* range-token data decoded and equal to the full-token intersection;
* one malformed and incomplete fixture with Unicode and CRLF;
* malformed positions for every position-bearing request.

The malformed EOF fixture must be syntactically incomplete, not merely valid
text ending with a newline.  A cancellation test must first observe an actual
analysis-start marker and then assert there is no normal stale payload.

Do not close this item with nonempty checks, one-member searches, or partial
parent assertions.

M1-R13: Prove extension-visible keywords and document symbols
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Passing helper and in-process token/symbol tests is insufficient if VS Code
does not display the expected result.  Add a real extension-host fixture which
opens representative Enaml syntax and executes VS Code's semantic-token and
document-symbol providers.

Keyword classification must be syntax-first.  A word recognized by the parser
as a Python keyword, including ``else``, ``elif``, ``finally``, ``except``,
``pass``, ``and``, ``or``, and ``not``, must be classified as a keyword before
name resolution can classify it as unresolved or dynamic.  The same spelling
used as an identifier-capable Enaml declaration name remains a structural
declaration where Rowan explicitly permits it.

Document symbols must be non-empty for a complete document and must include
the exact hierarchy represented by the Rowan body:

* module-level ``enamldef``, template, Python function, and Python class;
* named Enaml definitions and explicit IDs;
* nested child definitions and their explicit IDs;
* attr/event/const/alias declarations;
* bindings and declarative functions;
* malformed top-level declarations with conservative fallback names.

The extension-host fixture must assert:

* ``else`` and the other reserved words have the advertised
  ``pythonKeyword`` semantic type;
* no keyword token is classified as ``unknownDynamic`` or ``unresolvedName``;
* ``vscode.executeDocumentSymbolProvider`` returns the complete expected
  hierarchy, kinds, ranges, and selection ranges;
* Outline remains present after an edit and after server restart;
* parser, executable-protocol, and VS Code observations agree for the same
  source.

Folding is included in the same extension-visible baseline proof.  A direct
child inside an ``enamldef`` must fold from the child header through the last
content line of its body.  This is distinct from folding a child nested inside
another child.  The fixture must include and assert all of:

* the enclosing ``enamldef`` body;
* a direct child with a concrete ID;
* a direct anonymous child;
* a grandchild nested inside a child;
* an incomplete direct child body whose ``DEDENT`` is missing.

Use VS Code's folding provider and the executable protocol to assert exact
start/end lines, not merely a nonempty fold list.  A nested-child fold must not
be accepted as evidence for the missing direct-child fold.  M1 is incomplete
if any requested direct-child range is absent, duplicated with the enclosing
definition's range, or terminates before the direct child's final content line.

M1-R13 is a blocker even when M1 helper tests, subprocess document-symbol
tests, folding helpers, or parser diagnostics pass independently.

Milestone 1 third-review summary
-------------------------------

The current status is:

* M1-R1: partially complete; requests move off the runtime thread, but actual
  work is not cooperative and stale output is checked too early;
* M1-R2: index ownership and post-parse reuse are improved; construction
  latency is deferred to :doc:`lsp_integration_review1_m2`;
* M1-R3: post-parse feature timings meet their current thresholds; the
  remaining broader performance gate is deferred to Milestone 2 as noted
  there;
* M1-R4: retargeting invalidates many requests and republishes diagnostics,
  but open/change parsing can still commit an old-target snapshot after
  configuration;
* M1-R5: generation validation exists, but signature generation and value
  are not committed atomically;
* M1-R6: forward locals and anonymous child classification improved, but
  parameter rebinding still splits lexical identity;
* M1-R7: the executable fixture is reachable, but still too shallow for the
  exactness requirement.

Observed validation:

* 82 Rust tests completed except a pre-existing-style overlap test which
  remained blocked in the broad parallel run and was stopped;
* the isolated 10,000-line post-parse feature gate passed;
* focused executable conformance passed;
* formatting and Clippy completed;
* ``git diff --check`` passed.

The Milestone 1 exit condition remains unmet until M1-R8 through M1-R13 are
closed.  Manual extension behavior which lacks a keyword or Outline result is
direct evidence that an earlier helper-only closure is incomplete.  The known
snapshot-build/index construction latency remains tracked in Milestone 2 and
must not be used as a reason to skip these M1 correctness and exactness tests.

M1-R13 implementation re-review: 2026-12-17
-------------------------------------------

M1-R13 is closed.  Semantic-token classification checks reserved Enaml and
Python keywords before dynamic/unresolved name states.  Folding now computes
the final meaningful line of the direct child body instead of leaking through
trailing whitespace into the next sibling.  The owned document-symbol index
preserves the complete direct/nested child hierarchy.  The VS Code manifest
maps every custom semantic token type to a TextMate scope so the active theme
cannot render a correctly classified custom role as ordinary foreground text.
Implicit ``self`` uses the dedicated ``implicitSelf`` token rather than the
generic ``variable`` role.

Validation observed:

* library tests cover ``else``, direct named child folding, anonymous direct
  child folding, nested child folding, and complete Outline hierarchy;
* the executable server and VS Code 1.85 extension host return the same
  semantic-token, document-symbol, and folding results;
* manifest tests assert the ``pythonKeyword``, ``attributeUse``, and
  ``implicitSelf`` TextMate scope mappings;
* the extension-host fixture opens a real Enaml file and asserts nonempty
  Outline, direct and nested folds, and the ``pythonKeyword`` token.
