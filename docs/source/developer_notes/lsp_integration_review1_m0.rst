.. _lsp_integration_review1_m0:

=====================================
LSP integration review 1: Milestone 0
=====================================

This document is the milestone-specific companion to
:ref:`lsp_integration_review1`.  The central document contains the common
protocol foundations, implementation rules, shared test matrix, and final
review discipline which apply here.

Status note
-----------

The first remediation sections below preserve the original review findings.
They are followed by three dated re-review rounds.  Consult the latest
``M0-R5 through M0-R7 re-review`` and ``M0-R8 through M0-R10 preventive gate``
sections for current Milestone 0 status rather than interpreting the original
blocking text as the present branch state.

Milestone 0 remediation
=======================

Priority
--------

This milestone is the highest-priority blocker.  The editor cannot currently
communicate with the server, so none of the subsequent milestone behavior is
externally usable.

M0.1: Adopt Tower-LSP on the server and a language client in VS Code
---------------------------------------------------------------------

Add ``tower-lsp`` and its required async runtime dependencies to
``crates/enaml-lsp``.  The binary's ``main`` must construct a Tower-LSP
``LanguageServer`` backend, wrap it in ``LspService``, and serve it with
``tower_lsp::Server`` on Tokio stdin/stdout.  Do not retain the existing
hand-written framing, dispatch, cancellation, or response code.

Use ``vscode-languageclient`` or an equivalent stdio LSP client implementation
in ``tools/vscode``.  The VS Code client must own:

* executable selection and argument construction;
* child-process stdin, stdout, and stderr;
* LSP framing;
* document selectors and synchronization;
* diagnostics;
* semantic-token requests;
* initialization and configuration;
* shutdown, restart, and failure notification.

The extension must not manually spawn a client without also implementing the
complete LSP transport.  Likewise, the Rust process must not implement a
second JSON-RPC stack.  Shell invocation remains prohibited.

Acceptance tests:

* unit tests cover user-setting, bundled, and ``PATH`` executable resolution;
* the Rust executable starts through ``LspService`` and
  ``tower_lsp::Server``;
* the custom ``transport.rs`` framing and dispatch path has no production
  callers and is removed;
* the child is started with the expected argument list and no shell;
* an extension-host test opens a ``.enaml`` file and observes the real
  handshake;
* a diagnostic and a semantic-token response originate from the real server;
* deactivation stops the client and leaves no child process.

M0.2: Repair process lifecycle ownership
----------------------------------------

Replace the shared-process restart pattern with a single-client lifecycle
state machine:

.. code-block:: text

   stopped -> starting -> running -> stopping -> stopped
                              |            ^
                              +--restart---+

An exit callback must only affect the client instance which generated it.
Restart must await stopping the previous client before starting a replacement.
Repeated restart, startup failure, and crash events must not create unowned
processes.  Log files and output channels must remain associated with the
correct generation.

Acceptance tests:

* rapid repeated restart commands produce one running generation;
* a delayed exit from the old generation cannot clear or stop the new one;
* deactivate after restart terminates the active generation;
* a failed start returns to a stopped state and reports an actionable error.

M0.3: Enforce lifecycle through Tower-LSP
-----------------------------------------

Implement ``initialize``, ``initialized``, and ``shutdown`` through Tower-LSP's
backend lifecycle.  Do not duplicate the JSON-RPC or LSP lifecycle state
machine in Enaml code.

Document state initialization must happen from the actual
``InitializeParams`` passed to the backend.  Application state may retain an
initialized/shutting-down guard only for data invariants which are not already
enforced by Tower-LSP.  Such a guard must not reject or reinterpret protocol
messages independently of the framework.

Acceptance tests:

* requests before initialization fail;
* duplicate or out-of-order initialization is rejected;
* duplicate shutdown follows LSP semantics;
* no diagnostics or tokens are emitted after shutdown;
* exit returns the specified zero or non-zero process status.

