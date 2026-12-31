# -*- coding: utf-8 -*-
"""Testy modułu utils: JSON z odpowiedzi, sekrety, referencje, Markdown."""
import json

import pytest

from gis_assistant_ai import utils


class TestExtractJson:
    """Wyciąganie obiektu JSON z odpowiedzi modelu."""

    def test_plain(self):
        assert utils.extract_json(
            '{"type": "answer", "text": "ok"}')["type"] == "answer"

    def test_code_fence_and_prose(self):
        text = ('Oto plan:\n```json\n{"type": "plan", "steps": []}\n```\n'
                'Powodzenia!')
        assert utils.extract_json(text)["type"] == "plan"

    def test_braces_inside_strings(self):
        obj = utils.extract_json(
            'prefix {"text": "a } b { c", "n": 1} suffix')
        assert obj == {"text": "a } b { c", "n": 1}

    def test_empty_raises(self):
        with pytest.raises(ValueError):
            utils.extract_json("   ")

    def test_garbage_raises(self):
        with pytest.raises(ValueError):
            utils.extract_json("to nie jest JSON")


class TestSanitizeSource:
    """Usuwanie haseł, tokenów i ścieżek ze źródeł warstw."""

    def test_password_and_user(self):
        src = ("dbname='gis' host=10.0.0.5 user='jan' "
               "password='Tajne123' "  # pragma: allowlist secret
               "sslmode=disable")
        out = utils.sanitize_source(src, "postgres")
        assert "Tajne123" not in out and "jan" not in out

    def test_userinfo_in_url(self):
        out = utils.sanitize_source(
            "url=https://jan:haslo@example.com/wms"  # pragma: allowlist secret
            "?token=abc123&layers=x",
            "wms")
        assert ("haslo" not in out and "abc123" not in out
                and "layers=x" in out)

    def test_authcfg(self):
        assert "a1b2c3d" not in utils.sanitize_source(
            "url=https://x.pl/wfs authcfg=a1b2c3d", "WFS")

    def test_local_path_shortened(self):
        out = utils.sanitize_source(
            "C:/Users/jan/Projekty/tajny/dzialki.gpkg|layername=dzialki",
            "ogr")
        assert "Users" not in out and out.startswith("dzialki.gpkg")


def test_redact_key():
    assert utils.redact_key("Błąd: klucz sk-ant-XYZ odrzucony",
                            "sk-ant-XYZ") == "Błąd: klucz *** odrzucony"
    assert utils.redact_key("bez klucza", "") == "bez klucza"


class TestRefs:
    """Referencje {{sN}} / {{sN.KLUCZ}} między krokami."""

    lookup = staticmethod(
        lambda sid, key: {"s1": {"OUTPUT": "layer_1"}}[sid][key or "OUTPUT"])

    def test_whole_value(self):
        assert utils.resolve_refs("{{s1}}", self.lookup) == "layer_1"

    def test_nested_and_inline(self):
        out = utils.resolve_refs({"INPUT": "{{ s1.OUTPUT }}",
                                  "X": ["id={{s1}}"]}, self.lookup)
        assert out == {"INPUT": "layer_1", "X": ["id=layer_1"]}

    def test_find_refs(self):
        assert utils.find_refs({"a": "{{s1}}",
                                "b": ["{{s2.OUTPUT}}", 5]}) == {"s1", "s2"}


class TestSafety:
    """Dozwolone adresy i ryzykowne konstrukcje kodu Python."""

    @pytest.mark.parametrize("url", ["https://plugins.qgis.org/plugins/x/",
                                     "http://example.com/a?b=1"])
    def test_web_urls_allowed(self, url):
        assert utils.is_web_url(url)

    @pytest.mark.parametrize("url", [
        "file:///C:/Windows/system32/calc.exe", "ms-settings:",
        "smb://srv/share", "javascript:alert(1)", "", None,
        "https:// spacja"])
    def test_other_schemes_blocked(self, url):
        assert not utils.is_web_url(url)

    def test_python_risks(self):
        code = ("import os\nos.system('dir')\nopen('x.txt','w').write('a')\n"
                "import requests")
        risks = utils.python_risks(code)
        assert ("system operacyjny (os)" in risks
                and "odczyt/zapis plików (open)" in risks)
        assert "połączenia sieciowe" in risks

    def test_python_safe_code(self):
        code = ("layer = get_layer(results['s1']['OUTPUT'])\n"
                "layer.setOpacity(0.5)\nlayer.triggerRepaint()")
        assert utils.python_risks(code) == []


def test_plugin_slug():
    assert utils.plugin_slug_from_url(
        "https://plugins.qgis.org/plugins/uldk_gugik/") == "uldk_gugik"


def test_public_fields():
    step = {"id": "s1", "action": "note", "_status": "done", "_error": "x"}
    assert utils.public_fields(step) == {"id": "s1", "action": "note"}
    assert "_status" in step  # oryginał bez zmian


def test_extract_json_skips_invalid_object():
    assert utils.extract_json('{"a": nie} a potem {"b": 2}') == {"b": 2}


def test_extract_json_does_not_return_nested_object():
    with pytest.raises(ValueError):
        utils.extract_json('{"steps": [{"id": "s1"}, {"id": "s')
    with pytest.raises(ValueError):
        utils.extract_json('{"steps": [{"id": "s1"},]}')
    # nawiasy w zwykłym tekście przed odpowiedzią nie przeszkadzają
    assert utils.extract_json('Oto {plan: {"type": "plan"}') == {
        "type": "plan"}
    assert utils.extract_json('{{"type": "plan"}}') == {"type": "plan"}


def test_extract_json_finds_answer_among_other_text():
    answer = {"type": "answer", "text": "Wpisz:\n```\n{\"a\": 1}\n```"}
    text = json.dumps(answer)
    for wrapped in (text, "Oto odpowiedź:\n" + text + "\nPowodzenia!",
                    "```json\n" + text + "\n```",
                    'Przykład: {"a": 1}\n' + text,
                    'Przykład: {"a": 1 \n' + text):
        assert utils.extract_json(wrapped) == answer, wrapped


def test_md_links_restored():
    html = utils.md_to_html("Zobacz [mapę](https://geoportal.gov.pl) i "
                            "https://example.com/x")
    assert ("<a href='https://geoportal.gov.pl'" in html
            and ">mapę</a>" in html)
    assert "<a href='https://example.com/x'" in html and "\x00" not in html
