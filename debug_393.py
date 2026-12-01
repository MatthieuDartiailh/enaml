from textwrap import dedent
from enaml.core.parser import parse
from enaml.core import enaml_ast

source = dedent("""
    from enaml.widgets.api import Window, Container
    
    enamldef Main(Window):
        Container:
            value = 42
""")

module = parse(source)
enamldef = next(node for node in module.body if isinstance(node, enaml_ast.EnamlDef))
container = next(item for item in enamldef.body if isinstance(item, enaml_ast.ChildDef))

print(f"Container body type: {type(container.body)}")
print(f"Container body length: {len(container.body)}")
print(f"Container body[0] type: {type(container.body[0]).__name__}")

# The body should be a list with one Binding
# If it went through the second branch (child_def_simple_item), it would be wrapped in [a]
# If it went through the first branch (NEWLINE INDENT ...), the list would come directly from _loop1_14