M0.4: Remove hand-written framing and verify Tower-LSP transport behavior
-------------------------------------------------------------------------

Delete the custom ``Content-Length`` parser, body allocator, dispatch loop,
and response writer.  Tower-LSP is the single owner of JSON-RPC framing and
routing.  Verify the framework's configured stream behavior at the executable
boundary rather than retaining duplicate size or header checks.

If the selected Tower-LSP transport or stream adapter supports an explicit
message-size or I/O limit, configure that at the service boundary.  The
application must not implement a parallel message parser.

Acceptance tests:

* zero, too large, non-numeric, duplicate, and conflicting lengths exercised
  at the Tower-LSP executable boundary;
* truncated bodies and trailing malformed data;
* valid binary JSON payloads after Unicode input;
* no panic or stdout contamination on malformed frames.

M0.5: Make the subprocess smoke test mandatory
-----------------------------------------------

Replace the current optional smoke test with a test that builds or locates the
exact executable.  Derive the suffix and architecture from the test platform.
The test must fail if the binary, fixture, or handshake is unavailable.

The transcript must assert:

* initialize capabilities;
* initialized notification;
* open of an incomplete file;
* exact diagnostic source, range, version, and message;
* semantic-token request and decoded token data;
* repair of the malformed binding and clearing of diagnostics;
* shutdown and exit status.

M0.6: Restore the Milestone 0 performance and coverage gates
------------------------------------------------------------

Add a repeatable benchmark fixture at least 1 MiB in size.  Report open-to-first
parser diagnostic and semantic-token time separately.  Use a median and a tail
measurement, and fail the documented 500 ms and 150 ms gates with sufficient
platform guidance for diagnosing a regression.

Also add explicit fixture coverage for BOM, PEP 263 decoding, Unicode,
combining characters, non-BMP characters, CRLF, final newlines, incomplete
input, and out-of-range conversion requests.

Milestone 0 exit gate
---------------------

Milestone 0 is complete only when all of the following are observed without
calling internal helpers:

* VS Code identifies an Enaml document;
* Tower-LSP is the only server-side LSP transport and dispatcher;
* the extension starts the real server through a language client;
* initialize and document synchronization complete;
* parser diagnostics appear for an incomplete file;
* repair clears the diagnostics;
* semantic tokens are returned and displayed;
* exact semantic-token fixtures classify declaration names, base types, and
  child types correctly;
* restart and deactivate manage the actual child process;
* real concurrent requests cannot publish a stale or post-shutdown result;
* malformed frames do not panic or contaminate stdout;
* typed initialization data is consumed by server state;
* the required performance gate is checked in automation;
* ``cargo fmt --check``, Clippy with ``-D warnings``, and
  ``git diff --check`` pass.

Milestone 0 re-review: 2026-12-14
---------------------------------

The first remediation successfully moved the server to Tower-LSP, replaced
the production framing path, connected VS Code through
``vscode-languageclient``, made the executable smoke test mandatory, and
added a passing 1 MiB performance gate.  These changes satisfy the structural
part of M0.1, M0.4, M0.5, and M0.6, but Milestone 0 is not yet complete.

The follow-up review found four remaining blocking areas.

M0-R1: Prevent stale and post-shutdown output
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Tower-LSP preventing a new post-shutdown request is not sufficient.  A
handler which started before a document change, close, cancellation, or
shutdown may continue running asynchronously and emit an obsolete result.

Every request or notification path which can perform work and then emit a
result must:

* capture the document version with the immutable snapshot;
* perform work without holding a lock across expensive parser or analysis
  operations;
* recheck shutdown and cooperative cancellation after work;
* atomically verify that the document still exists and remains at the captured
  version;
* publish diagnostics using the verified snapshot's version, not a version
  supplied by an older caller;
* drop a stale response or notification rather than return or publish it.

Tests must deliberately overlap operations.  At minimum:

