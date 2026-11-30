.. _lsp_parser_development_plan:

==================================
Enaml LSP parser development plan
==================================

This is the execution plan for the :ref:`lsp_parser_architecture`.  Grammar
changes during implementation must follow the
:ref:`lsp_parser_grammar_maintenance` process.

Detailed parser development plan
================================

Phase 0: freeze the contract
----------------------------

Goals:

* select the existing Logos lexer API as the sole lexical source;
* define ``TokenKind`` and ``SyntaxKind``;
* define semantic-token/trivia ownership;
* specify parser target-version configuration;
* record current PEG provenance and file checksum.

Deliverables:

* ``enaml-syntax`` token and node-kind definitions;
* a parser token adapter;
* lexer reconstruction tests;
* a test helper that renders the entire Rowan tree, ranges, tokens, and text;
* the generated YAML rule specifications in ``parser_migration/rules/``;
* the deterministic generator and schema/content checker in
  ``parser_migration/scripts/``;
* the normative node inventory in :ref:`lsp_parser_rowan_nodes`;
* the lowering contract in :ref:`lsp_parser_ast_lowering`.

Exit criteria:

* every lexer fixture satisfies exact round-trip reconstruction;
* newline, indentation, f-string, t-string, soft-keyword, and operator fixtures
  have explicit token snapshots;
* no parser code depends directly on Logos internals other than through the
  adapter.
* all top-level PEG rules have exactly one specification, and both generation
  and non-strict validation pass.

Phase 1: parser and Rowan infrastructure
----------------------------------------

Goals:

* build the event stream and forward-parent support;
* build a semantic-token cursor;
* implement token insertion, error, expectation, checkpoint, and marker
  primitives;
* define diagnostics with source ranges;
* define parser contexts and synchronization helpers.

Deliverables:

* empty-file and token-only root parsing;
* missing-token diagnostics without synthetic source;
* ``ERROR`` node construction;
* round-trip and incremental-equivalence tests for incomplete source.

Exit criteria:

* all currently emitted events produce a valid Rowan tree;
* every bump preserves attached trivia exactly;
* parser progress can be asserted in repetition and recovery loops.

Phase 2: Python expressions
---------------------------

Implement in this order:

1. atoms: names and numeric/string literals;
2. parentheses, tuples, lists, sets, dictionaries;
3. postfix calls, attributes, and subscriptions;
4. ``await``;
5. unary and ``**``;
6. multiplicative, additive, shift, bitwise operators;
7. comparison chains;
8. ``not``;
9. ``and`` and ``or`` chains;
10. conditional expressions;
11. lambdas;
12. named expressions and expression contexts;
13. yield forms and starred forms;
14. comprehensions, calls, arguments, slices, and assignment targets;
15. f-string/t-string replacements and format specifications.

Deliverables:

* a binding-power table;
* parser functions with manifest entries;
* valid expression snapshots;
* invalid and incomplete-expression snapshots;
* precedence property tests.

Exit criteria:

* all expression fixtures currently accepted in ``tests/core/parser/valid`` have
  a lossless Rowan parse;
* generated source examples reconstruct exactly;
* binding edge cases such as unary/power, comparisons, lambdas, ternaries,
  calls, comprehensions, and assignment expressions are explicit snapshots.
* every expression node required by :ref:`lsp_parser_rowan_nodes` has a typed
  wrapper and a concrete tree test; PyO3 AST conversion tests are added in
  Phase 7.

Phase 3: Python statements and blocks
------------------------------------

Implement in increasing dependency order:

1. simple statements and semicolon lists;
2. assignments and annotated assignments;
3. imports;
4. return, raise, assert, global, nonlocal, delete, yield;
5. function and class definitions;
6. parameter and argument lists;
7. if, while, for, with, try;
8. match/case patterns;
9. type aliases and type parameters;
10. decorators and type comments.

Deliverables:

* statement FIRST-set registry;
* block parser with indentation-aware recovery;
* parameter-list state machine;
* target validators;
* Python fixture parity snapshots.

Exit criteria:

* the current valid Python fixture corpus parses losslessly;
* target- and version-sensitive forms produce feature uses rather than changing
  syntax recognition;
* each existing ``invalid_*`` category has either a dedicated recovery test or
  a documented reason it is reached generically.

