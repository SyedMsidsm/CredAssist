import pytest

from credassist.settings import load_settings

FILE = "ADAPTION_MODEL=from-file\nADAPTION_BACKUP_MODEL=\nSEARCH_CUTOFF=0.3\n"


def test_env_file_wins_and_blank_lines_do_not(tmp_path):
    env_file = tmp_path / ".env"
    env_file.write_text(FILE, encoding="utf-8")
    environ = {"ADAPTION_API_KEY": "k", "ADAPTION_MODEL": "from-pc", "ADAPTION_BACKUP_MODEL": "other"}
    settings = load_settings(env_file=env_file, environ=environ)
    assert (settings.api_key, settings.models, settings.cutoff) == ("k", ("from-file", "other"), 0.3)


def test_a_given_model_is_used_alone(tmp_path):
    environ = {"ADAPTION_API_KEY": "k", "SEARCH_CUTOFF": "0.2", "ADAPTION_BACKUP_MODEL": "b"}
    assert load_settings("m", env_file=tmp_path / "none", environ=environ).models == ("m",)


def test_missing_values_are_named(tmp_path):
    with pytest.raises(RuntimeError, match="ADAPTION_API_KEY, ADAPTION_MODEL, SEARCH_CUTOFF"):
        load_settings(env_file=tmp_path / "none", environ={})