* pause a diagnostic computation, change the document, then release it;
* pause token computation, close the document, then release it;
* start a request, then send cancellation and advance the version;
* start a request, then shut down and release it;
* assert the obsolete response and notification are absent, while a request
  for the newer document succeeds.

Ordering tests which complete the first operation before sending the second
message do not cover this requirement.

M0-R2: Classify exact declaration token positions
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Do not classify a token as a declaration merely because its immediate parent
is an ``EnamlDef``, ``ChildDef``, function, or parameter container.  Find the
exact structural child or token which represents:

* the ``enamldef`` name;
* a template, declarative function, Python function, or Python class name;
* a storage, constant, alias, or event declaration name;
* an explicit child ID;
* a function or template parameter.

Base classes, child types, annotations, defaults, and similarly parented
expressions are references or other lexical tokens, not declarations.

The semantic-token fixtures must assert exact decoded positions, lengths,
types, and modifiers for:

.. code-block:: enaml

   enamldef MainWindow(Window):
       attr title: str
       Label:
           text := "hello"

Expected data must not bless an existing incorrect classification merely
because the subprocess test and implementation produce the same array.
Assertions should explicitly identify ``MainWindow`` as the declaration and
``Window`` and ``Label`` as non-declaration references.

M0-R3: Consume typed initialization state
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Receiving ``InitializeParams`` in the Tower-LSP trait method is not enough:
the production backend must consume the values which M0 requires.

At minimum, initialization must:

* capture workspace roots or folders without converting them back through raw
  JSON;
* retain client capabilities relevant to later client requests;
* validate and apply typed initialization options;
* configure the parser target version in the document store;
* reject conflicting or malformed initialization options explicitly;
* make target-version diagnostics reflect the configured version.

Add a protocol test which initializes with a non-default target version and a
workspace value, then opens a target-version-sensitive fixture and observes
the configured result.  A test which only confirms that ``InitializeParams``
deserializes does not close this item.

M0-R4: Complete observable end-to-end and CI checks
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The helper and subprocess tests pass, but the following remain mandatory:

* in the extension host, edit the malformed fixture and observe diagnostics
  clear after repair;
* verify the real VS Code provider returns exact decoded semantic tokens;
* restart and deactivate a real spawned server and assert the child exits;
* include actual child-process tests for repeated restart and failure to stop;
* exercise BOM, PEP 263, CRLF, combining, and non-BMP input through the
  executable protocol, not only in snapshot helpers;
* cover zero, excessive, duplicate, and conflicting frame lengths plus trailing
  malformed data;
* run ``cargo fmt --check`` and Clippy with the same arguments as CI;
* run ``git diff --check`` and remove all introduced whitespace errors.

The branch must pass the configured CI commands locally or with an explicit
environment limitation.  A passing subset such as ``cargo test`` is not
evidence that the remediation is complete.

M0-R1 through M0-R4 re-review: 2026-12-14
----------------------------------------

The second review confirms that M0-R2 and M0-R3 are complete.  Exact
declaration-versus-reference token positions are tested, and typed
initialization state controls the target parser version and diagnostics.

M0-R1 is improved but not complete: same-document changes, close, cancellation,
and shutdown suppress held work, but the implementation uses a process-wide
generation which also invalidates unrelated documents.  M0-R4 remains
incomplete because the real VS Code 1.85 extension-host test closes the
LanguageClient stream during startup and times out before diagnostics.  The
review also found a BOM position inconsistency in the end-to-end path.

M0-R5: Scope invalidation to the affected document
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Remove the process-wide document generation from ordinary open and change
validation.  A document must be invalidated by:

* its own open, replacement, or close generation;
* its own document version and current text;
* a separate server lifecycle or shutdown state.

Changing or opening document B must never cancel a request, suppress a
diagnostic, or invalidate tokens for document A.

The existing same-URI overlap tests are retained.  Add a cross-document test
which:

#. holds analysis for document A;
#. opens or changes document B;
#. releases work for A;
#. verifies A's result is delivered;
#. verifies B's independent result is delivered;
#. closes B and verifies a later held request for A is still unaffected.

Shutdown invalidation remains process-wide and must be checked separately from
document invalidation.  Do not solve this with a wider global generation
counter; the generation key must include the document identity.

M0-R6: Normalize source once before parsing and position conversion
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The snapshot must be the single text normalization boundary.  A leading BOM
must be removed or otherwise represented consistently before:

* lexer and parser offsets are generated;
* Rowan text is retained;
* ``LineIndex`` is constructed;
* diagnostics and semantic-token ranges are emitted.

The parser must not operate on stripped bytes while LSP conversion operates on
the original BOM-bearing string.  Preserve original encoding only as optional
source metadata; do not mix it into offset conversion.

Add real executable tests which assert:

* exact semantic-token positions for a BOM-prefixed source;
* exact diagnostic positions for a BOM-prefixed malformed source;
* unchanged behavior for UTF-8 without a BOM;
* PEP 263 decoded source through the executable;
* CRLF, combining characters, and non-BMP characters in the same end-to-end
  fixture.

An executable test which merely receives any token response or diagnostic does
not close this item.

M0-R7: Make LanguageClient startup and restart serialized
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The VS Code 1.85 gate timed out because the extension attempted to stop or
dispose a ``LanguageClient`` whose ``start()`` was still pending.  The client
was in ``starting`` or ``startFailed``, where ``vscode-languageclient`` does
not permit ``stop()``.  The resulting stream close and ``EPIPE`` occurred
before diagnostics.

Implement one generation-owned lifecycle:

* store the ``start()`` promise for the active generation;
* queue a restart requested while starting;
* await startup settlement before stopping or replacing that generation;
* call ``stop()`` only after the client reaches ``Running``;
* for ``StartFailed`` or ``Stopped``, dispose the failed generation using an
  awaited, supported cleanup path;
* never call ``stop()`` as the fallback for a failed ``start()``;
* start the replacement only after the previous generation reaches a terminal
  state;
* ignore state callbacks and process exits from an older generation.

Use an explicit state model:

.. code-block:: text

   stopped -> starting -> running -> stopping -> stopped
                  |                      ^
                  +-> startFailed -> disposed

The main extension-host test must:

#. configure ``enaml-lsp.path`` before opening or activating an Enaml document;
#. avoid launching a ``.enaml`` document as a VS Code ``launchArg`` before the
   configuration is in place;
#. open the fixture only after the test configuration is applied;
#. observe diagnostics and exact tokens;
#. repair the document and observe diagnostics clear;
#. restart twice and observe the old child exit;
#. deactivate and observe the active child exit.

Add a separate regression test for a configuration change during
``LanguageClient.start()``.  It must prove that restart is queued, the starting
generation finishes or fails cleanly, and only one replacement runs.

On failure, capture:

* client lifecycle state transitions;
* active and attempted generation;
* child PID and exit code;
* stderr and LanguageClient output-channel text;
* whether the close happened during start, running, stop, or dispose.

The test must fail with this evidence instead of only reporting a diagnostics
timeout.

M0-R5 through M0-R7 completion gate
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The second follow-up is complete only when:

* cross-document overlap does not invalidate either document;
* BOM and decoded-source ranges are exact through the real executable;
* VS Code 1.85 passes the extension-host gate without a stream close;
* a restart during startup is covered and leaves one managed child;
* all Rust, Node, subprocess, extension-host, formatting, Clippy, and diff
  gates pass.

M0-R5 through M0-R7 re-review: 2026-12-15
----------------------------------------

The third review confirms M0-R5 and M0-R6.  Requests are now invalidated per
document, the cross-document overlap test passes, and BOM normalization occurs
before parser and UTF-16 position conversion.