Phase 4: Enaml overlay
----------------------

Implement:

1. module item dispatch and Python/Enaml module grouping;
2. pragmas;
3. enamldefs, bodies, and single-line items;
4. storage, alias, and const expressions;
5. bindings and extended bindings;
6. Enaml operator expressions and block operators;
7. child definitions and nested bodies;
8. declarative functions and overrides;
9. templates, parameters, instantiations, identifiers, and bindings.

Deliverables:

* Enaml-specific node kinds;
* soft-keyword dispatch isolated from Python identifier use;
* body parser inventory for each legal item set;
* operator adjacency diagnostics for ``::`` and ``=>``;
* all valid Enaml fixture snapshots.

Exit criteria:

* all valid Enaml fixtures parse losslessly;
* ``<<``, ``>>``, ``::``, ``:=``, ``=`` and ``=>`` are correct in both Python
  expression and Enaml binding contexts;
* nested child and template bodies recover at the nearest ``DEDENT``.

Phase 5: diagnostics and invalid PEG rules
------------------------------------------

Port the 54 current ``invalid_*`` rules as categorized recovery behavior.  Do
not port each immediately as an independent parser branch if two rules reach the
same synchronization behavior.

Deliverables:

* an invalid-rule manifest with PEG rule, Rust diagnostic, and synchronization;
* parity tests for diagnostic ranges and categories;
* stable parser states for malformed edits common in an editor:
  missing delimiters, colons, indentation, arguments, operators, and names.

Exit criteria:

* a malformed fixture never loops;
* each fixture reaches a bounded synchronization token;
* diagnostic ranges point into the smallest stable affected construct;
* all source remains in the Rowan tree.

Phase 6: Python feature versioning and 3.15
------------------------------------------

Implement generic feature-use tracking before each individual feature.

First add:

* lazy imports;
* starred list/set/generator comprehensions;
* double-starred dictionary comprehensions.

Then verify the existing gates for:

* 3.8 assignment expressions and positional-only parameters;
* 3.9 generic decorators and parenthesized context managers;
* 3.10 pattern matching;
* 3.11 exception groups;
* 3.12 type aliases and type parameters;
* 3.14 unparenthesized exception lists and t-strings;
* 3.15 lazy imports and comprehension unpacking.

Deliverables:

* a target-version configuration API;
* feature IDs and minimum-version table;
* diagnostics independent of AST construction;
* parser snapshots that are identical across target versions.

Exit criteria:

* changing the target version never changes Rowan recognition;
* syntax remains unchanged; only diagnostics and Python-conversion capability
  change;
* the Python 3.15 additions match the worked examples in this document.

Phase 7: corpus-driven PyO3 AST conversion
------------------------------------------

Use the existing valid-fixture suite as the primary migration oracle while
completing parser and lowering behavior together.  Parser recognition and AST
construction are now sufficiently complete for
``tests/core/parser/test_valid_files.py --rust-parser`` to identify the exact
remaining discrepancies.  Keep the legacy parser available as the reference
implementation until the complete corpus is green on the Rust backend.

Implement the strict, Python-only conversion described in
:ref:`lsp_parser_ast_lowering`; no AST object should be constructed from
unparsed source text, and the LSP must never invoke this path.

Current validation baseline
~~~~~~~~~~~~~~~~~~~~~~~~~~~

On Python 3.15, the legacy backend passes all 198 valid fixtures.  The
initial Rust baseline was 42 passed and 156 failed.  The current Rust
baseline is 135 passed and 63 failed.  Selected focused Rust suites pass
153 checks, and the compound-statement suite passes 20/20 after tuple-``for``
target fixes.  The parser crate's valid/invalid corpus and round-trip tests
are green.  StorageExpr, f-string/t-string lowering, TryStar, match subjects,
and tuple-for targets have been corrected since the initial Rust baseline.
The remaining 63 failures are concentrated in pattern
locations, assignment and statement lowering, T/f-string edge cases, imports,
type comments/type parameters, Enaml declarations/templates, and several
structural host-compatibility fields.

Manifest status audit
~~~~~~~~~~~~~~~~~~~~

