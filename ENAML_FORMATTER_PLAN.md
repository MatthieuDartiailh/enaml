# Standalone Enaml Formatter Plan

## 1. Non-negotiable contract

1. **The Rowan parser is the single source of truth**
   - Consume the existing lossless CST from `crates/enaml-syntax` and
     `crates/enaml-parser`.
   - Do not introduce a second lexer, regex-based parser, or string-rewrite
     pass.
   - Do not use the Python or Enaml AST as the formatting input.

2. **Byte-for-byte Ruff compatibility for standard Python**
   - For a document accepted as ordinary Python, output must match Ruff format
     with the same options.
   - Pin Ruff 0.17.0 in the test tooling; update it only in explicit, reviewed
     changes.
   - Initial option set:
     - line width: 88;
     - spaces, 4-wide indentation;
     - double-quote preference;
     - respect magic trailing commas;
     - stable, non-preview formatting.

3. **Safe mixed documents**
   - Python syntax inside an `.enaml` file uses exactly the same rules as
     top-level Python.
   - Enaml constructs extend the Python formatting rules rather than changing
     them.
   - Invalid or incomplete input is returned unchanged with a syntax error.
     Formatting is full-document only initially.

4. **Standalone delivery**
   - Provide a reusable Rust library and an `enaml-format` executable.
   - Do not depend on the VS Code extension or launch Ruff at runtime.
   - LSP integration consumes the library rather than owning formatting logic.

## 2. Proposed crate and module layout

Add `crates/enaml-formatter`:

```text
crates/enaml-formatter/
  src/
    lib.rs                 # public API and format orchestration
    options.rs             # Ruff-compatible formatting options
    context.rs             # Rowan nodes, source offsets, comments, suppression
    document/
      mod.rs               # generic pretty-print IR
      builder.rs           # group/indent/line/break primitives
      printer.rs           # line fitting and final rendering
    python/
      mod.rs               # dispatch for Python CST nodes
      expressions.rs
      statements.rs
      suites.rs
      patterns.rs
      strings.rs
      comments.rs
    enaml/
      mod.rs               # Enaml-specific dispatch
      declarations.rs
      bindings.rs
      children.rs
      templates.rs
    source.rs              # newline, BOM, and encoding handling
    error.rs
    bin/
      enaml-format.rs
  tests/
    format.rs
    idempotence.rs
    ruff_compat.rs
    semantic.rs
    fixtures/
      python/
      enaml/
  fuzz/
```

Public API:

```rust
pub fn format_source(
    source: &str,
    options: &FormatOptions,
) -> Result<FormattedSource, FormatError>;
```

The parser result must be rejected if `parse.has_errors()` is true. The
formatter must never silently format malformed syntax.

## 3. Parser-readiness milestone

The CST is lossless and already models all major Enaml constructs through nodes
including `EnamlDef`, `Binding`, `OperatorExpr`, `TemplateInst`, and `DeclFunc`.

Before implementing layout rules, make the CST formatter-friendly:

1. Add typed accessors for:
   - declaration names and base types;
   - child type, child identifier, and template-instantiation targets;
   - declaration annotations and default values;
   - alias targets and qualified names;
   - pragma argument lists;
   - function parameters and return annotations;
   - operators and right-hand sides.

2. Where a construct is currently represented only by raw token children,
   particularly pragmas, bases, aliases, and template-instantiation suffixes,
   add or refine small CST wrapper nodes.

3. Do not encode formatter whitespace in parser node structure.
   - `Whitespace`, comments, newlines, `Indent`, and `Dedent` remain represented
     as lossless tokens.
   - Formatter output is a new document, not a rewritten green tree.

4. Add parser fixtures proving that every formatter-accessible field:
   - occurs in exactly one expected location;
   - retains comments and source ranges;
   - round-trips losslessly.

This avoids formatter code depending on positional child scans, which would
make rules difficult to review and easy to break.

## 4. Formatting architecture

### 4.1 Rowan dispatch

Formatting starts with `Root` and recursively dispatches by `SyntaxKind`.

```text
Root
 ├─ Python statement nodes → Python formatter
 └─ Enaml declaration/body nodes → Enaml formatter
```

Expressions, annotations, statements in operator blocks, and declarative
function bodies all return to the Python formatter. This is the main
Ruff-compatibility boundary.

### 4.2 Pretty-print document

Use a small generic document algebra modeled on formatter IR:

- text;
- spaces;
- hard and soft lines;
- line suffixes for trailing comments;
- indented groups;
- bracket groups;
- conditional breaks;
- group fitting;
- verbatim regions.

The renderer chooses line breaks from a requested line width. Formatting rules
must emit semantic intent—“space”, “breakable group”, “indent”—rather than
precomputed strings.

### 4.3 Comment ownership

Comments are attached before formatting to a stable owner:

- leading;
- trailing;
- dangling inside brackets;
- body-leading or body-trailing.

The attachment algorithm handles:

- inline comments after bindings and declarations;
- comments between parameters or collection items;
- comments immediately before an indented child;
- comments inside operator blocks;
- `# fmt: off`, `# fmt: on`, and `# fmt: skip`;
- type comments and `noqa` comments without moving them away from the relevant
  statement.

For Enaml, `fmt: skip` applies to the smallest complete construct:

- a binding;
- a child and its body;
- an `enamldef`, template, or declarative function and its body.

### 4.4 Source preservation

Formatting must preserve:

- UTF-8 and declared source encoding when invoked on files;
- a BOM if present;
- the dominant newline style;
- one final newline according to Ruff behavior;
- `# fmt` regions verbatim.

## 5. Standard Python compatibility work

Implement ordinary Python formatting in this order:

1. Tokens and lexical spacing.
2. Expressions and operator precedence.
3. Calls, subscriptions, displays, comprehensions, and keyword arguments.
4. Assignments, annotations, imports, returns, assertions, and simple suites.
5. Functions, classes, decorators, parameters, and suites.
6. Conditionals, loops, `try`, `with`, and pattern matching.
7. Strings, f-strings, t-strings, docstrings, and adjacent-string concatenation.
8. Type parameters and Python 3.11–3.15 syntax.
9. Comments and suppression directives.
10. Blank-line and module-layout policy.

The Python implementation must cover every node already exposed by the parser,
rather than only examples currently used by Enaml files.

The formatter must not:

- reorder or merge imports;
- remove semicolons only as a lint transformation;
- alter expression values;
- normalize string contents;
- sort fields or members.

String-quote normalization is allowed only when Ruff would make the same
semantics-preserving change.

## 6. Reviewable Enaml formatting rules

These rules are intentionally explicit and should be reviewed independently
from the Python implementation.

### General Enaml rules

- Indentation is exactly four spaces per level.
- No tabs are emitted.
- Soft keywords use one ordinary space from their following name.
- There is no space before `:` in headers or declarations.
- There is one space around binding operators:
  - `=`;
  - `:=`;
  - `<<`;
  - `>>`;
  - `::`.
- `=>` is formatted as a declaration operator with one space on each side.
- Dotted targets remain compact: `panel.content.text`.
- Qualified identifiers are never line-broken internally.
- Python RHS expressions use the Python/Ruff layout engine.
- An operator followed by a newline owns an indented Python suite.
- Blank lines:
  - top-level `enamldef` and `template` use class/function-level spacing;
  - one existing grouping blank line may remain inside an Enaml body;
  - multiple consecutive internal blank lines collapse to one;
  - child entries do not gain a blank line merely because they are nested
    declarations.

### Rule table

| Construct | Canonical rule | Example after formatting |
| --- | --- | --- |
| Enaml definition | One space after `enamldef`; no base-list spaces; no space before colons; optional root identifier after the header colon | `enamldef Main(Window): main:` |
| Template definition | Function-like parameter list; annotation colon has no leading space; defaults and commas use Python parameter rules | `template LabelPanel(Content: Widget, count=1, *rest):` |
| Attribute/event | Declaration keyword, name, optional type annotation, optional default use Python annotated-assignment spacing | `attr count: int = 1` |
| Constant | Same spacing as an annotated assignment | `const Caption: str = "Apply"` |
| Alias | Compact qualified target after `:` | `alias content_text: panel.content.text` |
| Pragma | Name immediately after one space; arguments use Python call formatting | `pragma runner("fast", label=worker)` |
| Child definition | Child type immediately followed by `:`; optional identifier immediately followed by a second colon | `Container: content:` |
| Child without identifier | Exactly one trailing colon | `PushButton:` |
| Template instantiation | Arguments use call formatting; optional instance targets occupy the suffix after `:` | `FormControl(Attr, MemberType): control:` |
| Multiple template targets | Comma-space between targets; starred targets stay attached | `Item(1, *items): first, *others:` |
| Inline binding | One space around the binding operator | `text << model.label` |
| Qualified binding | Same operator spacing; dotted LHS remains compact | `panel.content.text = "hello"` |
| Block binding | Operator at end of header line; one indented Python suite below | `clicked ::` followed by a four-space-indented block |
| Block subscription | Same block rule; Python `return` and statements inside use Ruff rules | `main.value <<` followed by an indented suite |
| Declarative function | `func` uses the same parameter and return-type rules as `def`; `async func` remains two words | `func format(value: int, *, upper=False) -> str:` |
| Declarative override | One space around `=>`; parameter list is function-like | `layout_constraints => (current) -> bool:` |
| Inline Enaml body | Retain a legal simple suite and format it with Ruff simple-suite behavior | `template Item(): pass` |

### Representative transformation

Before:

```enaml
enamldef Main( Window ) : main :
    attr title : str="Main"
    alias label : main.label
    Container : content :
        label.text<<model.title
        clicked::
            self.model = model
    func close( event : Event )->None:
        event.accept()
```

After:

```enaml
enamldef Main(Window): main:
    attr title: str = "Main"
    alias label: main.label
    Container: content:
        label.text << model.title
        clicked ::
            self.model = model

    func close(event: Event) -> None:
        event.accept()
```

The blank line before `func` follows the class-like method rule; child and
binding entries otherwise remain visually grouped.

### Wrapping rules for Enaml headers

1. Prefer breaking parenthesized argument and parameter lists.
2. Add a trailing comma when a call or parameter list becomes multiline,
   matching Ruff.
3. A postfix child identifier or template target is not split independently in
   the first version.
4. If a qualified alias target cannot legally be parenthesized, it may remain
   over line width.
5. Long RHS expressions break using ordinary Python expression rules.

Example:

```enaml
LabelPanel(
    model,
    style=style,
): panel:
    pass
```

## 7. Testing strategy

### 7.1 Fixture tests

Add input/output fixture pairs for:

- every Enaml syntax node;
- short and wrapped forms;
- comments before, inside, and after headers;
- trailing commas;
- empty and single-line bodies;
- block subscriptions and notification handlers;
- template specialization and instantiation;
- all binding operators;
- nested Python suites;
- strings, f-strings, comprehensions, type parameters, and match statements
  inside Enaml.

Every fixture asserts:

1. expected output;
2. formatted output parses without diagnostics;
3. `format(format(input)) == format(input)`;
4. the semantic AST is unchanged.

### 7.2 Ruff differential tests

Create `tests/ruff_compat.rs`:

1. Gather all valid Python fixtures under `tests/core/parser/valid/python`.
2. Run:
   - `ruff format` with the pinned version and pinned options;
   - the Enaml formatter on the same text.
3. Require byte-for-byte equality.

Also generate Python-only snippets from the existing parser statement and
expression cases. Ruff mismatches are formatter test failures, not accepted
exceptions.

The pinned Ruff executable is a **test oracle only**. It is not used by the
production formatter or LSP.

### 7.3 Current Ruff 0.17 blocker analysis

At the milestone-4 implementation boundary, the valid Python corpus has 159
fixtures. The formatter is:

- byte-for-byte identical to Ruff 0.17.0 for 105 fixtures;
- parseable and idempotent but different in layout for 51
  fixtures;
- unable to be compared through Ruff's stdin interface for 3 Latin-1 fixtures.

The remaining mismatches are grouped below by root cause rather than by file.

| Count | Blocker | Representative differences |
| --- | --- | --- |
| 21 | Formatted-string and t-string expression formatting | Triple quote selection, conversion and format-spec spacing, multiline replacement fields, adjacent literal folding |
| 13 | Match-pattern structure is too token-oriented | `case(...)` spacing, signed literals, tuple-pattern parentheses, redundant guard parentheses, magic trailing-comma expansion |
| 5 | Compound target-list normalization | For/async-for and del/return target tuple normalization and parentheses |
| 5 | PEP 695 type-parameter adjacency and wrapping | `def f[T]`, `type T[*Ts]`, variadic parameter spacing and long alias wrapping |
| 2 | BOM policy at the Ruff differential boundary | Ruff stdin drops UTF-8 BOMs while the file-safe formatter preserves them |
| 1 | `with` group fitting | Expand magic-trailing-comma items and remove unnecessary grouping without a magic comma |
| 1 | Adjacent string folding and prefix normalization | Merge eligible f-string/plain-string adjacency, remove obsolete `u` prefixes |
| 1 | Dictionary-unpack context spacing | `**k` inside dictionary comprehension |
| 1 | Comment ownership in block/exception contexts | A trailing indented comment after an `except*` clause belongs to the enclosing block; a function type comment belongs to the suite |
| 1 | Structured exception/call wrapping | Fit a short call while preserving comment ownership around `except*` |

The dominant technical blocker is that the initial implementation is a
stateful token printer. It can normalize local whitespace and indentation, but
it cannot:

- measure a structured group and choose flat versus expanded layout;
- rewrite a syntactic sequence, such as adjacent string literals or redundant
  parentheses;
- attach comments independently of the token currently being emitted;
- preserve and inspect tuple, match-pattern, and PEP 695 list structure during
  rendering.

Address these blockers in the following order:

1. Replace the token-state printer with the planned document IR:
   `text`, `line`, `softline`, `group`, `indent`, `line_suffix`, and
   `if_break`. The parser remains the only syntax source.
2. Add structured formatters for sequence-like nodes shared by calls,
   collections, `with`, target lists, match patterns, and type parameters.
   This provides one magic-trailing-comma and line-fitting policy.
3. Build an explicit comment-ownership table before rendering. Type comments
   at suite start and comments after exception clauses must be attached to
   block owners, not to their preceding token.
4. Build a string literal formatter that:
   - chooses quotes and required prefixes for the full literal;
   - recursively formats replacement-field expressions and format specs;
   - folds adjacent compatible literals only after semantic checks.
5. Use distinct CST-aware tuple and parenthesis rules:
   - targets with a single trailing comma become parenthesized tuples;
   - redundant grouping around a pattern may be removed only when the pattern
     node proves it is semantically unnecessary;
   - class and sequence patterns retain the required keyword spacing.
6. Treat BOM and legacy encodings as source-I/O policy:
   - preserve them for file-safe `--write`;
   - retain a configurable Ruff-oracle normalization mode for byte-level
     differential tests.

The three Latin-1 fixtures are not formatter failures. Ruff 0.17.0's stdin
formatter rejects them before formatting, while the Enaml lexer supports their
declared Python source encodings. Differential testing for these files must use
temporary paths or compare after lossless decoding to UTF-8.

### 7.4 CST tooling enablement plan

The formatter should not build formatter-specific syntax queries over raw
`SyntaxKind` values. The next parser/formatter boundary must provide:

1. typed CST nodes and fields;
2. a checked, generated API rather than manually duplicated accessors;
3. structured list and comment iteration;
4. inspection and regression tooling for reviewing parser-shape changes; and
5. a migration path from the current positional token scans.

This work is syntax tooling, not AST lowering. It must preserve every token and
trivia item in the Rowan tree. Semantic AST construction remains in
`crates/enaml-ast`.

#### 7.4.1 Rebase and integration prerequisite

Rebase the formatter branch onto `lsp-milestone-4` before adding the generated
CST API. This is preferable to developing the facade in parallel for four
reasons:

