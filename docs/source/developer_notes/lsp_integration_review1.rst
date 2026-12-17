.. _lsp_integration_review1:

==================================
LSP integration review 1 guidance
==================================

This document is the central guidance for the remediation plans created by the
first review of LSP Milestones 0 through 5.  At the time of that initial
review, all six cumulative branches had useful implementation work, but none
satisfied its stated exit condition.  The milestone-specific documents retain
later re-reviews and status updates.  The main recurring initial problems were:

* features implemented as helpers are not connected to the LSP transport;
* VS Code starts a subprocess but does not establish an LSP session;
* the implementation replaces the planned ``tower-lsp`` framework with a
  hand-written JSON-RPC transport and dispatcher;
* text, name, or path matching is used where semantic identity is required;
* tests exercise helper success rather than the externally visible protocol
  behavior;
* document versions, cancellation, and server lifecycle are not enforced at
  the point where results are emitted;
* Unicode, URI, Windows path, and malformed-input cases are under-tested.

This review does not redefine :ref:`lsp_integration_plan`.  It identifies the
work needed to make each milestone meet that plan.  The original milestone
steps remain the acceptance contract.

Scope and execution order
=========================

The milestones are cumulative:

.. code-block:: text

   rust-parser-rowan
     -> lsp-integration-plan
     -> lsp-milestone-1
     -> lsp-milestone-2
     -> lsp-milestone-3
     -> lsp-milestone-4
     -> lsp-milestone-5

Fix defects at the lowest branch which introduces them, then rebase or
regenerate every descendant branch.  Do not independently implement the same
fix in several branches.  This ordering prevents a later milestone from
encoding assumptions which an earlier milestone still violates.

The remediation order is:

#. Establish trustworthy protocol, position, URI, and lifecycle foundations in
   Milestone 0, including a ``tower-lsp`` server and stdio service.
#. Make request cancellation and semantic classification reliable in Milestone
   1.
#. Establish stable symbol identity and scope semantics in Milestone 2.
#. Integrate the project model and asynchronous indexing in Milestone 3.
#. Correct completion metadata and request configuration in Milestone 4.
#. Rework refactoring and code assistance to consume semantic reference data
   in Milestone 5.

A descendant milestone must not be advanced while a blocking item in an
ancestor remains open.  A non-blocking test gap may move forward only when the
missing coverage is recorded in the later milestone's exit checklist.

Common foundations
==================

The following work items are cross-cutting, but should first land in the lowest
milestone which needs them.

F1: One Tower-LSP protocol boundary
-----------------------------------

Implement the server as a typed ``tower_lsp::LanguageServer`` backend.  The
executable must build a ``tower_lsp::LspService``, connect it to
``tower_lsp::Server`` over Tokio stdin/stdout, and serve it asynchronously.

The custom transport, method-name string dispatcher, framing parser, response
writer, and lifecycle state machine are to be removed rather than maintained
alongside ``tower-lsp``.  Tower-LSP owns:

* JSON-RPC framing and method routing;
* typed request parameter deserialization;
* request IDs and response correlation;
* lifecycle transition enforcement;
* concurrent request handling;
* cancellation delivery;
* server-to-client requests and notifications.

The Enaml backend owns:

* document snapshots and semantic analysis;
* the project index and its worker;
* translation between Rowan offsets and LSP positions;
* version-aware stale-result checks;
* explicit conversion of internal failures to LSP errors;
* cooperative cancellation checks during expensive computations.

Every advertised feature must be implemented by a corresponding
``LanguageServer`` method or a custom Tower-LSP method registered on the
service.  Feature code must consume Tower-LSP protocol types and must not
inspect raw JSON method names.  Existing helper tests remain useful, but every
externally advertised method also requires a Tower-LSP integration or protocol
transcript test.

Use the ``lsp-types`` version exposed by the selected ``tower-lsp`` version
throughout the server.  A second, independently versioned protocol-type
dependency must not create incompatible ``InitializeParams``, positions,
locations, or capability types.

