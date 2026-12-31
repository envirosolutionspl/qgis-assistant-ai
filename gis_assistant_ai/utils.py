# -*- coding: utf-8 -*-
"""Funkcje pomocnicze niezależne od QGIS (łatwe do testowania)."""
import html
import json
import os
import re
from urllib.parse import unquote

from .i18n import N_, tr


# ---------------------------------------------------- JSON z odpowiedzi modelu

# Typy odpowiedzi modelu (pole „type” głównego obiektu)
ANSWER_TYPES = {"plan", "tool", "answer", "clarify", "plan_revision"}


def extract_json(text):
    """Wyciągnij z tekstu modelu obiekt JSON z odpowiedzią.

    Sprawdza kolejno: cały tekst, blok ```json``` i obiekty w tekście.
    Pierwszeństwo ma obiekt ze znanym „type”; zgłasza ValueError, gdy
    obiektu nie ma.
    """
    if not text or not text.strip():
        raise ValueError(tr("Model zwrócił pustą odpowiedź."))
    t = text.strip()
    try:
        obj = json.loads(t)
        if isinstance(obj, dict):
            return obj
    except ValueError:
        pass
    fence = re.search(r"```(?:json)?\s*(.*?)```", t, re.S | re.I)
    first = None
    for cand in ([fence.group(1), t] if fence else [t]):
        for obj in _json_objects(cand):
            if _is_answer(obj):
                return obj
            first = first or obj
    if first:
        return first
    raise ValueError(tr("Nie udało się odczytać odpowiedzi modelu jako "
                        "JSON."))


def _is_answer(obj):
    return str(obj.get("type", "")).strip().lower() in ANSWER_TYPES


def _json_objects(t):
    """Zwracaj kolejne pełne obiekty JSON z tekstu (bez zagnieżdżonych).

    Wnętrze uciętego lub błędnego obiektu nie jest odpowiedzią (np. jeden
    krok zamiast całego planu). Za niedomkniętym „{” liczy się więc tylko
    obiekt ze znanym „type”.
    """
    start, inside_cut = t.find("{"), False
    while start != -1:
        end = _object_end(t, start)
        # „{"” zaczyna obiekt JSON, sam „{” może być zwykłym tekstem
        is_json = re.match(r'\{\s*"', t[start:start + 50]) is not None
        obj = None
        if end:
            try:
                obj = json.loads(t[start:end])
            except ValueError:
                pass
        if obj and (not inside_cut or _is_answer(obj)):
            yield obj
        inside_cut = inside_cut or (is_json and not end)
        start = t.find("{", end if end and (obj or is_json) else start + 1)


def _object_end(t, start):
    """Zwróć pozycję za „}” zamykającym „{” z pozycji start (0 – brak)."""
    depth, in_str, esc = 0, False, False
    for i in range(start, len(t)):
        ch = t[i]
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
        elif ch == '"':
            in_str = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return i + 1
    return 0


# ----------------------------------------------------------- usuwanie sekretów

_SECRET = (r"(?:password|passwd|pwd|pass|user|username|login|token|"
           r"access_token|refresh_token|api[_-]?key|app[_-]?key|"
           r"access[_-]?key|subscription[_-]?key|"
           r"key|secret|client_secret|signature|sig|"
           r"auth|authorization|authcfg|sessionid|session|sid|ticket)")
LOCAL_PROVIDERS = {"ogr", "gdal", "spatialite", "delimitedtext", "mdal",
                   "pdal", "virtual"}


