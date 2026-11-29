# Help Desk Ticketing System

A small Flask app used as a hands-on DevOps learning project: the application is simple on purpose, so the focus stays on how it is **tested, containerized and deployed**.

![ci-cd](https://github.com/muzamil-latif/helpdesk-ticketing-system/actions/workflows/ci-cd.yml/badge.svg)

## What it does

- Create tickets with a title, description and priority (Low, Medium, High)
- Close, reopen and delete tickets, and filter the list by status
- Dashboard counters for open and closed tickets
- Server-side input validation and CSRF protection on every state-changing request
- `/healthz` endpoint used by Docker, CI and the deploy step
- Data stored in SQLite on a persistent Docker volume; databases from older versions are upgraded in place on start

## Architecture

```mermaid
flowchart LR
  Dev[Developer] -->|git push| GH[GitHub]
  GH --> CI

  subgraph CI[GitHub Actions: ci-cd]
    T[Lint + tests] --> B[Docker build + /healthz smoke test] --> D[Deploy over SSH]
  end

  D --> VM[Linux VM]
  VM --> C[Docker Compose: gunicorn + Flask]
  C --> V[(Docker volume: SQLite)]
```

## Tech stack

| Area | Tools |
| --- | --- |
| App | Python 3.12, Flask, SQLite, gunicorn |
| Containers | Docker (multi-stage, non-root), Docker Compose |
| CI/CD | GitHub Actions, SSH deploy |
| Quality | pytest, ruff, Dependabot |

## Run it

### Locally

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
python app.py            # http://127.0.0.1:8083 (debug mode, local only)
pytest -q                # run the tests
ruff check .             # lint
```

### With Docker Compose

```bash
docker compose up -d --build     # http://localhost:8084
docker compose down              # stop (data stays in the volume)
docker compose down -v           # stop and delete the data
```

### Run the tests inside Docker

```bash
docker build --target test .
```

## Configuration

| Variable | Default | Description |
| --- | --- | --- |
| `PORT` | `8083` | Port the app listens on |
| `DATABASE_PATH` | `tickets.db` (`/data/tickets.db` in the container) | SQLite file location |
| `SECRET_KEY` | random at startup | Signs the session cookie used for CSRF tokens. Set it to keep sessions valid across restarts |

## CI/CD

`.github/workflows/ci-cd.yml` runs on every push and pull request to `main`:

1. **Lint and test:** `ruff` and `pytest`
2. **Build image and smoke test:** builds the Docker image, starts it and waits for `/healthz`
3. **Deploy to VM:** SSH to the VM, `git pull`, `docker compose up -d --build`, then verify `/healthz`. Runs only on pushes to `main` and only when CI passed. It is also gated by the repository variable `DEPLOY_ENABLED`, so the pipeline stays green while the VM is switched off to save cost.

| Type | Name | Purpose |
| --- | --- | --- |
| Variable | `DEPLOY_ENABLED` | Set to `true` to enable the deploy job |
| Variable | `APP_DIR` | Path of the repo on the VM (optional) |
| Secret | `VM_HOST`, `VM_USERNAME`, `SSH_PRIVATE_KEY` | SSH access for the deploy job |

Dependabot opens one grouped pull request per ecosystem per week for GitHub Actions, Python packages and the base image.

## Docker image

- Multi-stage build on `python:3.12-slim`; the default target contains only the runtime
- Runs as a non-root user (UID 10001) under gunicorn, not the Flask development server
- `HEALTHCHECK` against `/healthz`
- Tickets live in the `/data` volume, so they survive container restarts and redeploys

## Project structure

```text
.
├── app.py                  Flask application
├── templates/, static/     HTML templates and CSS
├── tests/                  pytest tests
├── Dockerfile              multi-stage build (deps, test, runtime)
├── docker-compose.yml
└── .github/                ci-cd workflow and Dependabot config
```

## Known limitations

- No login or user roles: anyone who can reach the app can create, close or delete tickets
- No assignees, comments or email notifications
- SQLite and a single gunicorn worker suit a demo, not a multi-instance deployment

## Roadmap

- [ ] Authentication and ticket assignment
- [ ] Comments and an activity history per ticket
- [ ] Prometheus metrics endpoint
- [ ] Push images to a container registry and deploy a pinned tag

## Author

Muzamil Latif. DevOps and cloud learning project.