The backend should store the Tower-LSP client and use its API for diagnostics,
log messages, progress, semantic-token refresh, configuration, and other
server-to-client traffic.  Writing directly to stdout from application code is
prohibited.

F2: One position conversion implementation
------------------------------------------

All parser offsets and LSP positions must pass through ``LineIndex`` or an
equivalent shared utility.  The utility must support:

* UTF-16, including non-BMP characters and unpaired boundary cases;
* LF and CRLF;
* final newlines and zero-width ranges;
* BOM-bearing and decoded PEP 263 source;
* conversion of ranges before serializing any LSP response;
* rejection of positions outside the current snapshot.

No feature may create an LSP character offset directly from a byte index.
Property tests should compare round trips at every UTF-16 boundary and on
malformed documents.

F3: One URI and path implementation
-----------------------------------

Introduce shared ``path_to_uri`` and ``uri_to_path`` helpers which:

* percent-encode and decode all necessary bytes as UTF-8;
* preserve reserved characters correctly;
* produce ``file:///C:/...`` for Windows drive paths;
* support Windows UNC authorities;
* reject non-file URIs where filesystem access is required;
* normalize paths for comparisons without changing the text sent to the
  client;
* use the same document key for open documents, index records, diagnostics,
  workspace edits, and watched files.

No later milestone should format file URIs with string concatenation.

F4: Stable semantic identity
----------------------------

Introduce a stable internal symbol identity.  A symbol identity must retain at
least:

* the declaration document;
* the document generation or source fingerprint;
* declaration range;
* declaring lexical scope;
* symbol kind;
* the bound or exposed name;
* the resolution status, including dynamic, ambiguous, and unresolved states.

Features which edit or navigate to a declaration must operate on identity, not
identifier spelling.  Metadata, completion, hover, highlights, references,
rename, and code lenses must receive the identity selected by the resolver.

The same rule defines the Rowan storage boundary.  Parser and snapshot state
own the immutable green tree.  ``SyntaxNode`` and ``SyntaxToken`` are transient
red-view cursors created from that green tree only while an index or request is
being evaluated.  Long-lived analysis and project records store owned ranges,
kinds, and identities, not live Rowan nodes or tokens.

If an analysis phase must remember a syntax location, use a
``SyntaxNodePtr`` or typed ``AstPtr`` qualified by the document generation or
source fingerprint.  Resolve it only against a red root created from the
matching snapshot.  Typed structural accessors and red-view ancestry replace
line, prefix, and first-name matching, while the persistent index remains
Send-safe and independent of red-cursor lifetimes.

F5: Real protocol acceptance tests
----------------------------------

Add a reusable harness capable of:

#. exercising the backend through ``LspService`` in process and through the
   real Tower-LSP stdio executable;
#. recording responses and server-initiated requests in a normalized
   transcript;
#. opening, changing, cancelling, and closing versioned documents;
#. asserting request order and absence of stale results;
#. simulating a client that handles server requests;
#. terminating the process and checking that no child task survives.

For each advertised capability, add at least one transcript test which sends
the protocol method.  A private helper test is not a substitute for this test.
Platform-specific executable and path logic must be derived rather than
hard-coded.  Unit tests may use the Tower-LSP service directly, while framing
and process tests must use the real executable.

Milestone remediation plans
===========================

The milestone-specific findings and remediation steps are maintained in these
separate documents:

* :doc:`lsp_integration_review1_m0` covers Milestone 0, including the successive
  review rounds and the VS Code 1.85 extension-host investigation.
* :doc:`lsp_integration_review1_m1` covers Rowan-backed document intelligence.
* :doc:`lsp_integration_review1_m2` covers local names and parent-scope contracts.
* :doc:`lsp_integration_review1_m3` covers the project model and cross-file
  navigation.
* :doc:`lsp_integration_review1_m4` covers completion, signatures, hover, and
  documentation.
* :doc:`lsp_integration_review1_m5` covers refactoring and code assistance.

