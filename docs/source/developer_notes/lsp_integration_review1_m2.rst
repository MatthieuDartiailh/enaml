.. _lsp_integration_review1_m2:

=====================================
LSP integration review 1: Milestone 2
=====================================

This document is the milestone-specific companion to
:ref:`lsp_integration_review1`.  The central document contains the common
protocol foundations, implementation rules, shared test matrix, and final
review discipline which apply here.

Milestone 2 remediation
=======================

M2.0: Build the declaration and scope index in linear time
----------------------------------------------------------

Implement the performance-sensitive part of M1-R2 before extending symbol and
scope semantics.  This work is limited to constructing and consuming the
per-snapshot declaration, scope, and occurrence index.  It does not change the
lexer, parser, protocol, cancellation model, or project-wide index.

Use the following small, independently reviewable steps:

#. Lock existing resolver behavior.  Add exact tests for declaration ranges,
   declaration ordering, duplicate Python assignments, forward local uses,
   parameters, child IDs, Enaml members, nested scopes, malformed syntax,
   Unicode, and CRLF.  Record both the returned identities and their enclosing
   scope.
#. Build one ordered Rowan index with the root scope initialized before the
   traversal.  While visiting each node:

   * carry the current lexical scope;
   * record each lexical scope and its parent;
   * associate each token range with its innermost scope;
   * extract declaration candidates from direct structural children;
   * extract the child type and explicit child ID separately.

   The traversal must not call ``root.descendants()`` from a per-node or
   per-declaration callback.  Nested searches for scopes or declaration
   locations are not permitted.
#. Replace repeated linear container searches with indexes built as the
   declarations are collected:

   * declaration range to identity;
   * scope and name to source-ordered identities;
   * scope range to parent scope;
   * Python-local scope and name to the first declaration;
   * token range to enclosing scope.

   Duplicate Python assignments must continue to resolve to one deterministic
   identity.  Child declarations must continue to use the child body as their
   scope.
#. Make ``SymbolResolver`` and ``SnapshotAnalysis`` consume that index directly.
   No feature may recompute a declaration's scope by scanning all descendants.
   No per-token classification or stable-identity operation may search all
   declarations.
#. Add cheap construction counters under ``cfg(test)`` for scope nodes visited,
   tokens indexed, declarations extracted, and repeated-scope or
   repeated-declaration work.  Assert fixed bounds against input element
   counts rather than only waiting for an elapsed-time threshold.
#. Extend the 10,000-line gate to report resolver/index construction separately
   from lexer/parser work and from the feature requests.

The refactor must preserve all externally observable results.  In particular:

* source-order selection for duplicate declarations and Python locals must not
  change;
* declaration and use ranges must remain byte-exact;
* scope ancestry, shadowing, and sibling isolation must remain unchanged;
* incomplete syntax must retain the current best-effort declarations;
* no semantic token type or modifier may change;
* all existing parser, resolver, M1, and protocol fixtures must continue to
  pass unchanged.

M2.0 succeeds when, in an isolated release run:

* the 10,000-line snapshot is constructed in less than 350 ms at p95;
* resolver/index construction is less than 250 ms at p95;
* increasing the fixture from 5,000 to 10,000 lines takes no more than 2.6 times
  as long for parse, resolver/index construction, and snapshot construction;
* the four M1 navigation operations remain below 50 ms after snapshot
  construction;
* the construction counters prove one ordered declaration/scope traversal and
  no declaration- or token-proportional secondary scans;
* the gate has a hard timeout and reports parser, resolver/index, and request
  timings independently.

M2.1: Make symbol extraction syntax-driven
------------------------------------------

Replace line and descendant matching with typed Rowan extraction:

* parameters bind only names in parameter-list positions;
* annotations and default expressions create uses, not parameters;
* imports bind only the exposed name: alias, first component, or imported name;
* import source and module components do not become declarations;
* anonymous children do not acquire their type as an ID;
* child IDs, aliases, template parameters, and Enaml members retain exact
  declaration ranges.

Add one fixture for every declaration form and one negative fixture for a
similarly spelled expression.

M2.2: Correct Python scope semantics
------------------------------------

Preserve Python scope rules:

* ``for`` and ``with`` targets bind in the containing scope;
* comprehensions receive the correct isolated scope;
* exception targets and their lifetime are modeled deliberately;
* function and class bodies create the appropriate scopes;
* imports and assignments respect declaration order where required;
* Enaml child nesting adds a separate semantic scope.

Protocol tests must request hover and completion both inside and after the
statement which introduces each target.

M2.3: Resolve explicit self independently from lexical locals
-------------------------------------------------------------

Model the implicit Enaml object namespace explicitly.  Resolve
``self.member`` against the enclosing object and its inherited members; a
lexical local with the same spelling must not shadow it.  Implicit member
references retain the documented lookup order and can be shadowed by actual
locals where Enaml semantics permit.

Test pairs must assert that:

* implicit and explicit member references select the same member without a
  local;
* a local shadows only the implicit reference;
* an inherited member resolves correctly;
* a missing member is not redirected to a same-named Python local.

M2.4: Match requirements per concrete instantiation
---------------------------------------------------

Replace the document-global ``outer_provider`` value with a graph or path
model keyed by a concrete root instantiation.  Each requirement match must
retain:

* the root instantiation;
* every intermediate definition instance;
* the requirement owner and use ranges;
* candidate providers in visible ancestors;
* satisfied, missing, ambiguous, or dynamic status.

Providers from ``MainA`` must never satisfy a requirement in ``MainB``.
Shadowed providers must be resolved nearest to the concrete child.