1. The LSP already has the strongest syntax-query test surface. Its
   `syntax.rs`, `queries.rs`, symbol table, completion, hover, signature, and
   selection providers exercise names, fields, parameters, bindings, targets,
   and source ranges much more broadly than the formatter's current tests.
2. The LSP branch already introduced a typed-syntax-facade milestone, but the
   implementation is still an LSP-owned wrapper over positional traversal.
   Moving this facade rather than creating another one avoids a third
   representation.
3. The AST converter and LSP currently duplicate name, parameter, range,
   target, and expression-child discovery. A post-LSP rebase makes it possible
   to migrate all three consumers in one dependency graph.
4. Future LSP formatting can call the formatter crate directly once both live
   on the same workspace and use the same syntax and range types.

The formatter's existing history can remain reviewable during the rebase:
replay the small formatter commits in their current order, resolving the shared
workspace and CI files as integration-only commits.

Expected rebase integration conflicts:

- `Cargo.toml`: retain both `enaml-lsp` and `enaml-formatter`;
- `Cargo.lock`: regenerate once after the workspace resolves;
- `.github/workflows/ci.yml`: retain the LSP, Python, Rust, Ruff, and formatter
  checks;
- `test_requirements.txt`: retain Ruff 0.17.0 and the existing Python/LSP test
  dependencies;
- parser slice coverage: replay the formatter's omitted-slice parser fix on
  top of the LSP parser; and
- formatter plan documentation: retain the LSP architecture links and append
  formatter/CST sections.

The rebase is complete only after:

```console
cargo test --workspace
cargo clippy --workspace --all-targets -- -D warnings
cargo fmt --all --check
cargo test -p enaml-formatter
python -m pytest tests/lsp -q
```

#### 7.4.2 Shared ownership boundaries

The proposed structure should not move all of `enaml-lsp/src/syntax.rs` into a
new crate. Split it according to responsibility.

| Capability | Owner after migration | Rationale |
| --- | --- | --- |
| `SyntaxKind`, Rowan language, typed node wrappers, node unions | `enaml-syntax` | Parser, AST, LSP, and formatter all consume the same concrete syntax |
| Generated `Expr`, `Stmt`, `Pattern`, `Target`, and `Argument` unions | `enaml-syntax` | Replaces AST `is_expression_kind` and LSP/formatter kind lists |
| Named declaration fields, parameter fields, operator/RHS fields, body fields | `enaml-syntax` | These are syntactic facts, not editor or AST policy |
| Delimited separated-list traversal and trailing-comma state | `enaml-syntax` | Shared by all consumers and generated from node fields |
| Trivia indexing, comment position, and syntax-level comment owner | `enaml-syntax` | Formatter, LSP folding/selection, and semantic tokens need the same boundary model |
| Lossless CST dump, typed field dump, and structural diff | `enaml-parser` / `enaml-syntax` | Debugging belongs with parser results and typed traversal |
| Source line index and offset/range conversion core | new small `enaml-source` crate | Avoids duplicated line logic in AST and LSP |
| Python AST conversion and semantic validation | `enaml-ast` | Produces Python-specific AST semantics and locations |
| Enaml/Python symbol classification, scope ownership, resolution | `enaml-lsp` | Editor semantics, dynamic-scope and project-index policy |
| `OwnedSyntaxRecord`, pointers, fingerprints, and Salsa records | `enaml-lsp` | Snapshot identity and caching are LSP-specific |
| Formatter document IR and layout choices | `enaml-formatter` | Layout policy is neither parser nor semantic-analysis policy |
| Source encoding decode/encode | `enaml-lexer` | Existing Python encoding and BOM policy already lives there |

The LSP helpers to migrate into typed CST access are:

- `direct_name`;
- `direct_parameter_names`;
- `child_name`;
- `explicit_child_id`;
- `enaml_name`;
- `attached_enaml_id`;
- `enaml_base_name_ranges`;
- `binding_lhs`;
- `bound_target_names`;
- `storage_kind`; and
- the token/kind checks used for import names and binding operator/RHS ranges.

They should not move as text-scanning functions. Each is replaced by a generated
field accessor on the relevant typed node:

```rust
let declaration = EnamlDef::cast(node)?;
let name = declaration.name()?;
let base = declaration.base()?;
let binding = Binding::cast(node)?;
let target = binding.target()?;
let operator = binding.operator()?;
let rhs = binding.rhs()?;
```

The following LSP concepts stay in `enaml-lsp`:

- `OwnedSyntaxKind`;
- `OwnedSyntaxRecord`;
- `OwnedSyntaxPointer`;
- source fingerprints and generation checks;
- declaration/query records;
- symbol scopes and resolution;
- document/project symbols;
- parent/ancestor requirements; and
- Salsa and protocol integration.

These structures may be built from typed CST nodes, but they represent editor
semantics and must not become dependencies of the AST converter or formatter.

#### 7.4.3 AST converter migration

The AST converter should become a major user of the generated CST API rather
than receiving a separate navigation framework.

Replace:

- its `is_expression_kind` predicate with a generated `Expr::cast`;
- direct function/class name token scans with declaration name accessors;
- `lower_arguments` token-state reconstruction with typed
  `ParamList`/`Param` variants;
- class/call pending `*` and `**` reconstruction with typed argument items;
- match pattern text extraction and reparsing with recursive typed pattern
  nodes;