M0-R7 required one additional launch-contract correction.  The
``vscode-languageclient`` command-executable transport appends ``--stdio`` to
the configured server command.  The Rust executable rejected every nonempty
argument and exited with code 2 while initialization was pending.  That process
exit closed the stream; ``EPIPE``, ``startFailed``, and the later stop errors
were consequences of this earlier failure, not a Tower-LSP framing defect.

The completed fix:

* accepts exactly ``--stdio`` as the stdio mode;
* continues to reject unsupported arguments;
* adds a unit test for the launch argument contract;
* uses the VS Code 1.85
  ``vscode.provideDocumentSemanticTokens`` command for the host gate;
* returns the lifecycle evidence API from ``activate()``;
* tracks the child PID in extension-owned state rather than relying on
  ``LanguageClient._serverProcess`` in the test;
* captures the pending start promise before marking deactivation;
* removes cleanup calls which produced rejected, unawaited ``dispose()`` or
  ``stop()`` promises for failed-start clients;
* asserts the client is actually ``starting`` before queuing the dedicated
  startup-race restart.

The real VS Code 1.85 main extension-host and startup-race runs now pass, as do
the Node lifecycle tests, subprocess protocol tests, Rust quality gates, and
Python extension checks.

No additional unrelated semantic or server correctness defect was found in
this review.  The remaining hardening below is preventive for later
milestones, particularly future VS Code productization and any new server
launch or lifecycle path.

M0-R8: Preserve the actual client launch contract
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

For every supported launch mechanism, test the exact command line produced by
the real client library rather than assuming an empty argument list.

The executable integration suite must:

* launch once with no arguments for direct use;
* launch with ``--stdio`` as produced by ``vscode-languageclient``;
* reject unsupported arguments with a non-zero status and stderr;
* verify the process remains alive through initialization and receives
  document synchronization;
* assert the extension's configured argument list matches the server's
  accepted contract.

If a future client library begins supplying ``--clientProcessId`` or another
standard option, either adopt and define its semantics explicitly or adjust
the server launcher so the option is not passed accidentally.  Never fix a
launch failure only by ignoring the framework's stream-close symptoms.

M0-R9: Keep VS Code host tests version-correct
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The extension-host test must use commands and APIs present in the exact VS
Code version under test.  A command registered by a newer host cannot be used
as evidence against VS Code 1.85.

For version-specific features:

* inspect or probe the command registry at runtime;
* use the oldest supported documented command;
* keep the exact semantic data assertions unchanged when adapting the command
  name;
* do not replace an unavailable command with a no-op or an assertion that the
  server advertises the capability.

Activation must return any test or extension lifecycle API explicitly.
``extension.exports`` is the value returned by ``activate()``; module exports
alone are not evidence that an extension host can observe state.

M0-R10: Avoid private client state and unawaited disposal
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Tests and production diagnostics should prefer extension-owned lifecycle and
child state.  Do not depend on private LanguageClient fields such as
``_serverProcess`` when the same state can be captured by the launch path or
the extension itself.

Async cleanup must be supported in every state:

* a running client is stopped through the supported stop promise;
* a starting client is awaited before deciding whether to stop or release it;
* a failed or stopped client is released without calling ``stop()`` or
  ``dispose()`` when the library rejects those operations in that state;
* every cleanup promise is awaited or has an explicit rejection handler;
* deactivation captures the start promise before changing the public lifecycle
  state;
* state callbacks from an old generation cannot clear the current generation.

The deterministic startup-race test must assert the lifecycle is actually
``starting`` before triggering restart.  Merely waiting for a PID and then
changing configuration is not a startup-race test.

M0-R8 through M0-R10 preventive gate
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Close these items when:

* the no-argument and ``--stdio`` executable launch paths both pass;
* VS Code 1.85 tests use only commands registered by that host;
* the startup-race test proves ``startPending`` and replacement behavior;
* no unhandled stop/dispose rejection appears in the host log;
* extension diagnostics expose PID, exit, and lifecycle state without private
  LanguageClient test dependencies;
* the main and startup-race extension-host runs both pass.
