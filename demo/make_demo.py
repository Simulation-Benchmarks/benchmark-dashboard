"""Write the dashboard, with all results published now, into one HTML file.

    .venv/bin/python demo/make_demo.py     # writes demo/dashboard-demo.html

The file opens with a double-click in any browser: no installation, no
internet, no RoHub login. It is a snapshot: new results need a new file. It
holds the published data only, never the login in app/.env.
"""

from __future__ import annotations

import argparse
import base64
import functools
import inspect
import json
import mimetypes
import re
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path
from typing import Any

from fastapi import Response

DEMO = Path(__file__).resolve().parent
ROOT = DEMO.parent
sys.path.insert(0, str(ROOT))

from app import main as api  # noqa: E402

# Seconds to wait before asking RoHub again after an error.
WAITS = (10, 30, 60)

# Answers the page's requests from the data in the file instead of a server.
SHIM = """
(() => {
  const data = JSON.parse(document.getElementById('demo-data').textContent);
  const real = window.fetch.bind(window);
  const json = (value, status = 200) =>
    new Response(status === 204 ? null : JSON.stringify(value), { status, headers: { 'Content-Type': 'application/json' } });
  window.fetch = async (input, options) => {
    const path = typeof input === 'string' ? input : (input.url ?? String(input));
    if (!path.startsWith('/api/')) return real(input, options);
    const url = new URL(path, 'http://demo');
    if (url.pathname === '/api/sparql-log')
      return options?.method === 'DELETE' ? json(null, 204) : json({ items: [], count: 0 });
    const id = url.searchParams.get('run_id') ?? url.searchParams.get('benchmark_url') ?? '';
    const found = data[url.pathname.slice(5)]?.[id];
    if (found === undefined) return json({ detail: 'Not in this demo file.' }, 404);
    if (found.base64 !== undefined)
      return new Response(Uint8Array.from(atob(found.base64), (c) => c.charCodeAt(0)), { headers: { 'Content-Type': found.type } });
    return json(found);
  };
})();
"""


def errors_not_exits() -> None:
    """The rohub package ends the program (SystemExit) when RoHub answers with
    an error. Make it an ordinary error, which the dashboard can handle."""
    from rohub import utils

    def ordinary(function: Any) -> Any:
        @functools.wraps(function)
        def call(*args: Any, **kwargs: Any) -> Any:
            try:
                return function(*args, **kwargs)
            except SystemExit as error:
                raise RuntimeError(str(error)) from None
        return call

    for name in dir(utils):
        if "request" in name and inspect.isfunction(getattr(utils, name)):
            setattr(utils, name, ordinary(getattr(utils, name)))


def short(error: BaseException) -> str:
    """What went wrong at the start, in one line without the HTML of an error page."""
    while error.__cause__ is not None:
        error = error.__cause__
    text = str(getattr(error, "detail", None) or error)
    heading = re.search(r"<(h1|title)>(.*?)</\1>", text, flags=re.S | re.I)
    text = heading.group(2) if heading else re.sub(r"<[^>]+>", " ", text)
    return " ".join(text.split())[:200] or type(error).__name__


