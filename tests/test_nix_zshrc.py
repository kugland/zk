"""nix/zshrc.nix, the zshrc the Nix modules generate."""

import re

from harness.sandbox import REPO

PLUGINS = ("aliases", "prompt", "sanetty", "zle", "history", "completion", "gitstatus", "windowtitle")


def test_nix_zshrc_puts_every_plugin_with_functions_on_fpath():
    # Antidote adds each plugin dir to fpath, but the Nix zshrc lists them by hand,
    # so a plugin that starts autoloading a function must be added there too.
    text = (REPO / "nix/zshrc.nix").read_text()
    block = re.search(r"fpath\+=\((.*?)\)", text, re.S).group(1)
    on_fpath = set(re.findall(r"/share/zsh/plugins/zk/(\w+)", block))
    with_functions = {
        p for p in PLUGINS
        if any(f.is_file() and not f.name.endswith(".zsh") for f in (REPO / p).iterdir())
    }
    assert with_functions - on_fpath == set()
