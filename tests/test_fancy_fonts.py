from dedlin.flash import title_screen


def test_title_screen(capsys) -> None:
    title_screen(user_is_blind=False)
    captured = capsys.readouterr()
    art = captured.out.removeprefix("\033[H\033[J").strip("\n").splitlines()
    assert len(art) >= 4


def test_title_screen_blind(capsys) -> None:
    title_screen(user_is_blind=True)
    captured = capsys.readouterr()
    assert captured.out == ""