- f-string debug-prefix and format-spec token scans with typed literal fields;
- target child discovery with typed `Target` and `TargetList`;
- Enaml storage/child/binding token scans with generated Enaml node accessors;
  and
- its private `LineIndex` and trivia-exclusion logic with `enaml-source`.

AST lowering remains responsible for:

- `ast`/`enaml_ast` constructor selection;
- literal decoding and value validation;
- Python `Load`/`Store` context;
- host-version behavior;
- legal-target validation; and
- conversion of concrete syntax into semantic AST nodes.

This split is important: the typed CST is shared, but the AST conversion is
not itself a general syntax facade. The formatter must not depend on PyO3 or
create Python AST values.

#### 7.4.4 Shared source map

Extract a single `enaml-source` line/range primitive from:

- the AST converter's private line index; and
- the LSP branch's `LineIndex`.

The core API should be:

```rust
pub struct SourceMap {
    text: String,
    line_starts: Vec<usize>,
}

impl SourceMap {
    pub fn offset_to_line_column(&self, offset: usize) -> LineColumn;
    pub fn offset_to_utf16_position(&self, offset: usize) -> Utf16Position;
    pub fn range_to_line_byte_columns(
        &self,
        range: TextRange,
    ) -> LineByteRange;
    pub fn range_to_utf16(&self, range: TextRange) -> Utf16Range;
    pub fn semantic_range(&self, node: &SyntaxNode) -> TextRange;
}
```

The Python AST uses UTF-8 byte columns; LSP uses UTF-16 code units. Both views
must be derived from the same line starts and CRLF rules, so Unicode and line
ending behavior cannot drift.

`semantic_range` ignores syntax trivia and should be shared by AST and syntax
debugging. Formatter edits can continue to use raw `TextRange`, while LSP
position conversion remains the UTF-16 adapter.

#### 7.4.5 CST API source of truth

Add a machine-readable syntax specification, for example
`crates/enaml-syntax/syntax_nodes.toml`, plus a small `cargo xtask syntax`
generator.

The specification declares:

```toml
[[nodes]]
name = "WithStmt"
kind = "WithStmt"
fields = [
  { name = "items", node = "WithItem", collection = "separated" },
  { name = "body", node = "Suite", required = true },
]
tokens = [
  { name = "with", kind = "Keyword", text = "with" },
  { name = "open", kind = "LParen", optional = true },
  { name = "close", kind = "RParen", optional = true },
  { name = "colon", kind = "Colon" },
]

[[nodes]]
name = "FormattedStringField"
kind = "FStringField"
fields = [
  { name = "expression", node = "Expr", required = true },
  { name = "debug_equals", token = "Equal", optional = true },
  { name = "conversion", node = "FormatConversion", optional = true },
  { name = "format_spec", node = "FormatSpec", optional = true },
]
tokens = [
  { name = "open", kind = "LBrace" },
  { name = "close", kind = "RBrace" },
]
```

The exact format is less important than these required capabilities:

- node names map one-to-one to `SyntaxKind`;
- fields declare cardinality: optional, required, repeated, or separated
  repeated;
- fields may contain a node enum such as `Expr`, `Stmt`, or `Pattern`;
- tokens are explicit and can be recovered by role, not by child position;
- the generator verifies that every referenced kind exists; and
- `cargo xtask syntax --check` fails CI when generated output is stale.

The generated file, `crates/enaml-syntax/src/generated_nodes.rs`, exposes:

```rust
pub trait AstNode {
    fn cast(node: SyntaxNode) -> Option<Self>
    where
        Self: Sized;

    fn can_cast(kind: SyntaxKind) -> bool;
    fn syntax(&self) -> &SyntaxNode;
}
```

Each typed node then gets:

- `cast`, `can_cast`, and `syntax`;
- typed field accessors;
- typed child iteration;
- required-token accessors;
- an `AstSeparatedList<T>` for comma-separated structures; and
- a union enum for syntax alternatives such as `Expr` and `Pattern`.

Do not expose an accessor whose implementation searches by incidental child
position. If a parser node cannot describe a field unambiguously, the parser
shape must be improved first.

#### 7.4.6 List and field primitives

Add a shared `AstSeparatedList<T>` abstraction:

```rust
impl<T: AstNode> AstSeparatedList<T> {
    pub fn elements(&self) -> impl Iterator<Item = T>;
    pub fn separators(&self) -> impl Iterator<Item = SyntaxToken>;
    pub fn trailing_comma(&self) -> bool;
    pub fn iter_with_separators(&self)
        -> impl Iterator<Item = SeparatedElement<T>>;
}
```

It must support:

- call arguments;
- function and template parameters;
- `with` items;
- tuple and list displays;
- type parameters;
- mapping, class-pattern, and sequence-pattern fields; and
- target and pattern lists.

The list node owns its opening and closing delimiters, comma list, and
trailing-comma state. In particular:

- a magic trailing comma must be observable without scanning backwards;
- comments between an item and comma are retained as trivia attached to the
  list item; and
- parenthesized and unparenthesized forms are distinguishable from typed
  fields.

Add tests for empty lists, singleton lists, singleton tuples, empty trailing
commas, comments, multiline lists, and missing delimiters in invalid syntax.

#### 7.4.7 Parser-shape improvements required by formatter work

Implement these changes in small parser commits. Each commit adds both a CST
snapshot and typed-accessor tests.

