# -*- coding: utf-8 -*-
"""Testy w działającym QGIS (bez okna): moduły, kontekst, executor, panel."""
import importlib
import pkgutil

import pytest

pytest.importorskip("qgis.core")

from qgis.core import (  # noqa: E402
    QgsFeature, QgsGeometry, QgsPointXY, QgsProject, QgsVectorLayer)
from qgis.gui import QgsMapCanvas, QgsMessageBar  # noqa: E402
from qgis.PyQt.QtCore import QEventLoop, QTimer  # noqa: E402
from qgis.PyQt import sip  # noqa: E402
from qgis.PyQt.QtWidgets import QMainWindow, QToolBar  # noqa: E402

import gis_assistant_ai  # noqa: E402


class FakeIface:
    """Najmniejszy zestaw metod QgisInterface używanych przez wtyczkę."""

    def __init__(self):
        self.window = QMainWindow()
        self.canvas = QgsMapCanvas(self.window)
        self.bar = QgsMessageBar(self.window)
        self.active = None
        self.menu_actions = []
        self.docks = []

    def mainWindow(self):  # noqa: N802
        return self.window

    def mapCanvas(self):  # noqa: N802
        return self.canvas

    def messageBar(self):  # noqa: N802
        return self.bar

    def activeLayer(self):  # noqa: N802
        return self.active

    def setActiveLayer(self, layer):  # noqa: N802
        self.active = layer

    def addToolBar(self, name):  # noqa: N802
        return self.window.addToolBar(name)

    def addPluginToMenu(self, menu, action):  # noqa: N802
        self.menu_actions.append(action)

    def removePluginMenu(self, menu, action):  # noqa: N802
        self.menu_actions.remove(action)

    def registerMainWindowAction(self, action, shortcut):  # noqa: N802
        return True

    def unregisterMainWindowAction(self, action):  # noqa: N802
        return True

    def addDockWidget(self, area, dock):  # noqa: N802
        self.docks.append(dock)

    def removeDockWidget(self, dock):  # noqa: N802
        self.docks.remove(dock)


@pytest.fixture
def iface(qgis_app):
    fake = FakeIface()
    yield fake
    QgsProject.instance().clear()
    # okno z kanwą usuwamy od razu, a nie przy wyjściu z Pythona (po QGIS)
    sip.delete(fake.window)


def _points_layer(name="szkoly", n=3):
    layer = QgsVectorLayer("Point?crs=EPSG:2180&field=nazwa:string",
                           name, "memory")
    feats = []
    for i in range(n):
        f = QgsFeature(layer.fields())
        f.setGeometry(QgsGeometry.fromPointXY(
            QgsPointXY(640000 + 500 * i, 480000)))
        f["nazwa"] = "Szkoła %d" % i
        feats.append(f)
    layer.dataProvider().addFeatures(feats)
    layer.updateExtents()
    QgsProject.instance().addMapLayer(layer)
    return layer


def _wait(signal, timeout_ms=60000):
    """Czeka na sygnał w pętli zdarzeń; zwraca jego argumenty."""
    got = []
    loop = QEventLoop()
    signal.connect(lambda *a: (got.append(a), loop.quit()))
    QTimer.singleShot(timeout_ms, loop.quit)
    loop.exec()
    assert got, "sygnał nie przyszedł w %d ms" % timeout_ms
    return got[0]


def test_all_modules_import(qgis_app):
    names = [m.name for m in pkgutil.walk_packages(
        gis_assistant_ai.__path__, "gis_assistant_ai.")]
    assert "gis_assistant_ai.ui.dock" in names
    for name in names:
        importlib.import_module(name)


def test_context_describes_layers_without_paths(iface):
    from gis_assistant_ai.context_builder import build_context, context_json
    from gis_assistant_ai.settings import Settings
    layer = _points_layer()
    iface.active = layer
    ctx = build_context(iface, Settings())
    assert ctx["active_layer"] == "szkoly"
    # warstwy na końcu (ucinane jako pierwsze)
    assert list(ctx)[-1] == "layers"
    info = ctx["layers"][0]
    assert info["name"] == "szkoly"
    assert "native" in ctx["processing_providers"]
    assert "Szkoła" not in context_json(ctx)  # bez wartości atrybutów


def test_executor_runs_buffer_plan(iface):
    from gis_assistant_ai import plan_model
    from gis_assistant_ai.executor import PlanExecutor
    layer = _points_layer()
    plan = plan_model.validate(plan_model.normalize({
        "type": "plan", "title": "Bufor", "steps": [
            {"id": "s1", "action": "processing", "title": "Bufor 100 m",
             "algorithm": "native:buffer",
             "params": {"INPUT": layer.id(), "DISTANCE": 100,
                        "OUTPUT": "TEMPORARY_OUTPUT"}},
            {"id": "s2", "action": "note", "title": "Koniec"}]}))
    ex = PlanExecutor(iface)
    ex.start(plan)
    (ok,) = _wait(ex.finished)
    assert ok, [s.get("_error") for s in ex.steps]
    out = QgsProject.instance().mapLayer(ex.results["s1"]["OUTPUT"])
    assert out.featureCount() == 3
    summary = ex.done_summary()
    layer_summary = summary[0]["output_layer"]
    assert layer_summary["feature_count"] == 3
    assert len(layer_summary["extent"]) == 4