Follow-up implementation rules
==============================

These rules apply to every agent implementing a remaining milestone.  They
prevent a feature from being declared complete merely because a module,
capability, or helper test exists.

Protocol reachability is part of implementation
-----------------------------------------------

For every feature:

#. find the exact Tower-LSP ``LanguageServer`` method or legitimate custom
   method used by the protocol;
#. implement and advertise the method in the same change;
#. wire the method to shared production state;
#. make an in-process service request;
#. make a real executable transcript request;
#. verify the result at the client-observable protocol boundary.

The user-visible feature table and limitations in ``tools/vscode/README.md``
must be updated with the same change.  Do not advertise a capability there
until its Tower-LSP method and the VS Code observation path are both wired and
tested.  Do not leave a delivered capability out of the README.

It is not sufficient to:

* add a helper module and unit test;
* advertise a capability whose handler still returns a default result;
* retain a setter with no production caller;
* test a method by calling the helper directly;
* serialize a response in a test without sending the request through
  Tower-LSP.

Semantic correctness must be asserted independently
---------------------------------------------------

Expected data must be derived from the language and protocol contract, not
copied from the first implementation output.  Tests must assert exact ranges,
types, identities, counts, and edits.  A response array, semantic token list,
diagnostic list, or workspace edit which agrees with itself is not evidence.

Fixtures which contain similarly spelled constructs must prove that:

* a declaration is not confused with a use;
* a base or child type is not confused with a declaration;
* a name in a sibling or nested scope is not reused by spelling;
* comments and strings are not edited or counted;
* aliases and re-exports retain target identity;
* malformed input produces a conservative, explicitly empty result where
  required.

Async work must be proven under overlap
--------------------------------------

An asynchronous feature is incomplete if tests only use a request followed by
the next event.  Use a test barrier, channel, or injected hook to start work,
hold it, send the competing event, and then release it.  Cover at least:

* cancellation;
* newer document version;
* document close;
* workspace removal;
* shutdown;
* index or symbol invalidation.

The test must assert both absence of stale output and successful behavior for
the new state.  Overlap must also include a control case for an unrelated
document or workspace member: unrelated mutation must not cancel or suppress
valid work.  Generation and invalidation keys should therefore be scoped to
the smallest stable identity rather than process-wide.

Normalize text at one boundary
------------------------------

Every later parser, index, completion, rename, and edit feature must consume
the same normalized snapshot text used for parser offsets and LSP conversion.
Define at the snapshot boundary what happens to:

* a leading BOM;
* PEP 263 decoding;
* line-ending preservation or normalization;
* EOF and final-newline behavior.

Do not keep one text representation for parsing and another for positions or
workspace edits.  A feature added later may assume this invariant, but it must
still include one integration fixture proving exact ranges after Unicode, BOM,
and CRLF input.

Lifecycle ownership must survive races
--------------------------------------

Later VS Code work must preserve generation-owned ``LanguageClient`` state.
Configuration changes, restarts, crashes, and deactivation may occur during
startup as well as while running.  Do not:

* call ``stop()`` on a client whose startup has not settled;
* launch a replacement before the prior generation reaches a terminal state;
* let an old state callback clear a new generation;
* use an unawaited cleanup promise as evidence that a process exited.

Tests must separately cover initial startup, restart while running, restart
while starting, start failure, server crash, and deactivate.  Each test must
assert one live managed child at most and zero children after terminal
cleanup.

Launch and host compatibility is executable evidence
---------------------------------------------------

A language client is part of the launch contract.  Later extension changes
must test the exact arguments and commands used by the supported client and VS
Code versions.  Do not:

* assume stdio executable servers receive no transport argument;
* rely on private LanguageClient fields in acceptance tests;
* use a test command from a newer VS Code version;
* treat a later extension-host result as evidence that the executable accepted
  the expected launch when the child exited before initialization;
* mark a lifecycle cleanup complete while an unhandled promise rejection is
  present in the extension-host log.