M2.5: Implement all requirement states end to end
-------------------------------------------------

Map each requirement state to:

* semantic token type;
* hover text and source links;
* definition result;
* completion detail;
* diagnostic and related information.

Satisfied uses are ``ancestorProvided``.  Unsatisfied uses remain distinct
requirements and must not claim a visible provider.  Ambiguous uses produce no
definition and an explicit ambiguity diagnostic.  Dynamic names remain
conservative and do not acquire guessed providers.

M2.6: Return valid Tower-LSP result types
-----------------------------------------

Return values from the typed ``LanguageServer`` methods must distinguish:

* failure to find or access the open document, which is an LSP error;
* no hover, definition, completion, or navigation result, which is a
  successful ``null`` or empty result.

Add protocol fixtures for zero, one, multiple, and ambiguous provider cases.

M2.7: Wire diagnostics configuration
-------------------------------------

Read the VS Code diagnostics mode during initialization and configuration
changes.  The extension must send a typed setting to the server.  The server
must apply strict or normal dynamic-name behavior and republish affected
diagnostics after a change.

Tests must record:

* default configuration;
* explicit strict configuration;
* a strict-to-normal transition;
* only the expected diagnostic count for each dynamic fixture.

M2.8: Prove the exit demonstration
----------------------------------

Create one protocol transcript for the planned ``ChildView``/``MainView``
example.  It must assert:

* the ``model`` use is classified as ancestor-provided;
* hover names the supplying member and links to ``MainView.model``;
* go-to-definition navigates to ``MainView.model``;
* no undefined-name diagnostic appears;
* removing ``MainView.model`` creates exactly one diagnostic at the concrete
  instantiation;
* related information points to ``model.title``;
* a second unrelated root does not inherit the first root's provider.

Milestone 2 exit gate
---------------------

Milestone 2 is complete only when local, Enaml, parent-requirement, global,
dynamic, and unresolved states can be distinguished by protocol behavior.
Concrete instantiation matching, hover, tokens, completion, definition, and
diagnostics must agree for the same symbol identity.

The linear M2.0 index is the source of the symbol identities consumed by M3
persisted occurrences, M4 identity-based metadata, and M5 rename/reference
operations.  Those milestones may persist or query the index, but must not
reintroduce document-wide same-name searches or rebuild scope ancestry per
feature request.

The Milestone 2 follow-up must not use a document-wide resolution table, a
single ``outer_provider`` value, or repeated whole-tree scope searches to
simulate support.  At review time:

* the 10,000-line resolver/index scaling counters and release timings satisfy
  M2.0;
* the resolver's exact output is unchanged by the linear-index refactor;
* at least two concrete roots with different providers must be exercised;
* hover, definition, tokens, diagnostics, and completion must be compared for
  the same occurrence;
* one occurrence with a satisfied provider and one with no provider must be
  tested in the same protocol session;
* ``null``, ambiguous, dynamic, and unresolved outcomes must remain distinct;
* exact ``self.member`` behavior must be checked after a shadowing local;
* import and annotation tokens must be proved not to become declarations;
* strict/normal diagnostics must be changed through real initialization or
  configuration and observed in published diagnostics;
* all range assertions must reuse normalized snapshot text, so BOM and CRLF
  fixtures agree with executable offsets rather than only helper offsets.

Milestone 2 review: 2026-12-16
-----------------------------

The review found that the M1 deferred snapshot/index performance issue is not
closed.  The new ``symbol_table`` provides useful scope semantics for later M2
features, but the M1 feature path still constructs and caches the original
``SymbolResolver``.  That resolver continues to perform whole-tree searches
for declaration scopes.  The two indexes are independent and M2 features do
not consume one authoritative linear snapshot index.

The release 10,000-line snapshot/index path took approximately 6.0 seconds,
compared with the M2.0 requirement of less than 350 ms.  A separate 5,000/10,000
line comparison increased by approximately 6.22 times, exceeding the 2.6 times
limit.  Post-construction M1 navigation requests remain within their limits,
but construction and did-open-to-diagnostic latency do not.

M2-R1: Make SnapshotAnalysis consume one linear index
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Replace the original ``SymbolResolver`` construction used by
``SnapshotAnalysis`` with the ordered M2 index.  There must be one
authoritative declaration, scope, token, and occurrence index per snapshot.

Requirements:

* no per-declaration ``root.descendants()`` or scope-wide linear search;
* no separate resolver rebuilt by M1 and M2 features;
* scope and name lookup uses indexed maps;
* declaration and token traversals each have a fixed bound against syntax
  element counts;
* construction counters count real traversal and repeated work rather than
  assigning repeated-work fields to zero;
* diagnostics publish before optional semantic signature/refresh work;
* release benchmarks report lexer/parser, index, snapshot, and each request
  separately.

The 5,000/10,000 scaling and absolute 350 ms snapshot/250 ms index requirements
must be enforced in the gate.  The original M1 performance item remains open
until this is true.

M2-R2: Aggregate parent requirements across concrete roots
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Do not represent the same definition occurrence as both globally
ancestor-provided and unsatisfied based on the order of concrete
instantiations.  Aggregate matches by requirement use range and instantiation
identity before exposing protocol results.

A mixed outcome must be represented explicitly, for example as ambiguous or
dynamic.  Tokens, hover, definition, completion, and diagnostics must consume
the aggregate and agree for the same occurrence.  A satisfying root must never
provide hover or definition text for an unrelated unsatisfied root.

Add one protocol fixture where ``ChildView`` is instantiated under both
``MainA`` with ``model`` and ``MainB`` without it.  Assert:

* MainA's concrete diagnostic/navigation result;
* MainB's unsatisfied diagnostic/result;
* no global ancestor-provided token based only on MainA;
* consistent mixed-state hover and completion;
* no guessed definition when concrete outcomes disagree.

M2-R3: Preserve canonical assignment identity
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The M2 table currently prefers the latest same-scope duplicate declaration,
while M1 selected the first canonical lexical identity.  Preserve M1 output:

* one canonical identity for duplicate assignments in a lexical scope;
* every declaration and assignment remains an occurrence for reference and
  highlight purposes;
* parameter rebinding reuses the parameter identity;
* resolution and completion use the canonical identity.

Add exact tests for repeated assignments and parameter rebinding, and compare
the M2 table identity with the preserved M1 resolver identity.

M2-R4: Extract only bound Python targets
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Attribute and subscript assignments do not declare their base or member as a
new Python local.  Extract binding targets structurally:

* plain names;
* tuple/list unpacking names;
* starred targets;
* valid ``for``, ``with``, exception, and comprehension targets.

Do not declare identifiers nested as attribute members, subscript keys, or
call receivers.  Extract each assignment target once.  Add negative tests for
``obj.attr = value`` and ``items[index] = value`` followed by completion and
definition for ``attr`` and ``index``.

M2-R5: Model Python and Enaml lexical scopes exactly
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

``for`` and ``with`` targets and ordinary statements inside their suites bind
in the containing Python scope; the blocks are not independent lexical
namespace boundaries.  Python methods must not resolve class-body locals
through the class scope.  A method may see module globals and closure scopes,
but a nested class namespace is not a function closure.

Comprehensions retain their isolated scope.  Declarative ``func`` parameters
must be extracted into the declarative-function scope and resolved like Python
parameters.

Add hover, definition, and completion fixtures:

* inside and after a ``for``/``with`` block;
* method access to a same-named class local;
* nested comprehension access;
* declarative ``func`` parameter use;
* Enaml child nesting and shadowing.

M2-R6: Detect explicit self from syntax, not cursor prefix
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Resolve ``self.member`` from the token's Rowan ancestry or exact ``AttrExpr``
structure.  Do not require the cursor to sit immediately after ``self.``.
Hover, definition, semantic tokens, and completion must return the same result
when the cursor is at any UTF-16 position inside the member token.

Tests must cover:

* first, middle, and last positions of ``self.title``;
* a lexical ``title`` shadowing the member;
* an inherited Enaml member;
* a missing member.

M2-R7: Restore the complete exit transcript
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The exit demonstration must instantiate ``ChildView`` through two concrete
roots when testing root isolation.  The single transcript must assert:

* satisfying root token type, hover, definition, and completion detail;
* unsatisfying root diagnostic and no guessed definition;
* aggregate/mixed behavior for the definition occurrence;
* exact requirement-use ranges and provider ranges;
* removal of the provider produces only the expected concrete diagnostic;
* no ordinary undefined-name diagnostic appears at the child definition.

M2.7 diagnostics configuration and M2.6 null-result behavior may remain, but
they do not compensate for an incomplete exit transcript.

Milestone 2 review summary
--------------------------

M2.0 fails: the original M1 index performance remains open and the release
10,000-line snapshot/index gate fails.  M2.1 is incomplete because target
extraction still creates false declarations and declarative-function
parameters are absent.  M2.2 is incomplete for ordinary suite scopes and
class/method ancestry.  M2.3 requires cursor-position-independent explicit
``self`` detection.  M2.4 fails when the same requirement has mixed concrete
outcomes.  M2.5 consequently exposes inconsistent tokens, hover, definition,
and diagnostics.  M2.6 and M2.7 passed focused review.  M2.8 remains incomplete
because the transcript does not prove root isolation or completion detail.

Validation observed:

* 130 Rust tests plus the binary unit test passed;
* formatting and Clippy passed;
* the post-parse M1 request gate passed;
* isolated release snapshot construction was approximately 6.0 seconds for
  10,000 lines;
* the observed 5,000-to-10,000 scaling ratio was approximately 6.22 times;
* the M2.0 350 ms snapshot, 250 ms index, and 2.6 times scaling gates failed;
* ``git diff --check`` passed.

The Milestone 2 exit condition remains unmet until M2-R1 through M2-R7 are
closed.  The deferred M1 performance issue is explicitly not closed by this
branch.

M2-R1 through M2-R7 re-review: 2026-12-16
----------------------------------------

The second review confirms that the raw 10,000-line timings have improved
substantially.  An isolated release run measured:

* approximately 43.7 ms median index construction;
* approximately 174.9 ms median snapshot construction;
* approximately 1.98 times 5,000-to-10,000 scaling.

These numbers satisfy the stated absolute and ratio values in a median sample,
but the M1 deferred performance issue is not yet closed.  The implementation
still rebuilds the symbol table per feature, the counters do not measure actual
secondary work, the benchmark is not p95 or hard-time-bounded, and diagnostics
wait for optional semantic classification.  Fast numbers from a helper are
not sufficient without index ownership and end-to-end ordering proof.

M2-R8: Build and consume one red-view snapshot index
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Build the authoritative snapshot index from one transient Rowan red root.  The
parser result remains the owner of the green tree; ``SyntaxNode`` and
``SyntaxToken`` cursors exist only for the duration of index construction or a
request-local structural lookup.

The red-root traversal must establish:

* lexical scope ranges and parent scope;
* direct declaration and target extraction;
* token range, parent kind, and enclosing scope;
* declaration and occurrence identity;
* structural metadata for bindings, child types, and Enaml bases.

