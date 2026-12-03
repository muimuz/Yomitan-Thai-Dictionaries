import pytest
from src.yomitan_tool.cli import build_parser

def test_cli_parser_subcommands():
    parser = build_parser()
    subparsers = [action.dest for action in parser._actions if action.dest == "subcommand"]
    assert len(subparsers) == 1

    # Test sync arguments
    args = parser.parse_args(["sync", "dojg"])
    assert args.subcommand == "sync"
    assert args.dict_name == "dojg"

    # Test status arguments
    args = parser.parse_args(["status", "dojg"])
    assert args.subcommand == "status"
    assert args.dict_name == "dojg"

    # Test export-batch arguments
    args = parser.parse_args(["export-batch", "dojg", "--size", "25", "--out", "batch.json"])
    assert args.subcommand == "export-batch"
    assert args.dict_name == "dojg"
    assert args.size == 25
    assert args.out == "batch.json"

    # Test import-batch arguments
    args = parser.parse_args(["import-batch", "dojg", "--in", "batch_trans.json"])
    assert args.subcommand == "import-batch"
    assert args.dict_name == "dojg"
    assert args.input_file == "batch_trans.json"

    # Test pack arguments
    args = parser.parse_args(["pack", "dojg", "--out", "dojg_th.zip"])
    assert args.subcommand == "pack"
    assert args.dict_name == "dojg"
    assert args.out == "dojg_th.zip"
