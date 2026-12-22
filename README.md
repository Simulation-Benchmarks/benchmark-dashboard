# Semantic Benchmark Dashboard

Semantic Benchmark Dashboard displays published benchmark runs from the
production RoHub knowledge graph. It consists of:

- a FastAPI service that queries RoHub, loads benchmark metadata and software
  details from each run's named graph, and exposes run values and a recent
  SPARQL-query log; and
- a Vue 3 UI built with PrimeVue and Plotly for browsing,
  filtering, and comparing runs.

The API caches the published-runs response for five minutes. Refreshing the
data from the UI bypasses that cache.

The service resolves named graphs through SPARQL for run links and values. It
does not fetch graph URLs when loading the published-runs grid.

The UI has four views, addressed by the URL hash: a landing page with search
(`#/`), the benchmark catalogue (`#/benchmarks?q=…`), one benchmark with its
published results grouped by software (`#/benchmark?url=…`), and the compare
workspace for one or more results (`#/compare?run=…&run=…`) with a **Plot** and
an **All values** tab. Each software keeps one colour and marker shape across
these views. Under the plot, a legend lists each compared result with its
software version, publication date, branch and RO-Crate on RoHub; the
**Export figure** buttons write PNG or SVG files that carry the same legend and
store it as metadata.

## Configuration

The service requires RoHub credentials to download benchmark metadata. Create
`app/.env` with:

```dotenv
ROHUB_USERNAME=your-rohub-username
ROHUB_PASSWORD=your-rohub-password
```

`app/.env` is ignored by Git. Runtime environment variables take precedence,
and containers can receive the same values with `--env-file app/.env`.

The service also needs outbound HTTPS access to the production RoHub services.
The published-runs grid groups runs by software and reads each application's
name and version from its run's named graph. The group name links to the graph's
software URL when a version is present, or to the run's `prov:used` annotation
URL otherwise. The expanded rows show run-specific details.

The compare workspace's **All values** tab uses a Univer spreadsheet. Enter formulas directly in
the grid using cell references such as `=SQRT(B2)`. Column names appear in the
sheet header above the filter row.
Parameter and metric columns also have worksheet-defined names, so formulas can
refer to names such as `=SQRT(number_of_dofs)` when the name is a valid formula identifier.
For a calculated column, assigning or changing a whole-column defined name in
Univer's Name Manager also updates the displayed column header.
The column header's right-click menu also offers **Rename column** for changing
the displayed name.
The sheet provides sorting and filtering. Edited and calculated values,
including added columns, are available to the plot and CSV export; filters also
apply to both. Sheet changes last until the workspace opens a different set of
comparison.

### Legal notice and privacy policy

The footer links to a legal notice and a privacy policy only when the host of the
dashboard provides them. Set their addresses when building or starting the UI:

```bash
VITE_LEGAL_NOTICE_URL=https://example.org/legal-notice \
VITE_PRIVACY_POLICY_URL=https://example.org/privacy \
npm --prefix ui run build
```

They can also go in `ui/.env.local` for `make dev`.

## Local development

Prerequisites:

- Python 3.12 or later
- Node.js and npm

Create the Python environment and install both sets of dependencies:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
npm --prefix ui install
```

Start the API and Vite development server from the repository root:

```bash
make dev
```

If `.venv/bin/python` is missing, `make dev` creates `.venv` using `python3`
and installs `requirements.txt`. To select another bootstrap interpreter, use
`make dev BOOTSTRAP_PYTHON=python3.12`. An explicit `PYTHON` override uses your
existing interpreter and skips automatic Python setup.

If Vite is missing, `make dev` installs the UI dependencies
from the lockfile before starting either server.

The development services are available at:

- UI: <http://localhost:4200>
- API documentation: <http://localhost:8000/docs>
- API health check: <http://localhost:8000/api/health>

The Vite development server proxies `/api` to the API on port `8000`.
Stopping `make dev` stops both processes.

## Run with Podman

On macOS, initialize and start the Podman virtual machine first if necessary:

```bash
podman machine init
podman machine start
```

Build the API and UI images from the repository root:

```bash
podman build --pull -f Containerfile.service -t semantic-benchmark-service .
podman build --pull -f Containerfile.ui -t semantic-benchmark-ui .
```

Create a private network and start both containers:

```bash
podman network create semantic-benchmark

podman run -d \
  --name service \
  --network semantic-benchmark \
  --env-file app/.env \
  -p 8000:8000 \
  semantic-benchmark-service

