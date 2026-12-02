"""File classification and syntax adapters for the repository index."""

from dataclasses import dataclass
from functools import cache
from pathlib import Path

import tree_sitter_javascript
import tree_sitter_python
import tree_sitter_typescript
from tree_sitter import Language, Node, Parser


@dataclass(frozen=True)
class Symbol:
    name: str
    qualified_name: str
    kind: str
    signature: str
    start_line: int
    end_line: int
    documentation: str | None
    parent: str | None = None
    start_byte: int = 0
    end_byte: int = 0


@dataclass(frozen=True)
class Import:
    module: str
    scope: str | None
    start_line: int
    end_line: int
    statement: str


@dataclass(frozen=True)
class LanguageAdapter:
    language: Language
    kinds: dict[str, str]
    import_nodes: dict[str, str]

    def extract(self, source: str):
        return (item for item in self.extract_metadata(source) if isinstance(item, Symbol))

    def extract_metadata(self, source: str):
        root = Parser(self.language).parse(source.encode("utf-8")).root_node
        stack = [(root, (), None)]
        while stack:
            node, scope, parent_kind = stack.pop()
            if node.type in self.import_nodes:
                field = self.import_nodes[node.type]
                targets = node.children_by_field_name(field)
                if node.type == "future_import_statement":
                    targets = [child for child in node.children if child.type == "__future__"]
                for target in targets:
                    if target.type == "aliased_import":
                        target = target.child_by_field_name("name")
                    if target is not None and not target.is_missing:
                        yield Import(
                            node_text(target).strip("'\""),
                            ".".join(scope) or None,
                            node.start_point.row + 1,
                            node.end_point.row + (node.end_point.column > 0),
                            node_text(node.parent if node.type == "import_require_clause" else node),
                        )
            kind = self.kinds.get(node.type)
            definition = node
            if kind == "javascript_binding":
                definition = node.child_by_field_name("value")
                kind = {
                    "arrow_function": "function",
                    "function_expression": "function",
                    "generator_function": "function",
                    "class": "class",
                }.get(definition.type) if definition is not None else None
            name_node = node.child_by_field_name("name") if kind else None
            if node.type == "variable_declarator" and name_node is not None and name_node.type != "identifier":
                name_node = None
            if name_node is not None and not name_node.is_missing:
                name = node_text(name_node)
                parent = ".".join(scope) or None
                scope = (*scope, name)
                if kind == "function" and parent_kind == "class":
                    kind = "method"
                body = definition.child_by_field_name("body")
                if body is None:
                    signature = node_text(node)
                else:
                    signature = node.text[: body.start_byte - node.start_byte].decode("utf-8")
                boundary = node
                if node.type == "variable_declarator" and node.parent.type in {"lexical_declaration", "variable_declaration"}:
                    if sum(child.type == "variable_declarator" for child in node.parent.named_children) == 1:
                        boundary = node.parent
                if boundary.parent is not None and boundary.parent.type in {"decorated_definition", "export_statement"}:
                    boundary = boundary.parent
                yield Symbol(
                    name, ".".join(scope), kind, signature.strip(),
                    node.start_point.row + 1,
                    node.end_point.row + (node.end_point.column > 0),
                    documentation(
                        node.parent if node.type == "variable_declarator" else node, body,
                    ), parent, boundary.start_byte, boundary.end_byte,
                )
                parent_kind = kind
            stack.extend((child, scope, parent_kind) for child in reversed(node.named_children))


def node_text(node: Node) -> str:
    return node.text.decode("utf-8")


def documentation(node: Node, body: Node | None) -> str | None:
    if body is not None and body.type == "block":
        first = next((child for child in body.named_children if child.type != "comment"), None)
        if first is not None and first.type == "expression_statement":
            expression = first.named_child(0)
            if expression is not None and expression.type in {"string", "concatenated_string"}:
                return node_text(expression)
    if node.parent is not None and node.parent.type == "export_statement":
        node = node.parent
    previous = node.prev_named_sibling
    if previous is not None and previous.type == "comment":
        text = node_text(previous)
        if text.startswith("/**") and node.start_point.row <= previous.end_point.row + 1:
            return text
    return None


@cache
def adapter(language: str | None, suffix: str) -> LanguageAdapter | None:
    if language == "python":
        return LanguageAdapter(Language(tree_sitter_python.language()), {
            "function_definition": "function", "class_definition": "class",
        }, {"import_statement": "name", "import_from_statement": "module_name",
            "future_import_statement": "module_name"})
    if language == "javascript":
        return LanguageAdapter(Language(tree_sitter_javascript.language()), {
            "function_declaration": "function", "generator_function_declaration": "function",
            "class_declaration": "class", "method_definition": "method",
            "variable_declarator": "javascript_binding",
        }, {"import_statement": "source", "export_statement": "source"})
    if language == "typescript":
        grammar = (
            tree_sitter_typescript.language_tsx if suffix == ".tsx"
            else tree_sitter_typescript.language_typescript
        )
        return LanguageAdapter(Language(grammar()), {
            "function_declaration": "function", "generator_function_declaration": "function",
            "function_signature": "function", "class_declaration": "class",
            "abstract_class_declaration": "class", "method_definition": "method",
            "method_signature": "method", "abstract_method_signature": "method",
            "interface_declaration": "interface", "enum_declaration": "enum",
            "type_alias_declaration": "type",
        }, {"import_statement": "source", "import_require_clause": "source"})
    return None


LANGUAGES = {
    ".py": "python", ".pyi": "python", ".ts": "typescript", ".tsx": "typescript",
    ".mts": "typescript", ".cts": "typescript", ".js": "javascript",
    ".jsx": "javascript", ".mjs": "javascript", ".cjs": "javascript",
    ".java": "java", ".go": "go", ".rs": "rust", ".rb": "ruby",
    ".c": "c", ".h": "c", ".cpp": "cpp", ".cs": "csharp", ".php": "php",
    ".swift": "swift", ".kt": "kotlin", ".sh": "shell", ".sql": "sql",
    ".html": "html", ".css": "css",
}


def classify(path: Path) -> tuple[str, str | None]:
    suffix = path.suffix.lower()
    language = LANGUAGES.get(suffix)
    if language:
        return "source", language
    if suffix in {".json", ".toml", ".yaml", ".yml", ".ini", ".cfg"}:
        return "config", None
    if suffix in {".md", ".rst", ".txt"} or path.name.lower() in {"readme", "license"}:
        return "docs", None
    return "other", None