##### A. Match patterns

`parse_match_stmt` currently places the entire pattern into a raw `Pattern`
node. The existing specialized kinds (`LiteralPattern`, `ClassPattern`,
`SequencePattern`, `MappingPattern`, `AsPattern`, and `OrPattern`) are not
currently sufficient because the parser does not construct them recursively.

Replace the token loop with recursive pattern parsing:

- `OrPattern`: alternatives plus `Pipe` separators;
- `AsPattern`: pattern, `as`, and capture target;
- `LiteralPattern`: signed and complex literal structure;
- `ValuePattern`: qualified name;
- `CapturePattern` and `WildcardPattern`;
- `GroupPattern`: explicit parentheses;
- `SequencePattern`: opening delimiter, separated pattern list, closing
  delimiter, and trailing comma;
- `MappingPattern`: key/value entries and double-star rest;
- `ClassPattern`: class expression, positional list, and keyword list;
- `KeywordPattern`: name, `=`, and pattern; and
- `PatternList`: shared separated-list wrapper.

Typed access must distinguish:

- a sequence pattern from ordinary grouping;
- an unparenthesized tuple pattern from a parenthesized expression;
- a class pattern's parentheses from a `GroupPattern`;
- the pattern from the `if` guard; and
- a redundant group from a semantically required group.

##### B. Targets and target lists

The parser currently represents several targets by combinations of expression
nodes, `Target`, `TupleExpr`, and unstructured token children.

Add:

- a `TargetList` wrapper wherever more than one target is legal;
- `Target` as a typed union over name, attribute, subscript, list, tuple, and
  star target;
- `StarTarget` with the star token and operand fields;
- explicit list/tuple delimiter fields; and
- an `is_parenthesized` accessor plus `has_trailing_comma`.

Use these nodes in:

- assignments and chained assignments;
- `for` and async `for`;
- comprehensions;
- `with ... as ...`;
- `del`; and
- template targets and starred Enaml template identifiers.

This lets the formatter decide `i,` versus `(i,)` without guessing from the
preceding token text.

##### C. `with` statements

Keep `WithStmt` and `AsyncWithStmt` but add a dedicated `WithItemList`:

- each `WithItem` exposes `context_expr` and optional `target`;
- the list exposes whether the original form was parenthesized;
- the list owns its separators and trailing comma; and
- the formatter can decide whether parentheses are required after measuring
  the complete list.

##### D. Calls and arguments

`CallExpr` currently contains arguments as direct token/expression children.
Add `ArgumentList` and an `Argument` union:

- positional expression;
- keyword name, `=`, and value;
- iterable unpacking `*expr`;
- dictionary unpacking `**expr`;
- generator expression; and
- comma/trailing-comma state.

The same list formatter can then serve calls, base lists, template
instantiations, decorators, and class definitions.

##### E. PEP 695 type parameters

The `TypeParamList` and `TypeParam` nodes exist but must expose:

- the complete bracketed list;
- parameter kind: ordinary, `*Ts`, or `**P`;
- name token;
- optional bound/default node;
- comma/trailing-comma state; and
- attachment to the preceding declaration name.

Generic function, class, and type-alias formatters must all consume the same
typed list API.

##### F. Plain strings, formatted strings, and adjacent literals

Keep the source spelling lossless but add literal structure:

- `StringLiteral` fields for prefix, quote style, delimiter width, and body;
- `StringPrefix` without changing the original token text;
- `StringConcat` with a typed sequence of literal parts;
- replacement field expression;
- debug `=` marker;
- conversion `!` marker and conversion character;
- format-spec node with literal segments and nested replacement fields; and
- the complete opening and closing delimiter.

This requires lexer/parser coordination: the formatter needs the lexical
prefix and quote boundaries, but no semantic string evaluation belongs in the
lexer.

String folding is permitted only when:

- the resulting prefix semantics are unchanged;
- quote escaping cannot change the value;
- bytes strings are not merged with text strings;
- raw/f-string/t-string constraints remain valid; and
- comments or suppressed regions do not cross the fold.

##### G. Suites and comment ownership

Keep comments as Rowan trivia, but add a `TriviaMap` built by the syntax crate:

```rust
pub struct Comment {
    pub token: SyntaxToken,
    pub owner: CommentOwner,
    pub position: CommentPosition,
}

pub enum CommentPosition {
    Leading,
    Trailing,
    Dangling,
}
```

Ownership is resolved using typed suite and clause boundaries:

- suite-leading comments and type comments;
- comments after a clause header but before its body;
- trailing comments on headers and simple statements;
- comments after `except*` and before the next outer statement;
- comments inside empty delimiters and lists; and
- `fmt: off`, `fmt: on`, and `fmt: skip` directives.

The formatter must not infer ownership merely from the immediately previous
token.

#### 7.4.8 CST inspection tools

Add `crates/enaml-parser/src/bin/enaml-cst.rs` and retain `validate_rule` for
grammar debugging.

Initial commands:

```console
cargo run -p enaml-parser --bin enaml-cst -- path/to/source.py
cargo run -p enaml-parser --bin enaml-cst -- path/to/source.enaml --typed
cargo run -p enaml-parser --bin enaml-cst -- path.py --kind Pattern --ranges
cargo run -p enaml-parser --bin enaml-cst -- path.py --comments
cargo run -p enaml-parser --bin enaml-cst -- before.py after.py --diff
```

Supported output:

- indented lossless dump;
- JSON dump for scripts;
- byte and line/column ranges;
- typed field/value report;
- recognized comment owners;
- parser diagnostics; and
- structural diff that normalizes trivia and whitespace.

`--typed` is the primary review mode: it prints field names and values rather
than only `SyntaxKind`s. A formatter rule is not ready for review until the
corresponding `--typed` output makes every decision input obvious.

#### 7.4.9 CST generation and invariant tests

Add these checks:

1. `cargo xtask syntax`
   - validates the specification;
   - regenerates typed wrappers; and
   - updates no unrelated files.

2. `cargo xtask syntax --check`
   - fails if generated code is stale.

3. `cargo test -p enaml-syntax`
   - verifies every generated wrapper casts only its declared kinds;
   - verifies required fields on valid fixtures;
   - verifies optional fields are absent where expected; and
   - verifies typed traversal is lossless.

4. `cargo test -p enaml-parser`
   - adds one focused CST snapshot for every shape in the syntax work queue;
   - reparses every valid fixture; and
   - checks parser text reconstruction.

5. `cargo test -p enaml-formatter`
   - requires formatter rules to consume typed node APIs;
   - retains corpus idempotence and Ruff differential checks; and
   - reports the first structural field mismatch, not only a text diff.

For a new parser node, the review checklist is:

- all fields are named;
- delimiters and separators have stable accessors;
- comments remain lossless;
- typed access does not reinterpret source text;
- invalid recovery still terminates and preserves text; and
- the formatter can make its rule without a raw-child-position scan.

#### 7.4.10 Shared consumer migration workflow

Once the tooling exists, implement one node family at a time:

1. Choose a Ruff mismatch family and minimize it to one fixture.
2. Inspect it:

   ```console
   cargo run -p enaml-parser --bin enaml-cst -- sample.py --typed --ranges
   ```

3. If a required field is absent or ambiguous, add the parser node first.
4. Update `syntax_nodes.toml` and regenerate:

   ```console
   cargo xtask syntax
   cargo xtask syntax --check
   ```

5. Add:
   - one typed-accessor unit test;
   - one CST snapshot; and
   - one Ruff differential fixture.

6. Migrate the corresponding LSP extractor and AST-lowering traversal before
   the formatter where that node is already consumed by them. The LSP's broad
   provider tests and the AST's semantic tests then act as compatibility gates
   for the shared accessor.
7. Implement the formatter rule against generated accessors:

   ```rust
   let params = function.type_parameters()?;
   let list = params.parameters();
   format_separated_list(list, "[]");
   ```

   Formatter code must not contain code such as:

   ```rust
   children().nth(2).unwrap()
   ```

8. Run:

   ```console
   cargo test -p enaml-parser
   cargo test -p enaml-syntax
   cargo test -p enaml-formatter --test corpus
   cargo test -p enaml-formatter --test ruff_compat
   ```

9. Use the corpus report to identify which fixture count moved from mismatch
   to exact, then commit the parser shape and formatter rule separately when
   practical.

#### 7.4.11 Delivery order

1. **Rebase on the LSP branch**
   - replay formatter commits on `lsp-milestone-4`;
   - resolve workspace, CI, and lockfile integration;
   - run LSP and formatter suites together.

2. **Extract shared source indexing**
   - create `enaml-source`;
   - migrate AST and LSP line/range conversion;
   - retain Python-byte and LSP-UTF-16 adapters.

3. **Typed CST foundation**
   - syntax specification;
   - generated wrappers;
   - generated expression/statement/pattern unions;
   - `AstSeparatedList`;
   - inspector;
   - CI generation check.

4. **Migrate the LSP syntax facade first**
   - replace `enaml-lsp/src/syntax.rs` scanners with generated accessors;
   - keep owned records and pointer identity in LSP;
   - add checks that no production LSP module reintroduces duplicate direct-name
     or child-token scanners.

5. **Migrate AST conversion second**
   - replace expression-kind and direct token traversal;
   - migrate targets, arguments, Enaml declarations, strings, and patterns;
   - retain strict semantic lowering tests.

6. **Comment and suite ownership**
   - `TriviaMap`;
   - type comments;
   - dangling comments;
   - `except*` comment boundaries.

7. **Structured lists**
   - arguments, with items, targets, and type parameters;
   - fixes the `with`, target, and PEP 695 mismatch families.

8. **Recursive patterns**
   - build all existing pattern node kinds;
   - fixes spacing and parentheses first, then long-list wrapping.

9. **String literal structure**
   - prefix/quote/body fields;
   - formatted-string replacement fields and format specs;
   - adjacent literal folding.

10. **Document IR cutover**
   - migrate the formatter from token-state output to `group`/`line` documents;
   - use the now-typed list and comment APIs to select flat or expanded output.

The document IR and CST tooling are interdependent, but they should remain
separate crates/modules. The CST APIs describe syntax; the document IR decides
layout. This prevents parser additions from embedding Ruff policy.

The same rule applies to the LSP and AST: generated syntax access is shared,
while semantic meaning and output representation remain local to each
consumer. A consumer-specific type must not be moved to `enaml-syntax` merely
because two consumers need similar data.

### 7.5 Semantic preservation

For Python-only sources:

- parse before and after;
- compare `ast.dump(..., include_attributes=False)`.

For Enaml:

- lower both documents through `crates/enaml-ast`;
- normalize line and column attributes;
- compare the resulting Python and Enaml AST structure.