def sanitize_source(src, provider=""):
    """Usuń hasła, tokeny, loginy i pełne ścieżki dyskowe ze źródła warstwy.

    Wynik trafia do kontekstu wysyłanego do modelu AI – nie może zawierać
    sekretów. Jest skracany do 300 znaków.
    """
    if not src:
        return ""
    s = str(src)
    # user:haslo@host w adresach URL
    s = re.sub(r"(?i)\b([a-z][a-z0-9+.\-]*://)[^/\s@'\"]*@", r"\1***@", s)
    # klucz='wartość' / klucz="wartość"
    s = re.sub(r"(?i)\b(%s)\s*=\s*'[^']*'" % _SECRET, r"\1='***'", s)
    s = re.sub(r'(?i)\b(%s)\s*=\s*"[^"]*"' % _SECRET, r'\1="***"', s)
    # klucz=wartość (bez cudzysłowów) w query stringach i łańcuchach połączeń
    s = re.sub(r"(?i)(^|[?&;\s|,])(%s)=(?!['\"]|\*\*\*)[^&;\s|,]*" % _SECRET,
               r"\1\2=***", s)
    # klucz%3Dwartość – adres zakodowany w URI warstwy WMS lub XYZ
    s = re.sub(r"(?i)(%%3F|%%26|[?&])(%s)%%3D(?:(?!%%26)[^&\s'\"|])*"
               % _SECRET, r"\1\2%3D***", s)
    if (provider or "").lower() in LOCAL_PROVIDERS:
        s = _strip_local_path(s)
    return s[:300]


_PATH_START = r"(?:/vsi\w+/+)*(?:[a-z]:[\\/]|\\\\|/)"
# ścieżka w cudzysłowie: dbname='C:/…', NETCDF:"C:/…"
_QUOTED_PATH = re.compile(
    r"(?P<q>['\"])(?P<path>(?:file:)?%s(?:\\.|(?!(?P=q)).)*)(?P=q)"
    % _PATH_START, re.I | re.S)
# file:///C:/… oraz path=/home/…, także zakodowane (file%3A%2F%2F…)
_PARAM_PATH = re.compile(
    r"(?P<key>^|[=\s])"
    r"(?P<path>(?:file(?::|%%3A)|%s|%%2F|[a-z]%%3A(?:%%2F|%%5C))"
    r"[^?&|'\"]*)" % _PATH_START, re.I)
# parametry, w których źródło powtarza filtr warstwy
_FILTER_PARTS = (
    r"\|subset=.*$",                       # ogr: zawsze na końcu
    r"\ssql=.*$",                          # bazy danych i WFS: na końcu
    r"(?<=[?&])(?:subset|filter|cql_filter)=[^&]*",
    r"(?<=[?&])(?:subset|filter|cql_filter)%3D(?:(?!%26)[^&])*",
    r"(?<=%3F|%26)(?:subset|filter|cql_filter)%3D(?:(?!%26)[^&])*",
    r"\bfilter='(?:\\.|[^'])*'",
)


def describe_source(src, provider=""):
    """Zwróć opis źródła warstwy dla modelu AI.

    Bez sekretów (sanitize_source), pełnych ścieżek i filtra – filtr
    zawiera wartości atrybutów, a jego opis jest w polu „filter”.
    """
    s = str(src or "")
    if (provider or "").lower() == "virtual":
        return ""   # ścieżki innych warstw i zapytanie SQL
    for part in _FILTER_PARTS:
        s = re.sub("(?is)" + part, "", s)
    # zapytanie zamiast tabeli: table="(SELECT …)"
    s = re.sub(r'(?is)\btable="\((?:\\.|[^"\\])*"', 'table="(SELECT …)"', s)
    s = _QUOTED_PATH.sub(
        lambda m: m["q"] + _base_name(m["path"]) + m["q"], s)
    s = _PARAM_PATH.sub(lambda m: m["key"] + _base_name(m["path"]), s)
    if (provider or "").lower() in LOCAL_PROVIDERS:
        # „GPKG:C:/dane/a.gpkg:tabela”, ścieżki względne
        head = re.match(r"(?s)((?:[a-zA-Z]\w+:)*)([^|?]*)(.*)", s)
        if "://" not in s and "dbname=" not in s:
            s = head[1] + _base_name(head[2]) + head[3]
    return sanitize_source(s, provider)


def _base_name(path):
    path = unquote(path).replace("\\", "/")
    return path.rstrip("/").rsplit("/", 1)[-1]


def shorten_paths(text):
    """Zwróć tekst (np. komunikat błędu) z nazwami plików bez folderów."""
    return re.sub(r"(?i)(?<![\w/:.])(?:file:/*)?(?:[a-z]:[\\/]|\\\\|/(?=\w))"
                  r"(?:[^\n\"'<>|:*?]*[\\/])?", "", str(text or ""))