The 285 YAML specifications and the 198 valid fixtures do not form a
one-to-one inventory.  The grammar contains wrapper, helper, and recovery
rules that several Rust parser functions implement together.  For example,
``comparison`` and one Pratt parser implement the comparison helpers, while
``primary`` owns attribute, call, and subscription behavior that the PEG
expresses through several rules.  A fixture that passes may therefore cover
many rules; a PEG rule can also have alternatives that the passing fixture
does not exercise.

The current manifest inventory is 43 ``implemented``, 27 ``confirmed``, and
215 ``needs-review`` specifications.  The unreviewed population is split into
161 valid-syntax rules and 54 ``invalid_*`` recovery rules.  The manifest is
schema-valid and complete: the non-strict checker validates all 285
specifications, but ``implemented`` is a statement about the reviewed
migration record, not a count of one-to-one Rust functions.

The audit used the available test layers separately:

===============================  ============================================
Evidence layer                   Result
===============================  ============================================
YAML schema and grammar coverage  All 285 specifications validate
Rust Rowan valid-corpus parsing   All valid Python and Enaml fixtures round-trip
Rust Rowan invalid-source handling All 266 Python invalid sources round-trip
Python AST valid-corpus lowering  135 of 198 fixtures pass on Python 3.15
Python invalid-error parity       275 fail and 6 skip through ``--rust-parser``
===============================  ============================================

This separates the apparent discrepancy:

* The shared Rust expression, statement, and Enaml parser paths provide
  substantially broader Rowan coverage than the ``implemented`` count
  suggests.  A single reviewed semantic rule can subsume numerous PEG helper
  and list rules.
* Several ``needs-review`` rules are implementation-covered but do not yet
  have their own confirmed entry, FIRST/follow-token description, Rowan-node
  inventory, PyO3 decision, and rule-specific tests.  Examples include grammar
  wrappers and helpers around definitions, arguments, literal displays,
  comparison operators, and patterns.
* Valid-corpus round-trip success does not justify promotion to
  ``implemented``: the Python AST layer still fails 63 fixtures, and the
  Python invalid-fixture layer does not yet provide legacy diagnostic parity.
* A valid fixture passing under ``--rust-parser`` may use an implementation
  recorded under its parent PEG rule.  It is therefore evidence that the
  shared implementation deserves review, not automatic evidence that every
  traversed YAML helper is complete.

Do not promote YAML status merely from a corpus pass count.  Audit a rule from
the implementation outward, attach a concrete valid fixture and rowan test,
record which parent entry owns helper behavior, and add or associate a Rust
invalid/recovery test before marking it ``implemented``.  Until that review is
completed, the 215 unreviewed records remain intentional conservative
bookkeeping.  They are not a claim that each rule still requires an
independent parser implementation.

Immediate next steps
~~~~~~~~~~~~~~~~~~~~

1. Make the remaining 63 valid AST fixtures green, starting with assignment
   targets, yield/for statements, formatted-string edge cases, pattern
   locations, and host-compatibility fields.
2. Make Python invalid-fixture errors match legacy diagnostics; the current
   baseline is 275 failures.
3. Audit only the rules reached by those fixes: record parser ownership,
   Rowan/lowering decisions, and valid/invalid test evidence.
4. Promote reviewed helper rules in coherent groups rather than creating
   one-off parser implementations.
5. Make ``--rust-parser`` the default only after valid and invalid suites are
   green; retain ``--legacy-parser`` as the comparison oracle.

Address these failure classes in the following order:

1. **Make the AST-constructor contract explicit.** **Completed.**
   Separate location-bearing expression and statement nodes from location-less
   module, operator/helper, ``arguments``, ``comprehension``, and ``withitem``
   nodes.  A constructor API must prevent source-location keywords from being
   supplied to nodes whose CPython ``_attributes`` does not contain them.
   The first corpus run found 68 location-keyword failures across
   ``ast.Expression``, ``ast.arguments``, ``ast.comprehension``, and
   ``ast.withitem``.  Those nodes now use the location-free constructor; a full
   rerun produces no ``unexpected keyword argument 'lineno'`` failures.  The
   55-fixture pass-rate increase also exposed subsequent errors in 13 fixtures
   that had previously failed during AST construction.
2. **Repair parser-shaped failures by category.**
   Start with formatted-string/token boundaries and literal reconstruction,
   then expression delimiter and postfix recovery, and finally ``match``,
   ``for``, ``try``/``except*``, and Enaml body cases.  Add a focused regression
   test for each syntax rule, but use the corpus result as the completion
   criterion.
