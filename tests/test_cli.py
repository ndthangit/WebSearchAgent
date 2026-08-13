from unittest.mock import patch

from websearchagent import cli


def test_prompt_option_runs_once() -> None:
    with patch("websearchagent.cli._run_once", return_value=0) as run_once:
        result = cli.main(
            ["run", "--prompt", "hello agent", "--session", "terminal-session", "--plain"]
        )

    assert result == 0
    run_once.assert_called_once_with("hello agent", "terminal-session", plain=True)


def test_run_without_prompt_keeps_interactive_mode() -> None:
    with patch("websearchagent.cli.sys.stdin.isatty", return_value=True), patch(
        "websearchagent.cli.Prompt.ask", return_value="/exit"
    ):
        assert cli.main(["run"]) == 0


def test_command_is_required() -> None:
    try:
        cli.main([])
    except SystemExit as exc:
        assert exc.code == 2
    else:
        raise AssertionError("CLI must reject calls without the run command")
