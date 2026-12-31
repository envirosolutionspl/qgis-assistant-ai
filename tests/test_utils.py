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

    @pytest.mark.parametrize("key", ["appkey", "sid", "pass", "auth"])
    def test_more_secret_names(self, key):
        assert "abc123" not in utils.sanitize_source(
            "url=https://x.pl/wms?%s=abc123" % key)

    def test_encoded_url_secret(self):
        out = utils.sanitize_source(
            "type=xyz&url=https://x.pl/%7Bz%7D?apikey%3Dabc123%26b%3D1&zmax=9")
        assert "abc123" not in out
        assert "b%3D1" in out and "zmax=9" in out


class TestDescribeSource:
    """Opis źródła dla AI: bez ścieżek i bez wartości z filtra."""

    @pytest.mark.parametrize("provider,source,kept", [
        ("ogr", "C:/Klient X/a.gpkg|layername=a|subset=\"p\" = '900101'",
         "a.gpkg|layername=a"),
        ("ogr", "\\\\serwer\\Klient X\\a.shp", "a.shp"),
        ("ogr", "/vsizip/C:/Klient X/a.zip/b.shp", "b.shp"),
        ("ogr", "../Klient X/a.shp", "a.shp"),
        ("gdal", "GPKG:C:/Klient X/a.gpkg:dem", "GPKG:a.gpkg:dem"),
        ("gdal", 'NETCDF:"/home/Klient X/a.nc":t', 'NETCDF:"a.nc":t'),
        ("gdal", "/home/Klient X/a.tif", "a.tif"),
        ("mdal", 'Ugrid:"C:/Klient X/a.nc":m', 'Ugrid:"a.nc":m'),
        ("wms", "type=mbtiles&url=file:///C:/Klient%20X/m.mbtiles",
         "type=mbtiles&url=m.mbtiles"),
        ("vectortile", "type=xyz&url=file%3A%2F%2F%2FC%3A%2FKlient%20X%2Fm.x",
         "type=xyz&url=m.x"),
        ("spatialite", "dbname='C:/Klient X/a.sqlite' table=\"t\" (g) "
         "sql=p='900101'", "dbname='a.sqlite' table=\"t\" (g)"),
        ("delimitedtext", "file:///C:/Klient%20X/a.csv?type=csv&"
         "subset=%22p%22%20%3D%20900101&xField=x",
         "a.csv?type=csv&&xField=x"),
        ("postgres", "dbname='gis' table=\"(SELECT * FROM t WHERE "
         "\\\"p\\\"='900101')\" (g) sql=p='900101'",
         "dbname='gis' table=\"(SELECT …)\" (g)"),
        ("virtual", "?layer=ogr:C%3A%2FKlient%20X%2Fa.gpkg:k:&"
         "query=select * from k where p='900101'", ""),
        ("ogr", "https://x.pl/dane/a.geojson",
         "https://x.pl/dane/a.geojson"),
        ("WFS", "url='https://x.pl/wfs' typename='a' sql=SELECT * FROM a "
         "WHERE p='900101'", "url='https://x.pl/wfs' typename='a'"),
        ("wms", "layers=a&url=https://x.pl/wms/b&styles=",
         "layers=a&url=https://x.pl/wms/b&styles="),
        ("memory", "Point?crs=EPSG:2180&field=p:string",
         "Point?crs=EPSG:2180&field=p:string"),
    ])
    def test_sources(self, provider, source, kept):
        assert utils.describe_source(source, provider) == kept


@pytest.mark.parametrize("expression,masked", [
    ("\"pesel\" = '90010112345'", "\"pesel\" = '***'"),
    ("pow_2024 > 12.5 AND \"id\" IN (1, 2)",
     "pow_2024 > *** AND \"id\" IN (***, ***)"),
    ("nazwa ILIKE 'O''Neil%' OR x=-3e5", "nazwa ILIKE '***' OR x=-***"),
    ('"id" = "Kowalski"', '"id" = "***"'),
    ("a = 'ucięty tekst", "a = '***'"),
    ("a = $$Kowalski$$ -- Nowak", "a = '***' ***"),
    ("", ""),
])
def test_mask_values(expression, masked):
    assert utils.mask_values(expression, ["pesel", "ID"]) == masked


@pytest.mark.parametrize("text,short", [
    ("Nie wczytano C:\\Users\\Jan K\\a.shp: błąd", "Nie wczytano a.shp: błąd"),
    ("Brak pliku '/home/jan/dane/a.shp'", "Brak pliku 'a.shp'"),
    ("\\\\serwer\\dane\\a.shp", "a.shp"),
    ("Serwer https://x.pl/wms/a: 10 m/s, EPSG:2180, 1 / 2",
     "Serwer https://x.pl/wms/a: 10 m/s, EPSG:2180, 1 / 2"),
])
def test_shorten_paths(text, short):
    assert utils.shorten_paths(text) == short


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
