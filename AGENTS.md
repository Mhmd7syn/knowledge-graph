# AI Agent Instructions: Roadmap & Node Creation Rules

You are an AI coding and content agent assisting with the **Knowledge Graph** repository. When creating, modifying, or reviewing stations and codebase architecture, adhere strictly to the following rules.

---

## 1. Node Scoping
- **Overview & Introduction Only:** Every station `info.md` provides only an overview/introduction (foundational orientation, core mental models, and initial setup)—never encyclopedic coverage or deep dives.
- **Delegate Depth:** Advanced specializations, deep tooling, and detailed sub-disciplines belong strictly in child subfolders.
- **Time Budget Cap:** Expected learning time for any single node must be strictly under 30 minutes across theory, checkpoints, and the practical lab so every station is quick to finish. Leave any extra info beyond 30 minutes to child stations.

## 2. High-Yield Sourcing (Max 4 Links)
- **Hard Cap:** Up to 4 links per station (fewer if sufficient). Avoid link dumping.
- **Practice & Brevity First:** Prioritize short, highly targeted resources, interactive platforms, active drills, and cheatsheets directly mapped to the node's learning outcomes over long-winded tutorials.
- **Non-Redundant Coverage:** Links must cover all learning outcomes without repeating each other. Each source must target a distinct outcome or drill.
- **Module Scoping for Long Courses:** If a comprehensive or multi-week course is the best resource, explicitly annotate the link label with the exact modules, weeks, or lessons to take (e.g., `[Course Name (Module X: Topic)]`) rather than prescribing the full course.
- **Search for Best Overview:** When creating a new node, search for the best overview/introduction resources for the topic using popular courses and tutorials to identify the most effective entry-level materials covering foundational mental models.

## 3. Formatting & Content Separation
- **Minimal & Direct:** Zero filler text, conversational prose, or decorative emojis. Keep all files crisp, scannable, and strictly structured.
- **Document Separation:**
  - `info.md`: System metadata (`Status`), foundational overview, `Learning Outcomes`, `Checkpoint` drills, and curated `Links & Resources`.
  - `notes.md`: Personal study notes, code implementations, architectural insights, and LaTeX formulas.

## 4. Node Anatomy Standard
Every station `info.md` must follow this structure:
1. **Overview & Learning Outcomes (Mental Model):** Concise introductory summary and 5 or fewer bulleted, action-oriented learning outcomes.
2. **Checkpoint Questions (Active Recall):** 4 or fewer self-testing questions/prompts formatted as Markdown checkboxes (`- [ ]`) to test retention from memory without looking at notes.
3. **Lab / Project (Practical Exercise):** Hands-on application (interactive exercise, reproducible lab, or code artifact) whose derivation and working notes are documented in `notes.md`.
4. **Links & Resources:** Up to 4 curated, non-redundant links mapped to the learning outcomes.

---

## 5. Architectural & System Invariants
- **Directory-as-Graph:** The folder hierarchy directly represents the graph hierarchy. Every station is a folder containing `info.md` and optional `notes.md`.
- **Pure Python Backend:** Zero external pip dependencies. `server.py` must only use Python 3's built-in standard library (`http.server`, `urllib`, `pathlib`, etc.).
- **Vendored Assets:** Zero npm dependencies. Offline assets reside in `web/libs/` ([KaTeX](web/libs/katex.min.js), [Marked.js](web/libs/marked.min.js)).
- **Private Data Isolation:** The root repository is public, while `graph/` is a private submodule. All personal/private data, account subscriptions, private notes, and user-specific rules must reside exclusively inside the `graph/` directory.