def test_executor_stops_on_empty_result(iface):
    from gis_assistant_ai import plan_model
    from gis_assistant_ai.executor import PlanExecutor
    layer = _points_layer()
    plan = plan_model.validate(plan_model.normalize({
        "type": "plan", "title": "Filtr", "steps": [
            {"id": "s1", "action": "processing", "title": "Wybór",
             "algorithm": "native:extractbyexpression",
             "params": {"INPUT": layer.id(), "EXPRESSION": "1 = 0",
                        "OUTPUT": "TEMPORARY_OUTPUT"}}]}))
    ex = PlanExecutor(iface)
    ex.start(plan)
    idx, message = _wait(ex.stepWarning)
    assert idx == 0 and message
    ex.abort()


def _run_buffer(iface, restrict, input_ref, output):
    """Wykonaj bufor; zwraca (czy się udało, komunikat błędu)."""
    from gis_assistant_ai import plan_model
    from gis_assistant_ai.executor import PlanExecutor
    plan = plan_model.validate(plan_model.normalize({
        "type": "plan", "title": "Bufor", "steps": [
            {"id": "s1", "action": "processing", "title": "Bufor",
             "algorithm": "native:buffer",
             "params": {"INPUT": input_ref, "DISTANCE": 10,
                        "OUTPUT": output}}]}))
    ex = PlanExecutor(iface, restrict_files=restrict)
    failed = []
    ex.stepFailed.connect(lambda i, msg: (failed.append(msg), ex.abort()))
    ex.start(plan)
    (ok,) = _wait(ex.finished)
    return ok, failed[0] if failed else ""


def test_restricted_executor_writes_only_temporary_layers(iface, tmp_path):
    layer = _points_layer()
    target = str(tmp_path / "bufor.gpkg")
    ok, msg = _run_buffer(iface, True, layer.id(), target)
    assert not ok and "OUTPUT" in msg
    assert not (tmp_path / "bufor.gpkg").exists()
    ok, _ = _run_buffer(iface, True, layer.id(), "TEMPORARY_OUTPUT")
    assert ok
    # panel wtyczki (plan oglądany przed WYKONAJ) może zapisać plik
    ok, msg = _run_buffer(iface, False, layer.id(), target)
    assert ok, msg
    assert (tmp_path / "bufor.gpkg").exists()


def test_restricted_executor_reads_only_project_layers(iface, tmp_path):
    from qgis.core import QgsVectorFileWriter
    layer = _points_layer()
    path = str(tmp_path / "dysk.gpkg")
    opts = QgsVectorFileWriter.SaveVectorOptions()
    opts.driverName = "GPKG"
    QgsVectorFileWriter.writeAsVectorFormatV3(
        layer, path, QgsProject.instance().transformContext(), opts)
    ok, msg = _run_buffer(iface, True, path, "TEMPORARY_OUTPUT")
    assert not ok and "INPUT" in msg
    ok, _ = _run_buffer(iface, True, "szkoly", "TEMPORARY_OUTPUT")
    assert ok


def test_restricted_executor_does_not_load_files(iface, tmp_path):
    from qgis.core import QgsVectorFileWriter
    from gis_assistant_ai import plan_model
    from gis_assistant_ai.executor import PlanExecutor
    layer = _points_layer()
    path = str(tmp_path / "dysk.gpkg")
    opts = QgsVectorFileWriter.SaveVectorOptions()
    opts.driverName = "GPKG"
    QgsVectorFileWriter.writeAsVectorFormatV3(
        layer, path, QgsProject.instance().transformContext(), opts)

    def plan():
        return plan_model.normalize({
            "type": "plan", "title": "Plik", "steps": [
                {"id": "s1", "action": "load_layer", "title": "Wczytaj",
                 "provider": "ogr", "uri": path, "name": "z dysku"}]})

    # MCP: krok kończy się błędem, nikt nie jest pytany o zgodę
    ex = PlanExecutor(iface, restrict_files=True)
    asked = []
    ex.confirmLoad.connect(lambda i, label: asked.append(label))
    ex.start(plan())
    idx, msg = _wait(ex.stepFailed)
    assert idx == 0 and "MCP" in msg and not asked
    assert not QgsProject.instance().mapLayersByName("z dysku")
    ex.abort()
    # panel wtyczki: pytanie o zgodę (okno QGIS)
    ex = PlanExecutor(iface)
    ex.start(plan())
    idx, label = _wait(ex.confirmLoad)
    assert path in label
    ex.abort()


