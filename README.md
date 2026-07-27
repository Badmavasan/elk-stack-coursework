# Data Pipeline — ELK Stack Course

A complete teaching package for **Elasticsearch, Logstash, and Kibana**:
3 × 3.5 h lectures, 3 × 3.5 h autonomous labs, and an end-to-end final project.
See [PLAN.md](PLAN.md) for the full pedagogical plan and session breakdowns.

## Layout

```
common/                  shared Beamer style (elkcourse.sty)
setup/                   session-0 environment kit (compose + CHECK.md)
course-1-elasticsearch/  course.tex · demos/ (messy-logs) · lab1/ (movies)
course-2-logstash/       course.tex · demos/ · lab2/ (log generator + pipeline)
course-3-kibana/         course.tex · demos/ · lab3/ (7-day replay + incident)
final-project/           project.tex · kits/ (iot-fleet, bank-transactions, cdn-logs)
```

Each module contains:

- `course.tex` — the 3.5 h lecture (Beamer, 16:9), demo-driven, ends with the
  "Toolbox" slide listing exactly what the lab requires.
- `demos/` — instructor-only demo material + `DEMO.md` run-book.
- `labN/` — the student starter kit (compose file, data/generators, half-finished
  scripts, `LABN.tex` mission sheet) and `instructor/ANSWERS.md` (answer key +
  grading barème — **do not distribute**).

## Building the PDFs

Requires a LaTeX distribution with `beamer`, `metropolis`, `listings`,
`fontawesome5`, `tikz` (TinyTeX: `tlmgr install beamertheme-metropolis pgfopts`).

```bash
# from a module directory:
TEXINPUTS=../common:  latexmk -pdf course.tex        # lectures / project.tex
TEXINPUTS=../../common: latexmk -pdf LAB1.tex        # lab sheets (inside labN/)
```

## Runtime environment

- Docker + Compose v2; stack pinned to **9.4.4** (ES, Logstash, Kibana) —
  single node, security disabled (teaching only, never do this in production).
- Students: follow `setup/CHECK.md` **before** Lab 1.
- Datasets are generated deterministically (fixed seeds) so the answer keys in
  `instructor/ANSWERS.md` stay valid. If you regenerate with different seeds,
  re-run the corresponding `answer_key.py` and update the lab sheet numbers.

## Grading overview

| Item | Weight |
|---|---|
| Lab 1 (Elasticsearch) | /20 — see `course-1-elasticsearch/lab1/instructor/ANSWERS.md` |
| Lab 2 (Logstash) | /20 — see `course-2-logstash/lab2/instructor/ANSWERS.md` |
| Lab 3 (Kibana) | /20 — see `course-3-kibana/lab3/instructor/ANSWERS.md` |
| Final project | /20 — rubric in `final-project/project.tex` |
