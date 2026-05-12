from nettop_dashboard.main import build_parser


def test_parser_defaults():
    parser = build_parser()
    args = parser.parse_args([])
    assert args.interval == 1.0
