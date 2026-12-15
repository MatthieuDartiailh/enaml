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

The Milestone 2 follow-up must not use a document-wide resolution table or a
single ``outer_provider`` value to simulate support.  At review time:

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