``SnapshotAnalysis`` must own the resulting symbol table, resolver, and owned
query records.  Completion, hover, definition, diagnostics, parent contracts,
parent matching, document intelligence, and semantic tokens must borrow that
cached data.  A feature which needs a node must resolve an owned range or
version-qualified ``SyntaxNodePtr``/``AstPtr`` against a request-local red root;
it must not retain or reconstruct a declaration by spelling.

Remove production calls which rebuild:

* ``build_symbol_table(snapshot)``;
* a resolver from the parser;
* a scope/token/declaration index from the same snapshot.

Use ``snapshot.analysis().symbol_table()`` or the equivalent cached accessor.
Parent matching must pass the same table through contract aggregation and
provider lookup rather than rebuilding it per requirement or owner.

The following are prohibited in persistent state:

* ``SyntaxNode`` or ``SyntaxToken`` fields in ``DocumentSnapshot``,
  ``SnapshotAnalysis``, ``SymbolTable``, project-index records, or async tasks;
* live red nodes used as semantic IDs;
* an unversioned ``SyntaxNodePtr``/``AstPtr`` which could be resolved against a
  later document parse.

Add test-only construction counters and an integration test proving:

* one index is constructed per snapshot;
* one red root is used for that index construction;
* requests do not increment that construction count;
* parent matching and all M2 protocol features reuse the same count;
* retargeting builds exactly one replacement index for the new snapshot;
* request-local red roots are dropped and no live cursor is retained in the
  snapshot or project index.

M2-R9: Make performance evidence truthful and bounded
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Replace hard-coded repeated-work counters with counters incremented at the
actual:

* red-root construction;
* scope-node traversal;
* token indexing;
* declaration extraction;
* syntax-pointer resolution;
* secondary scope lookup;
* secondary declaration/name lookup;
* duplicate or canonicalization pass.

Assert bounds against the number of syntax elements, tokens, scopes, and
declarations.  A field which is unconditionally zero does not prove linear
work.

The release gate must:

* report parser, index, and snapshot construction separately;
* use at least 20 measured runs and report/validate p95;
* retain the 10,000-line absolute 350 ms/250 ms limits;
* retain the 5,000-to-10,000 2.6 times limits;
* assert the construction counters;
* run under a hard timeout which fails the test rather than hanging CI;
* verify all M1 request gates after construction;
* assert that index construction uses one red root and does not scale
  pointer-resolution or secondary lookup work with the whole tree.

M2-R10: Publish diagnostics before optional semantic work
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

On did-open and did-change:

#. install and validate the immutable snapshot;
#. publish parser and current semantic diagnostics immediately;
#. only then schedule or continue semantic classification-signature and
   refresh work.

Optional semantic work may run concurrently, but it must not be awaited on the
diagnostic critical path.  It must retain generation/configuration checks and
must not publish stale refresh state.

Add an executable or protocol overlap test which deliberately pauses semantic
signature work while holding no diagnostic barrier.  Diagnostics must arrive
before signature completion.  A large 10,000-line did-open test must separately
report time to first diagnostic and remain below the inherited M0/M1 latency
contract.

M2-R11: Preserve concrete outcome locations in parent aggregates
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Each concrete requirement outcome must retain:

* root instantiation range;
* version-qualified root syntax pointer when structural lookup is required;
* child-use/instantiation range;
* version-qualified child-use syntax pointer when structural lookup is
  required;
* provider range and owner;
* candidate providers;
* status.

Diagnostics are emitted per unsatisfied concrete outcome at its own
``child_use``.  Tokens, hover, completion, and definition may aggregate by
requirement definition occurrence, but diagnostics must not reuse the first
aggregate-level child range.

Fixtures must cover:

* one satisfied and one unsatisfied root;
* two unsatisfied roots;
* one satisfied and one ambiguous root;
* removal of the provider in one root while another remains satisfied.

Assert the exact number of diagnostics and exact concrete child-use ranges.
No satisfying root may receive the diagnostic of an unsatisfied root.

M2-R12: Complete lexical Python identity in hover and definition
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The symbol table must resolve Python function locals function-wide, even when
the first use precedes a later assignment.  Preserve source-order visibility
rules for module/class execution scopes where required, and handle
comprehension iterable expressions as outer-scope expressions.

Hover and definition must use the same canonical resolution rules as
highlights and completion.  Given an LSP position, resolve the token through
one request-local red root and then use the snapshot's range-to-identity,
scope, and occurrence indexes.  Do not scan the complete tree to recover a
token, scope, or declaration after its range is known.

Add:

* a forward local used before assignment;
* parameter rebinding;
* module assignment before/after use;
* method access to a class local with a same-named module global;
* comprehension target and iterable lookup.

M2-R13: Extract every bound target exactly once
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Process a target according to its semantic parent:

* assign/annotated-assign;
* ``for``/async-for;
* ``with``/async-with;
* exception target;
* comprehension;
* Enaml binding target.

Remove the context-free ``Target`` extraction that causes the same range to
be processed again by ``AssignStmt`` or ``ForStmt``.  Keep occurrence and
declaration accounting explicit so construction counters can detect
duplicates.  The extraction belongs in a typed red-view accessor which checks
the target's direct semantic parent; it must not infer binding roles from
ancestor text or an identifier spelling.

Add exact range/cardinality assertions for:

* ``x = value``;
* ``for x in values``;
* ``with value as x``;
* tuple/star unpacking;
* ``obj.attr = value`` and ``items[index] = value``.

M2-R14: Complete the multi-root exit transcript
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Extend the protocol transcript to prove:

* exact concrete diagnostics for each unsatisfied root;
* exact aggregate semantics for tokens, hover, and definition;
* completion detail at the same requirement occurrence;
* provider removal affects only the changed concrete root;
* no ordinary undefined-name diagnostic appears;
* two unsatisfied roots produce two correctly located diagnostics.

M2-R15: Freeze the typed red-view boundary before Milestone 3
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Add a narrow typed syntax facade for constructs needed by M0 through M2,
including declarations, parameters, targets, bindings, child definitions,
template parameters, and lexical scope nodes.  The facade may use Rowan
``AstNode`` wrappers or equivalent zero-cost checked casts, but callers must
not duplicate raw direct-child and token-scanning logic for the same construct.

The facade must:

* accept a transient ``SyntaxNode`` or syntax pointer resolved in the current
  red root;
* expose exact names, ranges, and child relations without source-text
  reconstruction;
* tolerate incomplete and error nodes conservatively;
* return owned records or typed pointers, never escape a live red cursor into
  persistent state;
* preserve the snapshot generation with every pointer used outside the
  immediate traversal.

Replace the M0 through M2 feature-specific ancestry and declaration helpers
with this facade where they overlap.  A source-level test may inspect the
relevant modules to guard against new persistent ``SyntaxNode`` fields, but
behavioral tests must also cover incomplete syntax, two same-named scopes, a
request after a document change, and attempted use of a previous generation's
pointer.  The stale pointer must be rejected or fail explicitly as unresolved;
it must not resolve to a same-range node in the replacement parse.

This remediation closes the red-tree portion of the architecture before M3.
Project exports, references, and type hierarchy consume its owned identity and
query records rather than adding a persistent red-tree implementation.

Milestone 2 second-review summary
---------------------------------

The current status is:

* M2-R1: partially complete; the raw index is linear and fast, but features
  rebuild it instead of consuming one cached snapshot index;
* M2-R2: mixed definition semantics improved, but concrete diagnostic ranges
  are still incorrect;
* M2-R3: closed for duplicate assignment and parameter rebinding identity;
* M2-R4: partially complete; attribute/subscript false declarations are
  excluded, but targets are extracted multiple times;
* M2-R5: forward function locals remain unresolved in hover/definition;
* M2-R6: closed for cursor-independent explicit-self detection;
* M2-R7: still incomplete because multi-root concrete diagnostics and complete
  completion assertions are missing.

M2-R8 through M2-R15 are open requirements introduced by the red-view
architecture amendment.  M2-R8 and M2-R9 close index ownership and the
supporting evidence; M2-R10 and M2-R11 preserve ordering and concrete syntax
locations; M2-R12 and M2-R13 consume the same owned index and typed extraction
rules; M2-R14 proves the complete protocol result; and M2-R15 freezes the
red-view boundary consumed by M3.

The M1 deferred performance issue is not yet closed.  Absolute median timings
now satisfy the numeric target, but cached-index ownership, truthful work
counters, p95/hard-timeout evidence, and diagnostics-before-optional-analysis
ordering remain unproven or incorrect.  Rowan red cursors are used ad hoc but
the green/red/storage boundary and a reusable typed syntax facade are not yet
defined by the implementation.

Validation observed:

* 137 Rust library tests and one binary test passed;
* the isolated release M2 performance test passed at approximately 43.7 ms
  index and 174.9 ms snapshot for 10,000 lines;
* 5,000-to-10,000 scaling was approximately 1.98 times;
* formatting and Clippy passed;
* ``git diff --check`` passed.

At the second review, the Milestone 2 exit condition remained unmet because
M2-R8 through M2-R15 were not closed with one red-view-built cached index,
truthful counters, p95 evidence, and end-to-end diagnostic proof.  M3 was
therefore blocked.  The third review below refines those requirements and
adds M2-R16 through M2-R22; it supersedes this earlier statement's exit
boundary rather than weakening it.

M2-R8 through M2-R15 re-review: 2026-12-16
----------------------------------------

The third review confirms that the implementation has useful owned records and
substantially improved performance, but the red-view acceptance contract is not
yet met.  The remaining findings are:

* concrete outcomes are deduplicated only by root instantiation, so two
  instances of the same child definition under one root can collapse;
* syntax-pointer generation is passed separately from the pointer and is not
  compared with the pointer's own identity;
* ``SnapshotAnalysis`` still creates a red root independently in the analysis,
  symbol-table, and resolver paths;
* the syntax facade is not consumed by production features, and parent
  matching defines a second owned pointer type;
* resolver and semantic-token paths retain whole-tree structural searches
  which are not represented by truthful construction counters;
* function defaults/annotations and the first comprehension iterable use the
  inner scope instead of their outer evaluation scope;
* chained assignments index only the first direct assignment target.

The focused and Clippy gates passed, and the release index/snapshot timings
satisfied the numeric limits.  Those results do not close the items above:
passing tests are evidence only for the cases they actually exercise.

M2-R16: Preserve every concrete child instantiation
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Define a concrete requirement outcome by its complete instantiation identity,
not merely by the concrete root.  The identity must include:

* definition or requirement occurrence identity;
* root instantiation range;
* concrete child-use range;
* instantiation path, including every intermediate definition instance;
* status and provider candidate identity.

Aggregation may merge outcomes for presentation only when it retains every
concrete instance in the outcome list.  It must not discard a later child-use
which shares a root with an earlier child-use.  Diagnostics must be emitted
from concrete outcomes, never from an aggregate's representative child range.

Add helper and protocol fixtures containing:

* two instantiations of ``ChildView`` under the same root;
* one satisfied and one unsatisfied occurrence under that same root;
* duplicate instances through two different intermediate definitions;
* two unsatisfied instances under one root;
* provider removal affecting only one concrete branch.

