# GIS Assistant AI

[![Tests](https://github.com/envirosolutionspl/qgis-assistant-ai/actions/workflows/tests.yml/badge.svg)](https://github.com/envirosolutionspl/qgis-assistant-ai/actions/workflows/tests.yml)
[![Qt5 and Qt6 compatibility](https://github.com/envirosolutionspl/qgis-assistant-ai/actions/workflows/qt5-qt6-compat.yml/badge.svg)](https://github.com/envirosolutionspl/qgis-assistant-ai/actions/workflows/qt5-qt6-compat.yml)
[![Security and quality](https://github.com/envirosolutionspl/qgis-assistant-ai/actions/workflows/security_and_quality.yml/badge.svg)](https://github.com/envirosolutionspl/qgis-assistant-ai/actions/workflows/security_and_quality.yml)
[![Release](https://img.shields.io/github/v/release/envirosolutionspl/qgis-assistant-ai)](https://github.com/envirosolutionspl/qgis-assistant-ai/releases/latest)

[English version below](#en)

## PL
Wtyczka QGIS z asystentem AI. W panelu wtyczki opisujesz językiem naturalnym, co chcesz zrobić w QGIS (np. „Stwórz bufor o promieniu 100 metrów od szkół w powiecie piaseczyńskim”), a wtyczka wskazuje odpowiednie narzędzie albo przygotowuje plan działań krok po kroku i wykonuje go po kliknięciu „WYKONAJ”.

Odpowiedzi AI przesyłane są strumieniowo, asystent korzysta także z algorytmów zainstalowanych wtyczek (np. QuickOSM – dane OpenStreetMap), a działania o skutkach poza projektem QGIS wymagają zgody użytkownika. QGIS można też udostępnić aplikacji Claude Desktop jako serwer MCP.

## Instrukcja pobrania:
1. Pobierz plik `gis_assistant_ai-<wersja>.zip` z najnowszego [wydania](https://github.com/envirosolutionspl/qgis-assistant-ai/releases/latest) i zainstaluj go w QGIS (Wtyczki -> Zarządzanie wtyczkami -> Zainstaluj z pliku ZIP) lub wgraj katalog `gis_assistant_ai` do lokalizacji `C:\Users\User\AppData\Roaming\QGIS\QGIS3\profiles\default\python\plugins`.
2. Aby uruchomić wtyczkę, należy kliknąć na ikonę turkusowego drzewa na pasku narzędzi EnviroSolutions lub użyć skrótu `Ctrl+Alt+A`.
3. Jeżeli ikona wtyczki nie jest widoczna na pasku narzędzi, spróbuj zrestartować QGIS.
4. Jeżeli wtyczka nadal nie jest widoczna, należy przejść w QGIS Desktop do Wtyczki -> Zarządzanie wtyczkami -> Zainstalowane -> GIS Assistant AI -> Odinstalować wtyczkę i zainstalować ponownie.

## Instrukcja użytkowania:
1. Przy pierwszym uruchomieniu należy kliknąć ikonę ustawień w nagłówku panelu, wybrać dostawcę modelu AI (Anthropic Claude, OpenAI lub lokalna Ollama), wkleić klucz API i kliknąć „Testuj połączenie”. Jeżeli klucz Anthropic nie jest przypisany do workspace, należy dodatkowo wpisać ID workspace (`wrkspc_…`) z Claude Console.
2. W sekcji „Polecenie” należy opisać, co chcesz zrobić, i nacisnąć Enter lub „Analizuj”. Gotowe polecenia do wypróbowania są dostępne pod przyciskiem „Przykłady”.
3. W sekcji „Wynik” pojawi się wskazanie narzędzia (nazwa, ścieżka w menu, przycisk otwierający narzędzie lub link do wtyczki) albo plan działań. Plan należy sprawdzić i kliknąć „WYKONAJ”.
4. Jeżeli krok planu wymaga Twojego udziału (np. podłączenia usługi WMS lub pobrania danych inną wtyczką), plan zatrzyma się i wyświetli komunikat. Po wykonaniu czynności należy kliknąć „Wykonałem – kontynuuj” – asystent dopasuje dalsze kroki do wczytanych danych.
5. Jeżeli krok się nie powiedzie, można poprosić AI o naprawę („Napraw z AI”), ponowić krok, pominąć go lub przerwać plan. Wykonywanie można w każdej chwili zatrzymać przyciskiem „Zatrzymaj”.
   Gdy krok da podejrzany wynik (np. pusty wynik z niepustych danych albo pobrane dane bez obiektów), plan zatrzyma się z diagnozą przyczyny – można wtedy wybrać „Napraw z AI”, „Kontynuuj mimo to” lub „Przerwij”.
6. Sekcje „Polecenie”, „Wynik” i „Dziennik” można zwijać. „Szczegóły techniczne” pokazują dokładne parametry każdego kroku, a ikona dymka rozpoczyna nowe polecenie. Gdy okno wtyczki jest niskie, panel można przewijać suwakiem.

### Wtyczka potrafi automatycznie wykonać następujące działania:
- Algorytmy Processing QGIS (bufor, przycięcie, agregacja, statystyki itd.) – uruchamiane w tle, z wynikami dodawanymi do projektu
- Algorytmy Processing zainstalowanych wtyczek, np. QuickOSM (pobieranie danych OpenStreetMap) – asystent zna ich listę i parametry, a błędnie podane nazwy algorytmów poprawia automatycznie
- Wczytanie usług WMS/WMTS, WFS i XYZ (np. ortofotomapa z Geoportalu)
- Samodzielne dodanie usługi WMS/WMTS/WFS/WCS – asystent wyszukuje w internecie oficjalny adres (GDOŚ, GUGiK, PIG-PIB, Wody Polskie…), a wtyczka sprawdza usługę (GetCapabilities) i dobiera warstwę po jej tytule (wyszukiwanie: tylko Anthropic Claude)
- Pobranie danych spod adresu internetowego (GeoJSON, ZIP, GPKG, KML, GML) i z OpenStreetMap przez Overpass API
- Pobranie granic gminy, powiatu, województwa, obrębu lub działki z usługi ULDK GUGiK
- Otwarcie okna algorytmu z wypełnionymi parametrami
- Przybliżenie mapy do warstwy wynikowej
- Wczytanie lokalnego pliku lub bazy danych – zawsze po potwierdzeniu przez użytkownika
- Krótki skrypt PyQGIS – tylko po włączeniu tej opcji w ustawieniach i zatwierdzeniu kodu

### Serwer MCP (Claude Desktop):
Po włączeniu w ustawieniach wtyczki („Serwer MCP (Claude Desktop)”) QGIS udostępnia aplikacji Claude Desktop narzędzia: opis projektu, pola warstw, wyszukiwanie i parametry algorytmów, Processing, wczytywanie warstw i usług, ULDK, BDOT10k, styl warstwy i plan wielokrokowy. Serwer nasłuchuje tylko na `127.0.0.1` i wymaga tokenu. Claude nie wczytuje plików ani baz danych z dysku (dodajesz je w QGIS sam), a algorytmy uruchamiane przez Claude zapisują wyniki tylko do warstw tymczasowych; konfigurację do wklejenia w `claude_desktop_config.json` kopiuje przycisk w ustawieniach. Szczegóły: [DEVELOPMENT.md](DEVELOPMENT.md#serwer-mcp-claude-desktop).

### Obsługiwani dostawcy modeli AI:
- Anthropic Claude – wymagany klucz API z Claude Console
- OpenAI lub serwer zgodny z API OpenAI – wymagany klucz API
- Ollama – model uruchamiany lokalnie, dane nie opuszczają komputera, klucz nie jest potrzebny

### Język:
Interfejs wtyczki i odpowiedzi asystenta są w języku ustawionym w QGIS (Ustawienia -> Opcje -> Ogólne -> Język). Dostępne są wersje polska i angielska; dla pozostałych języków interfejs wyświetla się po angielsku, a asystent odpowiada w języku QGIS. Zmiana języka wymaga ponownego uruchomienia QGIS.

### Bezpieczeństwo i prywatność:
1. Klucz API jest przechowywany wyłącznie w zaszyfrowanym menedżerze uwierzytelniania QGIS albo tylko w pamięci do zamknięcia programu.
2. Do modelu AI wysyłana jest treść polecenia oraz opis projektu (nazwy i pola warstw, układy współrzędnych, zasięg mapy). Hasła, loginy, tokeny i pełne ścieżki dysków są usuwane. Wartości atrybutów (także te w filtrach warstw) są wysyłane tylko po włączeniu tej opcji w ustawieniach.
3. Działania o skutkach poza projektem QGIS (kod PyQGIS, wczytanie lokalnego pliku, wczytanie danych lub usługi z sieci wewnętrznej) wymagają Twojej zgody, a wtyczka otwiera wyłącznie adresy http(s).
4. Wyszukiwanie w internecie wykonuje API Anthropic na podstawie treści polecenia – nie są wysyłane żadne dodatkowe dane. Można je wyłączyć w ustawieniach wtyczki; musi je też włączyć administrator organizacji w Claude Console.

**UWAGA:**
* Warunkiem koniecznym do prawidłowego działania wtyczki jest posiadanie wersji QGIS 3.34 lub wyższej (także QGIS 4) oraz dostęp do internetu lub lokalnego serwera Ollama.
* Korzystanie z modeli Anthropic i OpenAI jest płatne według cennika dostawcy i rozliczane na koncie użytkownika u dostawcy – niezależnie od wtyczki.
* Asystent AI może się mylić. Przed kliknięciem „WYKONAJ” należy sprawdzić plan, a wyniki traktować jak pracę, którą warto zweryfikować.
* Otwierając projekty i dane z nieznanych źródeł, należy pamiętać, że nazwy warstw i pól trafiają do modelu i mogą zawierać ukryte polecenia dla AI.
* Kroki korzystające z algorytmów innych wtyczek (np. QuickOSM) wymagają, aby dana wtyczka była zainstalowana i włączona – w przeciwnym razie asystent zaproponuje jej instalację.
* Publiczne usługi zewnętrzne (np. serwer Overpass używany przez QuickOSM) bywają przeciążone. Błąd typu „Gateway Timeout” nie jest błędem wtyczki – wystarczy po chwili kliknąć „Ponów”.

## Przykład użycia
![Przykład użycia](docs/przyklad_uzycia.gif)

## Dla programistów
Budowa wtyczki, testy, standard kodu i tworzenie wydań: [DEVELOPMENT.md](DEVELOPMENT.md).

## Licencja
GNU GPL v3 – © 2026 EnviroSolutions Sp. z o.o. (plik [LICENSE](LICENSE)).

## Kontakt

Wtyczka została stworzona przez **EnviroSolutions**. W razie pytań lub potrzeby wsparcia skontaktuj się z nami przez e-mail: **[gis@envirosolutions.pl](mailto:gis@envirosolutions.pl)**.


## EN
A QGIS plugin with an AI assistant. In the plugin panel you describe in plain language what you want to do in QGIS (e.g. “Create a 100 m buffer around schools in Piaseczno County”), and the plugin points you to the right tool or prepares a step-by-step action plan and carries it out when you click “RUN”.

AI responses are streamed, the assistant also uses algorithms of installed plugins (e.g. QuickOSM – OpenStreetMap data), and actions with effects outside the QGIS project require user consent. QGIS can also be exposed to the Claude Desktop app as an MCP server.

## Download Instructions:
1. Download `gis_assistant_ai-<version>.zip` from the latest [release](https://github.com/envirosolutionspl/qgis-assistant-ai/releases/latest) and install it in QGIS (Plugins -> Manage and Install Plugins -> Install from ZIP), or copy the `gis_assistant_ai` folder to the location `C:\Users\User\AppData\Roaming\QGIS\QGIS3\profiles\default\python\plugins`.
2. To launch the plugin, click on the turquoise tree icon on the EnviroSolutions toolbar or use the `Ctrl+Alt+A` shortcut.
3. If the plugin icon is not visible on the toolbar, try restarting QGIS.
4. If the plugin is still not visible, go to QGIS Desktop -> Plugins -> Manage and Install Plugins -> Installed -> GIS Assistant AI -> Uninstall the plugin and reinstall it.

## Usage Instructions:
1. On first launch, click the settings icon in the panel header, choose the AI model provider (Anthropic Claude, OpenAI or local Ollama), paste the API key and click “Test connection”. If your Anthropic key is not scoped to a workspace, also enter the workspace ID (`wrkspc_…`) from the Claude Console.
2. In the “Request” section, describe what you want to do and press Enter or “Analyze”. Ready-made requests to try are available under the “Examples” button.
3. The “Result” section shows either a tool suggestion (name, menu path, a button that opens the tool or a link to a plugin) or an action plan. Review the plan and click “RUN”.
4. If a plan step needs your input (e.g. connecting a WMS service or downloading data with another plugin), the plan pauses and shows a message. After completing the task, click “Done – continue” – the assistant adapts the remaining steps to the loaded data.
5. If a step fails, you can ask the AI for a fix (“Fix with AI”), retry the step, skip it or abort the plan. A running plan can be stopped at any time with the “Stop” button.
   If a step produces a suspicious result (e.g. an empty result from non-empty data, or downloaded data with no features), the plan pauses with a diagnosis – you can then choose “Fix with AI”, “Continue anyway” or “Abort”.
6. The “Request”, “Result” and “Log” sections can be collapsed. “Technical details” shows the exact parameters of each step, and the speech bubble icon starts a new request. When the plugin window is short, the panel can be scrolled.

### The plugin can automatically perform the following actions:
- QGIS Processing algorithms (buffer, clip, dissolve, statistics, etc.) – run in the background, with results added to the project
- Processing algorithms of installed plugins, e.g. QuickOSM (downloading OpenStreetMap data) – the assistant knows their list and parameters and automatically corrects misspelled algorithm names
- Loading WMS/WMTS, WFS and XYZ services (e.g. the Geoportal orthophoto map)
- Adding a WMS/WMTS/WFS/WCS service on its own – the assistant searches the web for the official address (GDOŚ, GUGiK, PIG-PIB, Polish Waters…), and the plugin checks the service (GetCapabilities) and picks the layer by its title (web search: Anthropic Claude only)
- Downloading data from a web address (GeoJSON, ZIP, GPKG, KML, GML) and from OpenStreetMap via the Overpass API
- Downloading boundaries of a municipality, county, voivodeship, cadastral district or parcel from the ULDK GUGiK service
- Opening an algorithm dialog with pre-filled parameters
- Zooming the map to the result layer
- Loading a local file or database – always after user confirmation
- A short PyQGIS script – only when enabled in the settings and after approving the code

### MCP server (Claude Desktop):
When enabled in the plugin settings (“MCP server (Claude Desktop)”), QGIS offers tools to the Claude Desktop app: project description, layer fields, algorithm search and parameters, Processing, loading layers and services, ULDK, BDOT10k, layer style and a multi-step plan. The server listens on `127.0.0.1` only and requires a token. Claude does not load files or databases from disk (you add them in QGIS yourself), and algorithms run by Claude write results only to temporary layers; a button in the settings copies the configuration to paste into `claude_desktop_config.json`. Details (in Polish): [DEVELOPMENT.md](DEVELOPMENT.md#serwer-mcp-claude-desktop).

### Supported AI model providers:
- Anthropic Claude – requires an API key from the Claude Console
- OpenAI or an OpenAI-compatible server – requires an API key
- Ollama – a locally run model, data stays on your computer, no key needed

### Language:
The plugin interface and the assistant's answers use the language set in QGIS (Settings -> Options -> General -> Language). Polish and English versions are available; for other languages the interface is shown in English and the assistant answers in the QGIS language. Changing the language requires restarting QGIS.

### Security and privacy:
1. The API key is stored only in the encrypted QGIS authentication manager or kept in memory until QGIS closes.
2. The AI model receives your request and a description of the project (layer names and fields, coordinate systems, map extent). Passwords, logins, tokens and full disk paths are removed. Attribute values are sent only when this option is enabled in the settings.
3. Actions with effects outside the QGIS project (PyQGIS code, loading a local file, loading data or a service from an internal network) require your consent, and the plugin opens only http(s) addresses.
4. Web search is performed by the Anthropic API based on your request – no additional data is sent. It can be turned off in the plugin settings, and it must also be enabled by the organisation administrator in the Claude Console.

**NOTE:**
* A necessary condition for the proper functioning of the plugin is QGIS version 3.34 or higher (including QGIS 4) and access to the internet or a local Ollama server.
* Using Anthropic and OpenAI models is paid according to the provider's pricing and billed to the user's account with the provider – independently of the plugin.
* The AI assistant can make mistakes. Review the plan before clicking “RUN” and verify the results.
* When opening projects and data from unknown sources, remember that layer and field names are sent to the model and may contain hidden instructions for the AI.
* Steps that use algorithms of other plugins (e.g. QuickOSM) require that plugin to be installed and enabled – otherwise the assistant will suggest installing it.
* Public external services (e.g. the Overpass server used by QuickOSM) can be overloaded. An error such as “Gateway Timeout” is not a plugin error – just click “Retry” after a moment.

## Example usage
![Example usage](docs/przyklad_uzycia.gif)

## For developers
Plugin structure, tests, code standard and releases (in Polish): [DEVELOPMENT.md](DEVELOPMENT.md).

## Licence
GNU GPL v3 – © 2026 EnviroSolutions Sp. z o.o. (see [LICENSE](LICENSE)).

## Contact

The plugin was developed by **EnviroSolutions**. For questions or support, contact us at: **[gis@envirosolutions.pl](mailto:gis@envirosolutions.pl)**.