When an extension-host failure occurs, inspect the server output channel and
process exit first.  A stream close or ``EPIPE`` is often downstream of an
earlier command-line, initialization, or process-exit failure.

Typed state must be consumed, not merely accepted
-------------------------------------------------

Do not mark initialization or configuration complete because a typed parameter
deserializes.  Assert an externally observable difference caused by:

* target version;
* diagnostics mode;
* semantic highlighting;
* completion or hint category settings;
* workspace roots;
* cache location;
* code-lens setting.

Every setting must have a production read path, a production write path, and a
test which changes behavior.

Use semantic identity and structural syntax
-------------------------------------------

Do not use first-name, substring, file-wide name, or line-text matching for:

* declaration classification;
* references;
* metadata;
* completion;
* hover;
* rename;
* file moves;
* hierarchy;
* code lenses.

Use Rowan structure from a transient red view and the resolver's declaration
identity.  Typed syntax accessors should encapsulate direct-child and
parent-kind rules.  Retain only owned query records or generation-qualified
syntax pointers after a traversal.  Any fallback must be explicit,
conservative, and tested as unresolved rather than represented as a successful
result.

Run the repository gates exactly
--------------------------------

For each follow-up, run the relevant tests and then the configured quality
gates which cover the changed files.  For Rust work this includes, where
applicable:

* ``cargo fmt --check``;
* ``cargo clippy -p enaml-lsp --all-targets -- -D warnings`` or the exact
  workspace command used by CI;
* ``cargo test -p enaml-lsp``;
* the full workspace Clippy and test commands before claiming CI readiness.

For extension work:

* Node unit tests;
* the real extension-host test;
* the manifest and grammar tests;
* the real server subprocess test.

Always run ``git diff --check``.  Do not suppress a warning merely to preserve
the implementation, and do not claim a quality gate passed if a narrower
command was substituted.

Avoid unrelated fixes, but do not ignore introduced failures
-------------------------------------------------------------

Do not modify unrelated pre-existing worktree files.  If a required quality
gate exposes a failure in code introduced by the follow-up, fix it even when it
is stylistic.  If it exposes an unrelated baseline failure, record the exact
command and evidence and continue only with the smallest necessary validation.

Extension-host and subprocess evidence are distinct
----------------------------------------------------

A subprocess test proves executable protocol behavior but does not prove VS
Code integration.  An extension-host test proves the extension path but must
still observe the server's actual output.  Where both apply, both are required.
The extension-host test must open a real document, observe diagnostics and
tokens, edit the document, restart the real process, and terminate it.
Configure the executable before opening the first Enaml document so the test
does not accidentally create a startup/configuration race.  Keep a separate,
intentional startup-race test rather than relying on test ordering.

Follow-up completion report
--------------------------

The implementing agent must report:

* the exact review items and milestone steps closed;
* the capability and Tower-LSP method added or corrected;
* the end-to-end request or VS Code action exercised;
* exact targeted and quality-gate commands run;
* whether stale/overlap behavior was tested;
* any command not run, with the concrete limitation;
* the files changed, excluding unrelated worktree files.

Passing tests without this evidence are insufficient for the next review.

Required test matrix
====================

The following layers are mandatory for the remediation.  They overlap
intentionally.

Unit tests
----------

Use unit tests for:

* UTF-16 and URI conversion;
* parser and Rowan queries;
* symbol extraction and scope ladders;
* import resolution;
* path invalidation;
* cache versioning;
* edit simulation and overlap detection.

Protocol library tests
----------------------

Use the Tower-LSP service for in-process typed tests of:

* lifecycle;
* capability advertisement;
* typed parameter deserialization;
* cancellation and versions;
* null versus error results;
* configuration transitions.

Subprocess transcript tests
---------------------------

Use the real Tower-LSP executable for:

* framing and malformed messages;
* initialization data;
* open/change/close;
* every advertised request and notification;
* stale-result suppression;
* progress and shutdown;
* exact normalized diagnostics, locations, tokens, and edits.