Assert exact diagnostic counts and locations, unique outcome identity, hover,
definition, completion, and semantic-token aggregation.  A test with only one
child per root is not evidence for this item.

M2-R17: Bind syntax pointers to their immutable generation
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Use one owned syntax-pointer type across syntax extraction, parent matching,
and all future project records.  The pointer must retain the document
identity, generation or source fingerprint, syntax kind, and range.  Resolution
must compare the pointer's own generation to the target snapshot generation;
callers must not be able to supply a separate matching generation which
contradicts the pointer.

Prefer an API shaped like
``resolve_pointer(snapshot, pointer) -> Option<OwnedSyntaxRecord>`` or an
equivalent API whose inputs make a mismatched generation impossible.  Reject
the pointer before structural lookup when its document or generation differs.
A range match is insufficient.

Add tests which:

* resolve a pointer against its originating snapshot;
* pass an old pointer to a newer snapshot with identical text and equal source
  ranges and assert rejection;
* pass an old pointer to a newer snapshot with changed text and assert
  rejection;
* provide contradictory pointer and external generation values and assert that
  the API cannot compile or the pointer is rejected;
* use the same owned pointer type in parent outcomes and the typed syntax
  facade.

The stale-pointer closure test must exercise the production resolution API, not
a test-only helper which pre-validates a separate argument.

M2-R18: Construct the authoritative index from one actual red root
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

``SnapshotAnalysis`` must create exactly one transient red root for the
authoritative M2 build.  Pass that root through symbol-table and resolver
construction; neither helper may call ``parse.syntax()`` for the same build.
Analysis, symbols, declarations, occurrences, token metadata, and typed syntax
records must share the traversal or bounded passes over that root.

The following counters must be incremented at the operation they describe:

* red-root construction;
* scope-node traversal;
* token indexing;
* declaration and target extraction;
* syntax-pointer resolution;
* secondary scope/declaration lookup;
* repeated scope, declaration, or canonicalization work.

A counter must not be assigned a constant merely because the counter exists.
Remove zero-valued proof fields when no such operation is part of the build,
or make the measured operation genuine.  Add a construction abstraction which
counts ``parse.syntax()`` invocation by dependency injection or the equivalent
structural guard.

Assertions must prove:

* exactly one red root for snapshot analysis construction;
* at most one full token pass and one full node pass for the owned index;
* extraction and lookup work remains bounded by the corresponding syntax
  element counts;
* feature requests do not construct another index or resolver;
* request-local red roots are absent from the cached-index count and are
  separately counted when a request requires structural lookup.

The M2 performance fixture must assert these counters for both 5,000 and 10,000
lines.  A fast timing with constant zero counters does not satisfy M2-R18.

M2-R19: Integrate the typed syntax facade into production
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The M2-R15 facade must become the only shared structural implementation for the
overlapping M0 through M2 constructs.  At minimum, document symbols, binding
operators, parent contracts/matching, explicit ``self``, completion context,
declarations, parameters, and target extraction must consume typed accessors
or owned records from the facade.

Production code must not retain duplicate helpers for:

* direct declaration or parameter names;
* child type and explicit child ID;
* Enaml owner names and bases;
* binding lhs/operator/rhs;
* bound targets;
* enclosing lexical scope.

The facade must be capable of:

* converting a ``SyntaxNode`` to a checked typed view;
* producing an owned record and generation-qualified pointer;
* resolving a pointer against the matching snapshot;
* deriving direct child and ancestry relationships without source-text
  reconstruction;
* handling error and incomplete nodes conservatively.

Remove the separate parent-matching pointer type.  Replace per-token
whole-tree searches with range/parent/index records.  In particular, explicit
``self`` classification and token ancestry must not call ``root.descendants()``
once per token.

Add a source-level or dependency-boundary test which fails when:

* a persistent public structure contains ``SyntaxNode`` or ``SyntaxToken``;
* multiple owned syntax-pointer definitions exist;
* the shared constructs retain duplicated production extractors;
* a per-token callback invokes a whole-tree descendant search.

Behavioral tests must still assert the same public LSP outputs; a structural
test alone is not sufficient.

M2-R20: Model function-header and comprehension evaluation scopes
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Scope ranges must distinguish the textual extent of a syntax node from the
semantic scope in which each expression is evaluated.

Python function and declarative-function rules:

* the function declaration's outer name belongs to the enclosing scope;
* parameters belong to the function scope;
* parameter annotations, defaults, and annotations on the return value are
  evaluated outside the function-body local scope;
* references in the body, including uses before a later assignment, resolve as
  function locals;
* methods skip the enclosing Python class namespace as a lexical closure.

Comprehension rules:

* the first iterable expression is evaluated in the enclosing scope;
* the first target belongs to the comprehension scope;
* subsequent iterables, filters, keys, values, and element expressions use the
  comprehension scope and the targets visible at that point.

The traversal/index must represent expression scope explicitly rather than
assuming that the smallest range-containing scope is always correct.  It must
not make a function parameter visible in its own default expression or a
comprehension target visible in its first iterable.

Add exact hover, definition, completion, and token fixtures for:

* ``def f(value=external): ...`` and ``def f(value=value): ...``;
* parameter and return annotations with same-named locals;
* ``[item for item in item]``;
* nested comprehensions and a second ``for`` iterable;
* a declarative ``func`` default/annotation and body use;
* a method whose body has a same-named class local and module global.

M2-R21: Extract every assignment target and target occurrence
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Assignment extraction must process every direct semantic target, not only the
first direct ``Target`` child.

