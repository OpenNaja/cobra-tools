import ast
import shutil
from io import StringIO
from pathlib import Path

from codegen.Compound import Compound
from codegen.XmlParser import XmlParser

from .conftest import find_element_in_parser
from .test_xml_parser import config  # noqa: F401

XML_DIR = Path(__file__).parent / "xml1"

STRUCT_XML = """
    <struct name="StructWithConditionalDefaults" inherit="MemStruct">
        <field name="branch_selector" type="uint" />
        <field name="value" type="float">
            <default value="1.5" cond="branch_selector #EQ# 0" />
            <default value="2.5" cond="branch_selector #EQ# 1" />
        </field>
    </struct>
</fileformat>
"""


def test_write_filtered_attributes_with_multiple_conditional_defaults(tmp_path, config):
    """Multiple conditional defaults must generate valid if/elif/else Python."""
    work_dir = tmp_path / "xml1"
    shutil.copytree(XML_DIR, work_dir)
    xml_path = work_dir / "source" / "formats" / "test1" / "test1.xml"
    xml_path.write_text(xml_path.read_text().replace("</fileformat>", STRUCT_XML))

    parser = XmlParser("test1", config)
    parser.load_xml(str(xml_path))
    struct_elem = find_element_in_parser(parser, "StructWithConditionalDefaults")
    assert struct_elem is not None

    compound = Compound(parser, struct_elem, config)
    output = StringIO()
    condition = ""
    for union in compound.field_unions:
        condition = union.write_filtered_attributes(output, condition, target_variable="instance")

    source = output.getvalue()
    # The generated body must be syntactically valid Python.
    ast.parse("def _get_filtered_attribute_list(cls, instance, include_abstract=True):\n" + source)

    lines = [line.strip() for line in source.splitlines() if line.strip()]
    defaults = [line for line in lines if "yield 'value'" in line]
    assert len(defaults) == 3
    conditional_lines = [line for line in lines if line.startswith(("if ", "elif ", "else:"))]
    # First branch is "if", following conditional defaults are "elif", else is last.
    assert conditional_lines[0].startswith("if ")
    assert sum(line.startswith("elif ") for line in conditional_lines) == 1
    assert conditional_lines[-1] == "else:"