Fixture conformance tests
-------------------------

Every milestone should add fixtures for:

* valid input;
* truncated and malformed input;
* Unicode and CRLF;
* duplicate and shadowed names;
* comments and strings containing target text;
* unrelated same-named declarations;
* Windows and Unix-like path forms where applicable.

VS Code extension tests
-----------------------

The extension test must observe:

* language registration;
* real client startup and initialization;
* diagnostics and semantic tokens;
* restart and deactivate lifecycle;
* configuration changes;
* actionable startup failures.

Performance tests
----------------

Preserve the original gates:

* Milestone 0: 1 MiB open-to-diagnostic below 500 ms and post-parse semantic
  tokens below 150 ms;
* Milestone 1: 10,000-line document features below 50 ms after parse;
* Milestone 3: 1,000-file project requests wait no more than 100 ms for an
  in-memory lock, with no request-thread disk I/O.

Do not remove a gate because a test is flaky.  Improve measurement isolation,
report enough data to diagnose the failure, and retain the documented limit.

Review and merge discipline
===========================

For each remediation change:

#. Identify the milestone step and review item it closes.
#. Confirm which branch/ref is under test before running commands.  Do not
   validate a later descendant and report it as evidence for an ancestor.
#. Add or update the acceptance test before considering the change complete.
#. Verify expected results independently of implementation output.
#. Run ``git diff --check``.
#. Run ``cargo fmt --check`` and the applicable Clippy commands for Rust.
#. Run the smallest relevant Rust and extension test sets.
#. Verify that the advertised method is implemented on the Tower-LSP backend.
#. For protocol wiring, run the in-process service and subprocess transcripts.
#. For a VS Code change, run the extension-host acceptance test against the
   real server, including edit, restart, shutdown, and a restart-during-startup
   case when lifecycle behavior changed.
#. Configure the extension test before opening its first Enaml document unless
   the test explicitly covers a startup/configuration race.
#. For a performance-sensitive change, run the relevant benchmark.
#. Inspect failures rather than weakening assertions, widening timeouts, or
   replacing exact fixtures with nonempty-result checks.
#. Rebase the next cumulative branch only after the branch below passes its
   exit gate.
#. Rerun inherited protocol tests on every rebased descendant.

Sphinx compilation is not part of this remediation plan and should not be used
as evidence that the implementation satisfies the milestone.

When a reviewer or implementation agent cannot run a required command, it must
state the concrete environment limitation and mark the corresponding gate as
unverified.  "Not run" must not be reported as "passed," and helper tests must
not substitute for an unavailable protocol or extension-host test.

Completion checklist
====================

The review is closed when:

* Tower-LSP is the sole JSON-RPC framing, routing, lifecycle, and
  client-message implementation;
* all previously advertised methods are reachable through typed
  ``LanguageServer`` implementations;
* a real VS Code client communicates with the real executable;
* all emitted positions are UTF-16 correct;
* all file keys and URIs use shared conversion;
* no feature bases semantic identity on text matching;
* persistent snapshot and project state retain no live Rowan red nodes or
  tokens;
* syntax pointers are qualified and resolved only against the matching
  document generation;
* typed red-view accessors own the shared structural extraction rules;
* request cancellation and versions prevent stale output;
* workspace indexing and shutdown manage real owned tasks;
* configuration changes reach the server and alter behavior;
* malformed and incomplete input is covered at every request layer;
* exact edits are applied in tests and compared to resulting source;
* each milestone passes its original exit demonstration and performance gate;
* M0-R1 through M0-R4 are closed with overlapping protocol and extension-host
  evidence;
* M0-R5 through M0-R7 are closed with cross-document, normalized-text, and
  startup-race tests;
* M0-R8 through M0-R10 are closed with exact launch-contract and
  host-version-compatible acceptance evidence;
* no review item is closed by a helper-only test or an implementation output
  copied into an expected fixture.