def collect() -> dict[str, dict[str, Any]]:
    """What the API answers for every published benchmark and result."""
    missing: list[str] = []

    def ask(what: str, call: Any) -> Any:
        for wait in (*WAITS, None):
            try:
                return call()
            except (Exception, SystemExit) as error:  # one broken result must not stop the demo
                reason = short(error)
                if wait is None or getattr(error, "status_code", None) == 404:
                    missing.append(f"{what}: {reason}")
                    return None
                print(f"  {reason}. Trying again in {wait} seconds ...", flush=True)
                time.sleep(wait)

    lists = {name: ask(f"The list of {name}", lambda: call(refresh=True))
             for name, call in (("runs", api.runs), ("benchmarks", api.benchmarks))}
    if missing:
        raise SystemExit("Error: RoHub does not answer, please try again later.\n  " + "\n  ".join(missing))
    data: dict[str, dict[str, Any]] = {name: {"": answer} for name, answer in lists.items()}
    runs = data["runs"][""]["items"]
    urls = {b["benchmark_url"] for b in data["benchmarks"][""]["items"]} | {
        r["benchmark_url"] for r in runs if r.get("benchmark_url")}
    per_run = {"run-values": api.run_values, "tool-parameters": api.tool_parameters,
               "platform-metadata": api.platform_metadata}
    per_benchmark = {"benchmark-metadata": api.benchmark_metadata,
                     "benchmark-platform-metadata": api.benchmark_platform_metadata}
    for number, run in enumerate(runs, start=1):
        print(f"Result {number} of {len(runs)}: {run.get('software_name')} -- {run.get('title')}", flush=True)
        for name, call in per_run.items():
            if name == "tool-parameters" and not run.get("has_tool_parameters"):
                continue
            answer = ask(f"{name} of {run['run_id']}", lambda: call(Response(), run_id=run["run_id"]))
            if answer is not None:
                data.setdefault(name, {})[run["run_id"]] = answer
    for url in sorted(urls):
        print(f"Benchmark {url}", flush=True)
        for name, call in per_benchmark.items():
            answer = ask(f"{name} of {url}", lambda: call(Response(), benchmark_url=url))
            if answer is not None:
                data.setdefault(name, {})[url] = answer
        picture = ask(f"geometry of {url}", lambda: api.load_geometry(url))
        if picture:
            data.setdefault("benchmark-geometry", {})[url] = {
                "base64": base64.b64encode(picture[0]).decode(), "type": picture[1]}
    if missing:
        print("\nNot in the demo:")
        print("\n".join(f"  {line}" for line in missing))
        print("Run it again to try only these; the rest is already stored.")
    return data


def inline_public_files(text: str) -> str:
    """Pictures and fonts of ui/public as data: addresses."""
    def replace(match: re.Match[str]) -> str:
        path = ROOT / "ui" / "public" / match.group(0).lstrip("/")
        if not path.is_file():
            return match.group(0)
        kind = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        return f"data:{kind};base64,{base64.b64encode(path.read_bytes()).decode()}"
    return re.sub(r"/assets/[\w./-]+\.(?:svg|png|woff2?|ttf)", replace, text)


def build_page(data: dict[str, Any]) -> str:
    with tempfile.TemporaryDirectory() as folder:
        subprocess.run(["node", str(DEMO / "build-ui.mjs"), folder], cwd=ROOT / "ui", check=True)
        built = Path(folder)
        html = (built / "index.html").read_text(encoding="utf-8")
        script = re.search(r'<script type="module"[^>]*src="/([^"]+)"[^>]*></script>', html)
        if not script:
            raise SystemExit("Error: the built page has no script.")
        code = inline_public_files((built / script.group(1)).read_text(encoding="utf-8"))
        styles = re.findall(r'<link rel="stylesheet"[^>]*href="/([^"]+)"[^>]*>', html)
        css = "\n".join(inline_public_files((built / s).read_text(encoding="utf-8")) for s in styles)
    html = html.replace(script.group(0), "")
    html = re.sub(r'<link rel="stylesheet"[^>]*>', "", html)
    html = inline_public_files(html)
    # Inside <script> and <style> these would end the element too early.
    code = re.sub(r"</(script)", r"<\\/\1", code, flags=re.I).replace("<!--", "\\x3C!--")
    css = css.replace("</style", "<\\/style")
    payload = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
    made = datetime.now().strftime("%d %b %Y")
    note = ('<div style="position:fixed;left:12px;bottom:12px;z-index:50;padding:6px 12px;border-radius:8px;'
            'background:#fff;color:#334;border:1px solid #ccd;font:13px sans-serif">'
            f"Demo copy, results as of {made}</div>")
    head, body = html.split("</head>", 1)
    body = body.replace("</body>", "")
    end = body.rfind("</html>")
    return (head + f"<style>{css}</style></head>" + body[:end] + note
            + f'<script type="application/json" id="demo-data">{payload}</script>'
            + f"<script>{SHIM}</script>" + f'<script type="module">{code}</script></body></html>\n')


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output", type=Path, default=DEMO / "dashboard-demo.html")
    args = parser.parse_args()
    if not (ROOT / "ui" / "node_modules" / ".bin" / "vite").exists():
        subprocess.run(["npm", "ci", "--include=dev"], cwd=ROOT / "ui", check=True)
    errors_not_exits()
    page = build_page(collect())
    args.output.write_text(page, encoding="utf-8")
    print(f"\nWrote {args.output} ({args.output.stat().st_size / 1e6:.0f} MB). Open it with a double-click.")


if __name__ == "__main__":
    sys.exit(main())