def mask_values(expression, fields=()):
    """Zastąp wartości w filtrze warstwy znakami „***”.

    Zostają nazwy pól i operatory: "pesel" = '***'. Tekst w cudzysłowie
    jest polem tylko wtedy, gdy warstwa ma takie pole.
    """
    names = {str(f).lower() for f in fields}

    def hide(m):
        text = m.group(0)
        if text[0] == '"':
            return text if text[1:-1].lower() in names else '"***"'
        return "'***'" if text[0] in "'$" else "***"

    return re.sub(r"""(?s)'(?:''|[^'])*(?:'|$)|"(?:""|[^"])*(?:"|$)"""
                  r"""|\$(\w*)\$.*?\$\1\$|--[^\n]*|/\*.*?\*/"""
                  r"""|(?<![\w.])\.?\d[\w.]*""", hide, str(expression or ""))


def _strip_local_path(s):
    m = re.match(r"^(?P<prefix>file://)?"
                 r"(?P<path>(?:/?[A-Za-z]:)?[\\/][^|?]*)(?P<rest>.*)$",
                 s, re.S)
    if not m:
        return s
    path = m.group("path").replace("\\", "/")
    return os.path.basename(path.rstrip("/")) + m.group("rest")


def redact_key(text, secret):
    """Zwróć tekst z kluczem zastąpionym przez „***” (komunikaty, logi)."""
    if secret and text:
        return str(text).replace(secret, "***")
    return text


# ---------------------------------------------------- referencje {{s1.OUTPUT}}

REF_RE = re.compile(r"\{\{\s*([A-Za-z0-9_\-]+)(?:\.([A-Za-z0-9_]+))?\s*\}\}")


def resolve_refs(value, lookup):
    """Podmień {{id}} / {{id.KLUCZ}} na wyniki wcześniejszych kroków.

    Jeżeli cały napis jest referencją, zwracana jest wartość (dowolnego
    typu), w przeciwnym razie referencje są wstawiane jako tekst. Słowniki
    i listy są przetwarzane rekurencyjnie; lookup(id, klucz) dostarcza
    wartość.
    """
    if isinstance(value, dict):
        return {k: resolve_refs(v, lookup) for k, v in value.items()}
    if isinstance(value, list):
        return [resolve_refs(v, lookup) for v in value]
    if isinstance(value, str):
        m = REF_RE.fullmatch(value.strip())
        if m:
            return lookup(m.group(1), m.group(2))
        return REF_RE.sub(lambda mm: str(lookup(mm.group(1), mm.group(2))),
                          value)
    return value


def find_refs(value):
    """Zwróć zbiór id kroków, do których odwołuje się wartość ({{id…}})."""
    found = set()
    if isinstance(value, dict):
        for v in value.values():
            found |= find_refs(v)
    elif isinstance(value, list):
        for v in value:
            found |= find_refs(v)
    elif isinstance(value, str):
        found |= {m.group(1) for m in REF_RE.finditer(value)}
    return found


# ------------------------------------------------------- mini markdown -> HTML

def esc(text):
    """Zwróć tekst bezpieczny w HTML (także w atrybutach); None → ""."""
    return html.escape(str(text if text is not None else ""), quote=True)


_URL_RE = re.compile(r"(https?://[^\s<>\"')]+)")


def md_to_html(text, link_color="#4c6e4f", code_bg="#eef3ee"):
    """Zamień prosty Markdown na HTML.

    Obsługuje akapity, listy, **pogrubienie**, `kod` i linki; reszta tekstu
    jest escapowana.
    """
    if not text:
        return ""
    out, in_list = [], False
    for raw in str(text).splitlines():
        line = raw.rstrip()
        bullet = re.match(r"^\s*(?:[-*•]|\d+[.)])\s+(.*)$", line)
        if bullet:
            if not in_list:
                out.append("<ul style='margin-top:2px;margin-bottom:2px;'>")
                in_list = True
            out.append("<li>%s</li>"
                       % _inline(bullet.group(1), link_color, code_bg))
            continue
        if in_list:
            out.append("</ul>")
            in_list = False
        if not line.strip():
            out.append("<div style='height:6px'></div>")
        else:
            out.append("<div>%s</div>" % _inline(line, link_color, code_bg))
    if in_list:
        out.append("</ul>")
    return "\n".join(out)


