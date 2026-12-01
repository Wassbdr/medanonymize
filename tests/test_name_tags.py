import re

import pytest

from medanonymize.cli import main
from medanonymize.errors import MedAnonymizeError
from medanonymize.name_tags import NameTags
from medanonymize.pipeline import anonymize_text, count_phi, find_all_phi


def test_batch_first_appearance_and_cross_file_consistency(pdf_factory, tmp_path, monkeypatch):
    key_file = tmp_path / "key"
    monkeypatch.setenv("MEDANONYMIZE_KEY_FILE", str(key_file))
    source = tmp_path / "input"
    source.mkdir()
    prefix = "COMPTE RENDU DE CONSULTATION\nMotif de consultation : suivi clinique.\n"
    pdf_factory(prefix + "Patient : Lucie Faucon. Dr Paul Morel a téléphoné.\n", name="a.pdf").rename(source / "a.pdf")
    pdf_factory(prefix + "Dr P. Morel a écrit. Mme FAUCON est revenue. faucon se plaint peu.\n",
                name="b.pdf").rename(source / "b.pdf")

    output = tmp_path / "output"
    assert main([str(source), "--full", "--mode", "rules", "-o", str(output)]) == 0
    texts = [(output / f"doc_{i:04}.txt").read_text(encoding="utf-8") for i in (1, 2)]
    assert re.findall(r"<NOM_\d+>", texts[0]) == ["<NOM_1>", "<NOM_2>"]
    assert re.findall(r"<NOM_\d+>", texts[1]) == ["<NOM_2>", "<NOM_1>", "<NOM_1>"]
    key = key_file.read_bytes()
    assert len(key) == 32
    for path in output.iterdir():
        content = path.read_bytes()
        assert key not in content and key.hex().encode() not in content
    assert all("FAUCON" not in text.upper() and "MOREL" not in text.upper() for text in texts)


def test_alias_before_full_name_and_distinct_full_names_with_shared_surname(monkeypatch, tmp_path):
    monkeypatch.setenv("MEDANONYMIZE_KEY_FILE", str(tmp_path / "key"))
    names = NameTags()
    older = "Dr P. Morel a écrit. Morel répond."
    assert list(names.replacements(older, find_all_phi(older)).values()) == ["<NOM_1>", "<NOM_1>"]
    newer = "Dr Paul Morel a écrit. Dr Lucas Morel a répondu."
    assert list(names.replacements(newer, find_all_phi(newer)).values()) == ["<NOM_1>", "<NOM_2>"]
    ambiguous = "Dr Morel a écrit."
    assert list(names.replacements(ambiguous, find_all_phi(ambiguous)).values()) == ["<NOM_3>"]


def test_plain_and_no_names_do_not_need_valid_key(tmp_path, monkeypatch):
    invalid = tmp_path / "key"
    invalid.write_bytes(b"invalid")
    monkeypatch.setenv("MEDANONYMIZE_KEY_FILE", str(invalid))
    assert anonymize_text("", require_model=False) == ""
    assert anonymize_text("Motif : toux.", require_model=False) == "Motif : toux."
    text = "|Nom|Faucon|Prénom|Lucie|"
    assert anonymize_text(text, require_model=False, tags="plain") == "|Nom|<NOM>|Prénom|<NOM>|"
    with pytest.raises(MedAnonymizeError, match="clé locale"):
        anonymize_text(text, require_model=False)


def test_count_numbered_and_plain_tags():
    assert count_phi("<NOM_23> <PRENOM_23> <NOM_23> <NOM> <DATE> <DATE_1>") == (
        5, {"<DATE>": 1, "<NOM>": 1, "<NOM_23>": 2, "<PRENOM_23>": 1},
    )