Required cases:

* simple and annotated assignment;
* chained assignment, including ``a = b = value``;
* tuple/list nesting and starred targets;
* targets repeated in one statement;
* ordinary ``for``/async-for and ``with``/async-with;
* comprehension targets;
* Enaml binding assignment targets.

Declarations and occurrences remain distinct.  Each bound name receives one
declaration extraction for that semantic target and every name occurrence is
retained for references/highlights.  Attribute and subscript bases, members,
keys, and call receivers must not become bound declarations.

Add exact range/cardinality assertions for every target in the statement.
Chained assignment tests must assert both ``a`` and ``b`` independently,
including hover, completion, definition, highlights, and canonical identity.
The construction counters must report one extraction per target and zero
duplicate-target work.

M2-R22: Close with adversarial protocol and release evidence
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

M2-R16 through M2-R21 close only as a single cumulative contract.  In addition
to targeted unit tests, run a Tower-LSP protocol transcript and the real
executable transcript for:

* multiple child instantiations under the same root;
* stale pointer rejection after a same-range replacement;
* hover and definition in function defaults, annotations, and comprehension
  iterables;
* exact navigation and highlights for every chained assignment target;
* request completion after document replacement and retargeting.

The release validation must:

* run at least 20 measured iterations in release mode;
* report and enforce p95 separately for parse, red-root/index construction,
  snapshot construction, and each request gate;
* assert real traversal, pointer, secondary-lookup, and repeated-work
  counters;
* assert one authoritative index/root for each snapshot;
* assert no whole-tree descendant scan in a per-token feature path;
* retain the 10,000-line 350 ms snapshot and 250 ms index limits and the 2.6
  scaling ratio;
* place the diagnostics-before-optional-signature test under an active
  semantic-signature barrier;
* fail under a hard timeout rather than allowing a background thread or task
  to complete after the assertion.

Debug-mode success is not release evidence.  A skipped release gate, passing
helper tests, or a source-level assertion without protocol behavior does not
close an item.  Run ``cargo fmt --check``,
``cargo clippy -p enaml-lsp --all-targets -- -D warnings``,
``cargo test -p enaml-lsp``, the bounded release gate, the executable
transcript suite, and ``git diff --check``.

Milestone 2 third-review summary
-------------------------------

M2-R8 through M2-R15 remain open.  The helper facade, cached table, and fast
release timings are useful implementation steps, but they do not prove:

* one actual red root;
* truthful work counters;
* production facade consumption;
* generation-safe pointer resolution;
* correct per-instantiation identity;
* outer evaluation scope for headers and first comprehension iterables;
* complete chained-target extraction.

M2-R16 through M2-R22 are mandatory corrections.  They refine, rather than
replace, M2-R8 through M2-R15.  M3 remains blocked until every item is
closed with the adversarial unit, in-process Tower-LSP, executable protocol,
and release evidence required above.

M2-R8 through M2-R22 implementation re-review: 2026-12-17
---------------------------------------------------------

The third remediation closes the red-view, semantic-scope, concrete-instance,
protocol, and performance findings.

M2-R16 is closed.  Concrete outcomes retain the complete definition path and
each concrete instantiation edge.  Diagnostics for nested requirements use
the root-most concrete child-use range, so repeated direct or intermediate
instances remain distinct.  Unit and Tower-LSP fixtures cover repeated direct
children, repeated intermediate definitions, mixed satisfied/unsatisfied
intermediate branches, and exact diagnostic locations.

M2-R17 is closed.  ``OwnedSyntaxPointer`` has one definition and retains the
document URI, document version, source fingerprint, parser target version,
syntax kind, and node range.  Parent root, child-use, provider, and requirement
pointers all resolve through the production snapshot-owned record index.  Old
pointers fail after same-text replacement, changed text, or parser retargeting.

M2-R18 is closed.  ``SnapshotAnalysis`` constructs exactly one red root and
passes it through the symbol-table build.  Tokens, resolver names, syntax
records, document-symbol records, parent-contract inputs, explicit-self ranges,
and structural operator metadata are all owned by the resulting index.  The
counters are incremented at the actual node and token pass, and the production
build performs one full node pass and one full token pass.  Constant or
container-derived counters for nonexistent secondary work were removed.

M2-R19 is closed.  ``syntax.rs`` is the shared structural facade for names,
parameters, targets, bindings, child IDs, Enaml bases, explicit self, owned
records, document records, and syntax pointers.  Duplicate direct-name and
legacy resolver extractors were removed.  Parent contracts consume indexed name
occurrences, and document symbols consume owned document records rather than
rebuilding a red hierarchy per request.  A source-level dependency guard
verifies the single facade extractor/pointer definition.

M2-R20 is closed.  The index records evaluation-scope overrides separately
from textual scope ranges.  Function and declarative-function headers use the
outer evaluation scope while parameter declaration tokens use the inner scope;
methods use the class scope in headers and skip it for body closure lookup.
The first comprehension iterable uses the outer scope, while targets,
subsequent iterables, filters, and result expressions use the comprehension
scope.  Exact same-name fixtures cover defaults, annotations, return
annotations, nested comprehensions, second clauses, and methods.

M2-R21 is closed.  Assignment indexing processes every direct target,
including chained assignments.  Each target has an exact declaration and
independent hover, completion, definition, highlight, and canonical identity
behavior.  Attribute and subscript receivers remain excluded.