def test_filter_values_need_consent(iface, tmp_path):
    from qgis.core import QgsVectorFileWriter
    from gis_assistant_ai.context_builder import layer_info
    folder = tmp_path / "Klient Kowalski"
    folder.mkdir()
    path = str(folder / "dane.gpkg")
    opts = QgsVectorFileWriter.SaveVectorOptions()
    opts.driverName = "GPKG"
    QgsVectorFileWriter.writeAsVectorFormatV3(
        _points_layer(), path, QgsProject.instance().transformContext(), opts)
    layer = QgsVectorLayer(path, "dane", "ogr")
    field = layer.fields()[layer.fields().count() - 1].name()
    assert layer.setSubsetString("\"%s\" <> 'tajne'" % field)
    text = str(layer_info(layer))
    assert "tajne" not in text and "Kowalski" not in text
    assert "dane.gpkg" in text and field in layer_info(layer)["filter"]
    # po włączeniu zgody filtr jest wysyłany w całości, ścieżka nadal nie
    text = str(layer_info(layer, with_samples=True))
    assert "tajne" in text and "Kowalski" not in text


class FakeSettings:
    """Ustawienia w słowniku – zamiast profilu QGIS."""

    def __init__(self, data=None):
        self.data = dict(data or {})

    def value(self, key, default=None, type_=None):
        return self.data.get(key, default)

    def set_value(self, key, value):
        self.data[key] = value

    def remove(self, key):
        self.data.pop(key, None)


def test_mcp_token_kept_only_as_digest(iface):
    from gis_assistant_ai import mcp_protocol as proto
    from gis_assistant_ai.mcp_server import McpServer
    # token jawnym tekstem z wersji 0.8 – zamieniany na skrót
    settings = FakeSettings({"mcp/token": "stary-token"})
    server = McpServer(iface, settings)
    assert server.token_digest() == proto.token_digest("stary-token")
    assert "mcp/token" not in settings.data
    assert "stary-token" not in settings.data.values()
    # w tej sesji konfiguracja nadal używa tego samego tokenu
    assert server.token() == "stary-token"
    assert proto.authorized({"authorization": "Bearer stary-token"},
                            server.token_digest())
    # nowa sesja QGIS: skrót wystarcza do sprawdzania żądań, a konfiguracja
    # wymaga nowego tokenu
    later = McpServer(iface, settings)
    assert proto.authorized({"x-token": "stary-token"}, later.token_digest())
    fresh = later.token()
    assert fresh != "stary-token"
    assert settings.data["mcp/token_sha256"] == proto.token_digest(fresh)
    assert fresh not in settings.data.values()


def test_mcp_server_retries_when_port_is_busy(iface):
    from qgis.PyQt.QtNetwork import QHostAddress, QTcpServer
    from gis_assistant_ai.mcp_server import McpServer
    local = QHostAddress(QHostAddress.SpecialAddress.LocalHost)
    blocker = QTcpServer()
    assert blocker.listen(local, 0)
    port = blocker.serverPort()
    server = McpServer(iface, FakeSettings({}))
    try:
        assert not server.start(port)
        assert server._retry_timer.isActive()
        blocker.close()
        server._retry()
        assert server.running and server.port == port
        assert not server._retry_timer.isActive()
        # zatrzymanie w trakcie oczekiwania odwołuje ponowną próbę
        server.stop()
        assert blocker.listen(local, port)
        assert not server.start(port)
        server.stop()
        assert not server._retry_timer.isActive()
    finally:
        server.stop()
        blocker.close()


def test_dock_builds_and_cleans_up(iface):
    from gis_assistant_ai.ui.dock import GISAssistantAIDock
    dock = GISAssistantAIDock(iface, iface.window)
    assert not dock.exec_btn.isEnabled()
    dock._new_conversation()
    dock.cleanup()
    dock.deleteLater()


def test_stop_button_cancels_ai_request(iface, monkeypatch):
    from gis_assistant_ai.ui.dock import GISAssistantAIDock
    dock = GISAssistantAIDock(iface, iface.window)
    aborted = []
    monkeypatch.setattr(dock, "_config_or_prompt", lambda: {})
    monkeypatch.setattr(dock.client, "request", lambda *args: None)
    monkeypatch.setattr(dock.client, "abort", lambda: aborted.append(1))
    try:
        assert not dock.stop_btn.isEnabled()
        dock.prompt.setPlainText("Zrób bufor")
        dock._submit()
        assert dock.stop_btn.isEnabled() and not dock.ask_btn.isEnabled()
        dock.stop_btn.click()
        assert aborted and dock._purpose is None
        assert not dock.stop_btn.isEnabled() and dock.ask_btn.isEnabled()
        assert dock.prompt.toPlainText() == "Zrób bufor"
        # po odpowiedzi AI przycisk też gaśnie
        dock._submit()
        dock._on_llm_text('{"type": "answer", "text": "ok"}')
        assert not dock.stop_btn.isEnabled()
    finally:
        dock.cleanup()
        dock.deleteLater()


