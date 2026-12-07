# Knowledge Graph

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python: 3.10+](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://www.python.org/)
[![Dependencies: None](https://img.shields.io/badge/Dependencies-Zero%20(Pure%20Stdlib)-green.svg)](requirements.txt)
[![Offline First](https://img.shields.io/badge/Offline-100%25%20Self--Contained-success.svg)](web/libs/)

*Knowledge grows farther and deeper through time.*

A lightweight, offline-first, **Directory-as-Graph** visual knowledge platform and progressive learning roadmap engine. Built with vanilla JavaScript, HTML5 Canvas, and a pure Python standard-library backend.

---

## Highlights

- **Directory-as-Graph:** Folders on disk are stations; subfolders are child stations.
- **Markdown-First:** Each node uses `info.md` (status, outcomes, links) and `notes.md` (study notes, code, LaTeX).
- **Focused Local Canvas:** Displays only the active parent node and its immediate children.
- **Single-Click Creation:** Add child stations via `+` with direct disk persistence.
- **Zero Dependencies:** Pure Python stdlib backend; vendored offline [KaTeX](web/libs/katex.min.js) and [Marked.js](web/libs/marked.min.js).
- **Private Notes Isolation:** Public engine with personal notes in a separate folder or private submodule.

---

## Quickstart

### Prerequisites
- Python 3.10 or higher.
- A modern web browser.

### 1. Clone & Run

```bash
# Clone the repository
git clone https://github.com/Mhmd7syn/knowledge-graph.git
cd knowledge-graph

# Run the local server
python server.py
```

*On Windows, you can simply double-click `run.bat`.*

The server will automatically bind to an available port (default: `http://localhost:8000`) and launch your default browser.

> [!NOTE]
> On initial run, if the `graph/` folder is empty or not yet created, `server.py` automatically initializes it using the clean roadmap template provided in `graph.template/`.

---

## Decoupled Private Notes

The engine is completely agnostic to where graph notes are stored. You can isolate your personal roadmap and study notes using either of the following approaches:

### Option 1: Custom Data Directory (`GRAPH_DIR`)
Set the `GRAPH_DIR` environment variable to point to any directory on your local machine:

```bash
# Windows (PowerShell)
$env:GRAPH_DIR = "C:\Users\username\Documents\my-personal-notes"
python server.py

# Linux / macOS
export GRAPH_DIR="/home/username/documents/my-personal-notes"
python server.py
```

### Option 2: Private Git Submodule
Link your own private GitHub repository into the `graph/` path:

```bash
git submodule add https://github.com/<your-username>/<your-private-repo>.git graph
```

---

## Node Design & Content Guidelines

Station authoring standards are defined in [`AGENTS.md`](AGENTS.md):

- **Launchpad Scoping:** `info.md` covers foundational orientation only; deeper topics belong in child folders.
- **Max 4 Links:** Up to 4 practice-first, non-redundant links (fewer if sufficient) mapped to learning outcomes.
- **`info.md` Structure:** `Overview & Learning Outcomes` → `Checkpoint` (`- [ ]`) → `Lab / Project` (practical exercise, logged in `notes.md`) → `Links & Resources`.

---

## Project Structure

```
knowledge-graph/
├── .github/                 # Issue & PR templates, CI workflows
├── web/                     # Web application presentation layer
│   ├── app.js               # Visual canvas engine, layout & UI transitions
│   ├── index.html           # Canvas and modal presentation markup
│   ├── style.css            # Dark-mode styling, typography, and controls
│   └── libs/                # Vendored offline assets (KaTeX, Marked.js)
├── server.py                # Pure Python HTTP server & file-system API
├── run.bat                  # One-click Windows launch script
├── tests/                   # Automated standard library test suite
├── graph/                   # Private submodule notes & stations
├── graph.template/          # Starter sample roadmap stations and templates
├── AGENTS.md                # AI agent instructions & node creation spec
├── requirements.txt         # Dependency documentation (zero external pip packages)
└── LICENSE                  # MIT License
```

---

## Contributing

Contributions, bug reports, and suggestions are welcome! Please read [CONTRIBUTING.md](CONTRIBUTING.md) and [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) before opening a pull request.

---

## License

This project is licensed under the [MIT License](LICENSE).