M2-R22 is closed.  Diagnostics publish before optional semantic classification
is scheduled, so notification handlers no longer retain Tower-LSP concurrency
slots.  The semantic-signature barrier is exercised by a protocol overlap
test.  The real executable transcript covers repeated concrete instances,
function/default and comprehension navigation, chained targets, replacement,
retargeting, and shutdown.  The previous rapid-two-change deadlock was
stress-tested five times in isolated executable runs.

Validation observed:

* ``cargo fmt --check`` passed;
* ``cargo clippy -p enaml-lsp --all-targets -- -D warnings`` passed;
* ``cargo test -p enaml-lsp`` passed 169 library tests, one binary test, and
  zero doc-test failures;
* ``python -m pytest tests/lsp -q`` passed all 12 executable transcripts;
* the isolated 10,000-line M1 gate measured approximately 9.8 ms document
  symbols, 1.9 ms selection range, 24.8 ms folding, and 1.8 ms highlights;
* the release M2 p95 gate measured approximately 90.2 ms index construction
  and 198.3 ms snapshot construction for 10,000 lines;
* 5,000-to-10,000 scaling remained below the 2.6 limit, while the counter
  evidence reported one red root, one node pass, one token pass, and zero
  repeated scope/declaration work;
* ``git diff --check`` passed.

M2-R8 through M2-R22 are closed.  The Milestone 2 red-tree, semantic-identity,
performance, and protocol exit requirements are satisfied by the cumulative
implementation and evidence above, subject to the Enaml declaration-scope
regressions in M2-R23.

M2-R23: Model attached Enaml IDs and notification-block implicit names
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Manual VS Code use identified declaration and scope behavior which is not
proved by the existing synthetic fixtures.  This remediation is required
before Milestone 3 even though the single-red-root architecture is preserved.

The symbol table must explicitly model:

* the optional identifier attached to an ``enamldef`` header, for example
  ``enamldef Main(Window): main:``;
* explicit child IDs, for example ``Label: title:``;
* generated template-instantiation IDs and any alias/exposure rules associated
  with them;
* implicit ``self`` in Enaml binding and notification contexts;
* the implicit ``change`` parameter in notification bindings using ``::``;
* the applicable lexical visibility of each name in the declaration owner,
  child body, sibling binding expressions, constraints, and surrounding
  Enaml scope.

Member access must be receiver-aware.  A token in an ``AttrExpr`` is not an
ordinary use of the member spelling.  Use the cached receiver expression and
resolved receiver identity to select the member on:

* implicit ``self`` and explicit ``self.member``;
* an explicit Enaml child or attached component ID;
* an inherited component member;
* a statically known Enaml definition or template receiver.

When the receiver is unresolved or dynamic, the member remains explicitly
dynamic/unknown; do not report the member as a same-spelled lexical name from
another scope.  When the receiver and member identity are known, hover,
definition, highlights, completion, and semantic tokens must agree on the
member declaration and must not alternate between resolved and unresolved
classifications.

Attached IDs are declarations with an exact token range and deterministic
identity.  They are not unknown dynamic names.  A declaration occurrence,
definition occurrence, and use occurrence must remain distinct, while
resolution selects one semantic identity.

``self`` must resolve as the implicit component object without requiring an
explicit declaration.  It must not be reported as unknown dynamic merely
because the expression occurs in a multiline ``::`` block.  ``change`` is
available only in notification-binding contexts; it must not leak into other
bindings, ordinary Python scopes, or unrelated child bodies.

For both inline and multiline notification handlers:

* ``self`` has implicit-object identity;
* ``change`` has the notification-argument identity;
* member access on either name uses that semantic base;
* hover, definition where sound, highlights, completion, semantic tokens, and
  parent-scope analysis agree.

Add real Enaml fixtures using:

* ``enamldef Main(Window): main:`` followed by ``main.counter`` and ``self``;
* an explicit child ID referenced by a sibling binding or constraint;
* an anonymous child whose type is a symbol but not an ID;
* inline and block ``clicked ::`` handlers using ``self`` and ``change``;
* repeated ``child.member`` access and ``self.member`` access in one Enaml
  body;
* a same-named lexical local which must not capture either member access;
* a same-named ordinary Python local to prove notification-only visibility
  does not leak;
* keyword-capable IDs and Unicode before each exact range.

Protocol and extension-host evidence must assert exact semantic token types,
resolved hovers/completions, non-dynamic diagnostics, highlights, and
definition/selection behavior.  The fixture must fail if any attached ID,
``self``, or ``change`` is emitted as ``unknownDynamic`` or ``unresolvedName``.

Milestone 2 completion amendment
--------------------------------

M2-R8 through M2-R22 remain closed.  M2-R23 is now open and blocks Milestone 3.
The Milestone 2 exit condition is not satisfied until M2-R23's unit,
Tower-LSP, executable, and VS Code extension-host fixtures pass.  M3 must not
begin by treating M2 IDs or notification handler names as project-dynamic
records.

M2-R23 implementation re-review: 2026-12-17
------------------------------------------

M2-R23 is closed.  Attached ``enamldef`` IDs and child IDs are indexed with
exact declaration ranges and visible from their enclosing Enaml body.
Notification ``::`` operator ranges supply the implicit ``change`` parameter,
while ``self`` resolves as the implicit component object.  Receiver/member
access is cached from the single red-root analysis and is reused by semantic
tokens, hover, and definition.  Known child members now have stable member
roles; unresolved receivers remain conservatively dynamic.

Validation observed:

* attached ID declaration and use resolution;
* notification ``self`` and ``change`` semantic tokens and resolution;
* stable ``child.member`` semantic-token, hover, and definition results;
* no dynamic/unresolved token for the tested implicit names;
* VS Code extension-host evidence for attached IDs and notification intrinsics.