Comments and formatter suppression regions receive separate preservation checks
because they are not represented in the semantic AST.

### 7.6 Corpus tests

Run the formatter over:

- `tests/core/parser/valid/python`;
- `tests/core/parser/valid/enaml`;
- `examples`;
- packaged `.enaml` files in `enaml`.

For every valid file assert:

- no formatter error;
- output parses;
- a second pass is identical;
- the semantic AST is unchanged.

Do not bulk-reformat the repository in the formatter feature PR; large corpus
churn should be reviewed separately.

## 8. `cargo-fuzz`-inspired testing

Add a conventional fuzz workspace under the formatter crate.

### Fuzz targets

1. **`format_arbitrary_utf8`**
   - accepts arbitrary UTF-8;
   - asserts no panic;
   - verifies error paths do not return formatted output for invalid syntax.

2. **`format_valid_enaml`**
   - accepts only parser-valid input;
   - verifies parse-after-format, idempotence, and semantic preservation.

3. **`format_python`**
   - fuzzes Python-only source;
   - verifies Enaml formatter output is equivalent to the pinned Ruff output;
   - initially constrains itself to syntactically valid generated samples.

4. **`comments_and_ranges`**
   - mutates comments, blank lines, CRLF/LF, Unicode identifiers, and formatting
     directives;
   - verifies no comment loss or duplication.

### Seed corpus

Start from:

- all parser-valid Python and Enaml fixtures;
- all Enaml examples;
- Enaml rule-table fixtures;
- the Python/Ruff mismatch corpus accumulated during development.

Use a small word and token dictionary for Enaml-specific keywords and
operators:

```text
enamldef template attr event const alias pragma func async
<< >> := :: =>
```

### Fuzz regression policy

- A minimized crash or invariant failure becomes a normal fixture test.
- Nightly CI runs each target for a fixed short duration.
- Pull-request CI runs deterministic seed-corpus replay.
- Sanitized fuzzing runs on Linux; the ordinary test suite continues to run on
  all CI platforms.

The core formatter never depends on `cargo-fuzz`; only the fuzz package does.

## 9. CLI

Provide a standalone `enaml-format` binary:

```text
enaml-format [paths...]
enaml-format --check [paths...]
enaml-format --diff [paths...]
enaml-format --write [paths...]
enaml-format --stdin-filename view.enaml
```

Behavior:

- files are formatted recursively only when explicitly requested;
- `-` reads stdin;
- the default stdout behavior does not modify files;
- `--check` uses a nonzero exit code when formatting is needed;
- syntax and decoding errors name the file and original parser location;
- invalid documents are never partially overwritten.

Configuration is deliberately postponed until output parity is stable.
Initially, CLI options mirror only the formatter options used in Ruff parity
tests.

## 10. LSP and editor integration

After the library and CLI are stable:

1. Implement full-document `textDocument/formatting` in
   `crates/enaml-lsp/src/protocol.rs`.
2. Advertise `documentFormattingProvider`.
3. Return a full-document `TextEdit` only when formatting succeeds.
4. Do not advertise range or on-type formatting initially.
5. Add an executable LSP transcript test.
6. Update the VS Code feature table in `tools/vscode/README.md`.

Formatting should use the same `FormatOptions` in the CLI and LSP. There must
not be editor-specific formatting rules.

## 11. Delivery milestones

### Milestone 1: formatter skeleton and Python parity

- Add the new workspace crate.
- Implement Rowan traversal and the pretty-printer.
- Handle invalid input.
- Implement ordinary Python expressions and statements.
- Add Ruff parity tests on the valid Python fixture corpus.

**Gate:** 100% byte-for-byte Python parity for the pinned Ruff baseline.

### Milestone 2: Enaml rule implementation

- Add typed CST accessors for all Enaml constructs.
- Implement the rule table exactly as specified above.
- Add comment ownership and formatting suppression.
- Add golden Enaml fixtures.

**Gate:** all parser-valid Enaml corpus files format idempotently and retain
semantic ASTs.

### Milestone 3: fuzz and robustness

- Add `cargo-fuzz` targets and the seed corpus.
- Add a nightly short fuzz run.
- Test encoding, newline, Unicode, and malformed-input behavior.
- Establish reproducible regression fixtures for every discovered crash.

**Gate:** no invariant failures in the seed corpus or minimum fuzz time budget.

### Milestone 4: standalone CLI

- Add file, stdin, check, diff, and write modes.
- Add stable diagnostics and exit codes.
- Add CLI integration tests on all platforms.

**Gate:** `--check` and `--write` are safe against invalid syntax and I/O
failures.

### Milestone 5: LSP and VS Code

- Add full-document formatting.
- Add protocol and extension-host tests.
- Update documentation and release notes.

Range formatting and on-type formatting remain explicitly out of scope until
full-document formatting is stable.

## 12. Acceptance criteria

The formatter is complete when:

- standard Python output matches the pinned Ruff formatter byte-for-byte;
- every valid Enaml corpus file reparses after formatting;
- semantic ASTs before and after formatting are equivalent;
- formatting is idempotent;
- comments and suppression directives are preserved;
- Enaml-specific output follows the rule table without undocumented exceptions;
- the CLI does not overwrite invalid or partially decoded files;
- fuzz replay and a bounded fuzz run pass in CI;
- full-document LSP formatting uses the same library and options as the CLI.