def _inline(s, link_color, code_bg):
    links = {}

    def keep_md_link(m):
        key = "\x00%d\x00" % len(links)
        links[key] = "<a href='%s' style='color:%s'>%s</a>" % (
            esc(m.group(2)), link_color, esc(m.group(1)))
        return key

    s = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", keep_md_link, s)

    def keep_url(m):
        key = "\x00%d\x00" % len(links)
        links[key] = "<a href='%s' style='color:%s'>%s</a>" % (
            esc(m.group(1)), link_color, esc(m.group(1)))
        return key

    s = _URL_RE.sub(keep_url, s)
    s = esc(s)
    s = re.sub(r"`([^`]+)`",
               r"<code style='background:%s;"
               r"font-family:Consolas,monospace;'>\1</code>" % code_bg, s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", s)
    for key, val in links.items():
        s = s.replace(key, val)   # esc() nie zmienia znaczników „\x00n\x00”
    return s


def plugin_slug_from_url(url):
    """Zwróć nazwę wtyczki z adresu plugins.qgis.org/plugins/… albo ""."""
    m = re.search(r"plugins\.qgis\.org/plugins/([^/?#]+)", url or "")
    return m.group(1) if m else ""


def short_json(obj, limit=600):
    """Zwróć JSON obiektu (albo str) skrócony do limit znaków z „…”."""
    try:
        s = json.dumps(obj, ensure_ascii=False)
    except (TypeError, ValueError):
        s = str(obj)
    return s if len(s) <= limit else s[:limit] + "…"


def public_fields(step):
    """Zwróć pola kroku bez wewnętrznych (``_status``, ``_error``…).

    Wynik trafia do promptu i do MCP.
    """
    return {k: v for k, v in step.items() if not k.startswith("_")}


# Konstrukcje kodu Python o skutkach poza projektem QGIS (pliki, procesy,
# sieć, sekrety).
_PY_RISKS = [
    (r"\bimport\s+os\b|\bfrom\s+os\b"
     r"|\bos\.(system|remove|unlink|rmdir|popen|environ|walk|listdir)",
     N_("system operacyjny (os)")),
    (r"\bsubprocess\b|\bpty\b|\bctypes\b", N_("uruchamianie programów")),
    (r"\bshutil\b|\brmtree\b|\bpathlib\b", N_("operacje na plikach")),
    (r"(?<![\w.])open\s*\(", N_("odczyt/zapis plików (open)")),
    (r"\bsocket\b|\burllib\b|\brequests\b|\bhttp\.client\b|\bftplib\b"
     r"|\bsmtplib\b|QNetwork", N_("połączenia sieciowe")),
    (r"\beval\s*\(|\bexec\s*\(|\bcompile\s*\(|__import__|\bimportlib\b",
     N_("dynamiczne wykonanie kodu")),
    (r"QgsAuthManager|authManager\s*\(|\bauthcfg\b|QgsSettings|QSettings",
     N_("uwierzytelnianie i ustawienia QGIS")),
    (r"\bsys\.modules\b|__builtins__|__subclasses__|__globals__",
     N_("introspekcja interpretera")),
    (r"\.deleteLater\s*\(|removeMapLayer|\.clear\s*\(\s*\)|deleteFeatures"
     r"|truncate", N_("usuwanie danych")),
]


def python_risks(code):
    """Zwróć kategorie ryzykownych konstrukcji znalezionych w kodzie.

    To proste wyszukiwanie wzorców (_PY_RISKS), bez analizy składni.
    """
    found = []
    for pattern, label in _PY_RISKS:
        if re.search(pattern, code or "") and label not in found:
            found.append(label)
    return found


def is_web_url(url):
    """Sprawdź, czy adres to http(s).

    Inne schematy (file:, smb:, ms-settings: …) mogą uruchamiać programy.
    """
    return bool(re.match(r"(?i)^https?://[^\s/$.?#][^\s]*$",
                         str(url or "").strip()))