def test_unusable_answer_shows_error_and_keeps_prompt(iface):
    from gis_assistant_ai.ui.dock import GISAssistantAIDock
    dock = GISAssistantAIDock(iface, iface.window)
    try:
        dock.prompt.setPlainText("Zrób bufor")
        dock._purpose = ("query", "Zrób bufor")
        dock._on_llm_text('{"nazwa": "Bufor"}')
        shown = dock.result.toPlainText()
        assert "nie rozumie" in shown and '{"nazwa": "Bufor"}' in shown
        assert dock.response is None and not dock.history
        assert dock.prompt.toPlainText() == "Zrób bufor"
    finally:
        dock.cleanup()
        dock.deleteLater()


def test_text_typed_while_waiting_is_kept(iface, monkeypatch):
    from gis_assistant_ai.ui.dock import GISAssistantAIDock
    dock = GISAssistantAIDock(iface, iface.window)
    monkeypatch.setattr(dock, "_config_or_prompt", lambda: {})
    monkeypatch.setattr(dock.client, "request", lambda *args: None)
    answer = '{"type": "answer", "text": "ok"}'
    try:
        # bez zmian w trakcie czekania – pole się czyści
        dock.prompt.setPlainText(" Zrób bufor ")
        dock._submit()
        dock._on_llm_text(answer)
        assert dock.prompt.toPlainText() == ""
        # tekst zmieniony w trakcie czekania zostaje i można go wysłać
        dock.prompt.setPlainText("Zrób bufor")
        dock._submit()
        dock.prompt.setPlainText("Zrób bufor 200 m")
        dock._on_llm_text(answer)
        assert dock.prompt.toPlainText() == "Zrób bufor 200 m"
        dock._submit()
        assert dock._purpose == ("query", "Zrób bufor 200 m")
    finally:
        dock.cleanup()
        dock.deleteLater()


def test_details_button_is_shown_only_for_plan(iface):
    import json
    from gis_assistant_ai.ui.dock import GISAssistantAIDock
    dock = GISAssistantAIDock(iface, iface.window)
    button = dock.details_btn

    def respond(obj):
        dock._purpose = ("query", "x")
        dock._on_llm_text(json.dumps(obj))

    plan = {"type": "plan", "title": "Bufor", "steps": [
        {"action": "processing", "algorithm": "native:buffer",
         "params": {"DISTANCE": 123.5}}]}
    try:
        button.setChecked(False)
        assert button.isHidden()  # ekran powitalny
        respond(plan)
        assert not button.isHidden()
        assert "123.5" not in dock.result.toPlainText()
        button.click()
        assert "123.5" in dock.result.toPlainText()
        respond({"type": "answer", "text": "ok"})
        assert button.isHidden()
        respond(plan)
        dock._new_conversation()
        assert button.isHidden()
    finally:
        button.setChecked(False)
        dock.cleanup()
        dock.deleteLater()


def test_plugin_init_and_unload(iface):
    plugin = gis_assistant_ai.classFactory(iface)
    plugin.initGui()
    assert plugin.action in iface.menu_actions
    plugin.toggle()
    assert len(iface.docks) == 1
    plugin.unload()
    assert not iface.menu_actions and not iface.docks
    assert iface.window.findChild(QToolBar, "EnviroSolutions") is None \
        or not iface.window.findChild(QToolBar, "EnviroSolutions").actions()


def test_retired_openai_model_is_replaced(qgis_app):
    from gis_assistant_ai.constants import PROVIDERS, RETIRED_MODELS
    from gis_assistant_ai.settings import Settings
    settings = Settings()
    keys = ("model/openai", "endpoint/openai")
    try:
        settings.set_value("model/openai", "gpt-4.1")
        assert settings.model("openai") == "gpt-6-luna"
        settings.set_value("model/openai", "gpt-6.2-sol")
        assert settings.model("openai") == "gpt-6.2-sol"
        # własny serwer zgodny z OpenAI zachowuje swoją nazwę modelu
        settings.set_value("model/openai", "gpt-4o")
        settings.set_value("endpoint/openai", "https://ai.firma.pl/v1/chat")
        assert settings.model("openai") == "gpt-4o"
    finally:
        for key in keys:
            settings.remove(key)
    for provider, retired in RETIRED_MODELS.items():
        assert not set(retired) & set(PROVIDERS[provider]["models"])
        assert set(retired.values()) <= set(PROVIDERS[provider]["models"])