3. **Restore exact Python AST parity.**
   Resolve structural differences before source-location differences so a
   broad location bug cannot conceal a wrong AST shape.  Pay particular
   attention to ``Try`` versus ``TryStar``, argument classification, starred
   targets and class bases, pattern names, and location ownership.
4. **Restore Enaml AST and compiler parity.**
   Fix storage typename selection, operator and template bodies, template
   instantiations, Enaml function/declaration nodes, and pragma warnings.
   Every valid fixture must not only parse but compile through
   ``EnamlCompiler.compile``.
5. **Repeat the complete differential run after every category.**
   Do not mark a grammar rule complete from a focused test alone.  New lowering
   code must reduce the complete-corpus failure set without regressing a
   passing fixture.

Keep the existing structural comparisons, including source attributes,
Unicode positions, and Enaml compiler validation.  Narrow focused tests are
allowed to accelerate iteration, but neither xfails nor weakening AST dumps
may be used to hide corpus discrepancies.  Normalize only an explicit,
documented host-version field difference.

The Python 3.15 acceptance commands are::

    pytest tests/core/parser/test_valid_files.py --legacy-parser
    pytest tests/core/parser/test_valid_files.py --rust-parser

Deliverables:

* a PyO3 conversion entry point for the existing Python parser API;
* direct construction of current Python ``ast`` and Enaml ``enaml_ast``
  objects through location-aware and location-less constructor paths;
* operator block synthetic-function construction;
* template and enamldef validation;
* target-context validation;
* literal and formatted-string decoding;
* runtime-version field adaptation;
* focused regression tests tied to categories from the full-corpus report;
* a green Rust run of the complete valid-fixture suite.

Exit criteria:

* all 198 valid fixtures pass through ``--rust-parser`` on Python 3.15;
* all valid Python fixtures are structurally equal to ``ast.parse`` with source
  attributes included;
* all valid Enaml fixtures produce the expected Enaml AST and compile with
  ``EnamlCompiler``;
* valid Rust-parser runs contain no construction ``TypeError`` and no parser
  ``SyntaxError``;
* pragma and other expected warnings remain behaviorally equivalent to the
  legacy parser;
* conversion does not expose or mutate Rowan;
* Python receives no intermediate syntax or neutral AST objects;
* the LSP continues to use Rowan alone and never calls the PyO3 conversion
  entry point.

Phase 8: LSP integration
-----------------------

Integrate in small feature increments:

1. document parse and reparse;
2. syntax diagnostics;
3. version diagnostics;
4. document symbols;
5. folding ranges;
6. formatting anchors;
7. completion-sensitive parsing;
8. rename and reference scopes.

Deliverables:

* immutable syntax snapshots;
* document version/race handling;
* a stable public syntax API;
* incremental parse reuse only after exact-match performance evidence.

Exit criteria:

* edits cannot race stale diagnostic results;
* incomplete documents retain useful syntax;
* core operations work on source with errors;
* benchmarks establish acceptable parse and allocation behavior on large Enaml
  files.

Definition of done
==================

The reusable lexer and parser are complete enough to support the LSP when:

* the lexer is the only lexical implementation;
* lexing and Rowan parsing both reconstruct source exactly;
* every PEG rule is classified in the manifest;
* every rule specification has a confirmed parser, Rowan, recovery, PyO3
  conversion, and test decision before its parser implementation is merged;
* all expression precedence is data-driven and special cases are documented;
* all indentation and soft-keyword behavior is explicit;
* all current Python and Enaml valid fixtures pass the
  ``tests/core/parser/test_valid_files.py --rust-parser`` acceptance run,
  including Python AST comparison and Enaml compiler validation;
* the legacy parser remains a green differential oracle until the Rust parser
  is made the default;
* invalid input produces stable, lossless trees;
* Python target versions create diagnostics without changing syntax shape;
* the Python 3.15 lazy-import and comprehension cases satisfy their worked
  examples;
* the Python-only PyO3 converter consumes Rowan internally, while the LSP uses
  Rowan diagnostics directly and never constructs Python objects;
* the grammar-diff CI protocol identifies required parser updates for a future
  PEG change.
