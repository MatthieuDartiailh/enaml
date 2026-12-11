.. _developer_notes:

Developer notes
================

These notes are meant to help developers and contributors with regards to some
details of the implementation and coding style of the project.

.. toctree::
   :hidden:

   lsp_parser_architecture
   lsp_parser_rowan_nodes
   lsp_parser_ast_lowering
   lsp_parser_grammar_maintenance
   lsp_parser_python_315
   lsp_parser_development_plan
   lsp_integration_plan

LSP parser design
-----------------

The LSP parser notes specify the design and execution plan for a lossless Rust
parser:

* :doc:`lsp_parser_architecture` covers reuse of the Logos lexer, PEG-to-Pratt
  translation, recursive-descent boundaries, and Rowan construction.
* :doc:`lsp_parser_rowan_nodes` specifies every concrete Rowan node and its
  structural children.
* :doc:`lsp_parser_ast_lowering` specifies the PyO3-only conversion of internal
  typed red syntax to the existing Python and Enaml AST objects.
* :doc:`lsp_parser_grammar_maintenance` provides the human-readable decision tree
  for translating future PEG changes.
* :doc:`lsp_parser_python_315` applies the rules to lazy imports and unpacking
  in comprehensions.
* :doc:`lsp_parser_development_plan` defines the phased implementation and
  acceptance criteria.
* :doc:`lsp_integration_plan` breaks LSP server, editor, semantic analysis, and
  VS Code integration work into independently testable steps.

Python codebase
---------------

The Python codebase currently targets Python 3.6+, strives to follow PEP 8 and
uses Numpy style docstring.


Python Rust bindings
--------------------

Native Python bindings live in ``crates/enaml-python`` and are built with
PyO3 and Maturin. The workspace can be checked and formatted with:

.. code-block:: console

    cargo fmt --check
    cargo clippy --workspace --all-targets -- -D warnings
    cargo test --workspace
    maturin develop
