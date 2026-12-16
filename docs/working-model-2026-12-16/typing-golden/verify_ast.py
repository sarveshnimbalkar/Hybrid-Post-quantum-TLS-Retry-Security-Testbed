"""Check runtime AST equivalence after erasing typing metadata."""
import ast
from pathlib import Path

class Strip(ast.NodeTransformer):
    def visit_ImportFrom(self, node):
        return None if node.module == 'typing' else node
    def visit_FunctionDef(self, node):
        self.generic_visit(node)
        node.returns = None
        for arg in node.args.posonlyargs + node.args.args + node.args.kwonlyargs:
            arg.annotation = None
        return node
    def visit_AnnAssign(self, node):
        if node.value is None:
            return None
        return ast.Assign(targets=[node.target], value=node.value)

root = Path(__file__).resolve().parents[3]
before = Path(__file__).with_name('check_golden.before.py')
a = Strip().visit(ast.parse(before.read_text()))
b = Strip().visit(ast.parse((root / 'scripts/check_golden.py').read_text()))
assert ast.dump(a, include_attributes=False) == ast.dump(b, include_attributes=False)
print('Annotation-stripped runtime AST identical')