podman run -d \
  --name ui \
  --network semantic-benchmark \
  -p 8080:80 \
  semantic-benchmark-ui
```

Open the UI at <http://localhost:8080> or the API documentation at
<http://localhost:8000/docs>. The Nginx server in the UI container proxies
`/api` to `service:8000` over the private network. Set `SERVICE_HOST` and
`SERVICE_PORT` on the UI container to use a different backend address.

Inspect the running containers and their logs with:

```bash
podman ps
podman logs service
podman logs ui
```

After changing either `Containerfile` or application source, rebuild the
images and recreate the containers:

```bash
podman stop ui service
podman rm ui service

podman build --pull -f Containerfile.service -t semantic-benchmark-service .
podman build --pull -f Containerfile.ui -t semantic-benchmark-ui .
```

Then repeat the two `podman run` commands above. The existing network can be
reused.

To remove the local deployment completely:

```bash
podman stop ui service
podman rm ui service
podman network rm semantic-benchmark
```

## Deploy with Quadlets

Rootless systemd Quadlets for the API, UI, and their private network are in
`deployment/quadlets`. They use images from the Universität Stuttgart Harbor
registry and run under the `podman` user. The deployment exposes only loopback
ports:

- UI: <http://127.0.0.1:9060>
- API: <http://127.0.0.1:9050>

See [deployment/quadlets/README.md](deployment/quadlets/README.md) for image
publishing, credential setup, installation, and service-management commands.

## API routes

| Method | Route | Purpose |
| --- | --- | --- |
| `GET` | `/api/health` | Service health check |
| `GET` | `/api/runs` | Published runs; use `?refresh=true` to bypass the cache |
| `GET` | `/api/run-values?run_id=...` | Parameter and metric values for a run |
| `GET` | `/api/run-metadata?run_id=...` | Lazy-load parsed benchmark metadata for a run |
| `GET` | `/api/benchmark-metadata?benchmark_url=...` | Lazy-load parsed benchmark metadata for a benchmark |
| `GET` | `/api/benchmark-geometry?benchmark_url=...` | The benchmark's geometry picture, from its results' RO-Crates |
| `GET` | `/api/sparql-log` | Recent in-process SPARQL executions |
| `DELETE` | `/api/sparql-log` | Clear the SPARQL execution log |

The interactive OpenAPI documentation is available at `/docs`.

## Build verification

Run the backend graph-validation tests with:

```bash
.venv/bin/python -m unittest discover -s tests -v
```

Build the production UI with:

```bash
npm --prefix ui run build
```


## Platform metadata of a run

`GET /api/platform-metadata?run_id=<run IRI>` returns the benchmark fields
and the software's metadata (method, solver, environment, ...) from the run's
RO-Crate: the JSON-LD files with a `platformMetadata` block that
semantic-benchmark copies into `metadata/` when the run's main profile lists
them under `metadata-files` (written by benchmantic). The crate is exported
from RoHub once per run and kept in memory. Runs without such files give
empty `benchmark` and `implementations`.

### Geometry picture

`GET /api/benchmark-geometry?benchmark_url=<benchmark IRI>` returns the
benchmark's geometry picture. benchmantic keeps a copy of it next to the
general metadata (`geometry_figure`: from the benchmark repository's docs, an
openly licensed cited paper, or Wikimedia Commons), and the run profile puts
it into each result's RO-Crate; the backend keeps it when it reads the crate.
The page shows it with the credit from the metadata (author, license, where it
is from). For metadata that only names the original's web address, the
server downloads it once -- only from `upload.wikimedia.org` or
`raw.githubusercontent.com` -- so no page loads pictures from the source. An
SVG is sent with a Content-Security-Policy that lets it run nothing.

## Caching

What never changes once it is published is downloaded once and kept: a
result's values, its metadata files and software parameters, and a benchmark
research object's description. They are stored on disk under their RoHub IRI
(`DASHBOARD_CACHE_DIR`, default `.cache/`; `DASHBOARD_CACHE=off` turns it
off; deleting the folder is always safe), so a restart does not download them
again, and the browser is told it may keep them (`Cache-Control: immutable`).
A new run is a new research object with a new IRI, so nothing goes stale. Only
the lists of benchmarks and results are checked again (every five minutes, or
with Refresh). In a container, point `DASHBOARD_CACHE_DIR` at a volume to keep
the cache across redeploys.
