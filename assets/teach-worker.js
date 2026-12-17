/* Teachers' page: runs jvar-verify (jvar_verify.teach) in the browser with Pyodide.
   Student works are read here, in a worker on the teacher's computer, and are never sent anywhere; only DOIs from the
   reference lists go to Crossref, the DOI system and DataCite. Built by tools/build_site.py; the package itself is
   assets/py/jvar_verify.zip (tools/build_teach_bundle.py). A module worker: new Worker(url, {type: "module"}). */
import { loadPyodide } from "https://cdn.jsdelivr.net/pyodide/v314.0.8/full/pyodide.mjs";
const PYODIDE = "https://cdn.jsdelivr.net/pyodide/v314.0.8/full/";
let py = null;

const GLUE = `
import json, time, sys
sys.path.insert(0, "/home/pyodide")
from jvar_verify import teach, extract, refcheck
from js import XMLHttpRequest

def xfetch(url, timeout=refcheck.TH["timeout_s"]):
    t0 = time.monotonic()
    ms = lambda: int((time.monotonic() - t0) * 1000)
    accept = refcheck.CSL_ACCEPT if any(url.startswith(p) for p in refcheck.CSL_RA.values()) else "application/json"
    r = XMLHttpRequest.new()
    try:
        r.open("GET", url, False)
        r.timeout = int(timeout * 1000)
        r.setRequestHeader("Accept", accept)
        r.send(None)
    except Exception as e:
        return {"status": "timeout" if "timeout" in str(e).lower() else "network", "body": None, "ms": ms()}
    if r.status == 0:
        return {"status": "network", "body": None, "ms": ms()}
    body = None
    if r.status == 200:
        try:
            body = json.loads(r.responseText)
        except Exception:
            body = None
    return {"status": r.status, "body": body, "ms": ms()}

refcheck.time.sleep = lambda s: None   # no pause between requests in a worker: the registries are asked one by one anyway
WORKS, SOURCES = {}, {}

def analyse(key, path, name, online):
    w = teach.analyse(path, name=name, online=online, fetch=xfetch if online else None)
    WORKS[key] = w
    return json.dumps(teach.public(w), ensure_ascii=False)

def add_source(key, path, name):
    SOURCES[key] = (name, extract.load(path).paragraphs)
    return json.dumps({"name": name, "paragraphs": len(SOURCES[key][1])})

def compare(keys, source_keys, common_keys):
    works = [WORKS[k] for k in keys if k in WORKS]
    srcs = [SOURCES[k] for k in source_keys if k in SOURCES]
    com = [SOURCES[k][1] for k in common_keys if k in SOURCES]
    pairs = teach.compare(works, srcs, com)
    return json.dumps({"pairs": pairs, "shares": teach.shares(pairs)}, ensure_ascii=False)

def forget(key):
    WORKS.pop(key, None); SOURCES.pop(key, None)
`;

async function init() {
  post({ type: "progress", stage: "python" });
  py = await loadPyodide({ indexURL: PYODIDE });
  post({ type: "progress", stage: "packages" });
  await py.loadPackage(["lxml", "micropip"]);
  const micropip = py.pyimport("micropip");
  await micropip.install(["python-docx", "typing-extensions"]);
  post({ type: "progress", stage: "verify" });
  const zip = await (await fetch(new URL("py/jvar_verify.zip?v=0.6.52", import.meta.url))).arrayBuffer();
  py.unpackArchive(zip, "zip", { extractDir: "/home/pyodide" });
  py.runPython(GLUE);
  const version = py.runPython("from jvar_verify import __version__; __version__");
  post({ type: "ready", version });
}

function post(m) { self.postMessage(m); }

function writeFile(key, name, bytes, as) {
  // a PDF arrives as the text the page read from it (pdf.js), so it is written as .txt
  const ext = as ? "." + as : (name.match(/\.(docx|md|txt)$/i) || [".txt"])[0].toLowerCase();
  const path = "/tmp/" + key + ext;
  py.FS.writeFile(path, new Uint8Array(bytes));
  return path;
}

self.onmessage = async (ev) => {
  const m = ev.data;
  try {
    if (m.type === "init") return await init();
    if (m.type === "analyse") {
      const path = writeFile(m.key, m.name, m.bytes, m.as);
      const out = py.globals.get("analyse")(m.key, path, m.name, !!m.online);
      return post({ type: "work", key: m.key, work: JSON.parse(out) });
    }
    if (m.type === "source") {
      const path = writeFile(m.key, m.name, m.bytes, m.as);
      const out = py.globals.get("add_source")(m.key, path, m.name);
      return post({ type: "source", key: m.key, info: JSON.parse(out) });
    }
    if (m.type === "compare") {
      const out = py.globals.get("compare")(py.toPy(m.keys), py.toPy(m.sources || []), py.toPy(m.common || []));
      return post({ type: "matches", matches: JSON.parse(out) });
    }
    if (m.type === "forget") { py.globals.get("forget")(m.key); return; }
  } catch (e) {
    post({ type: "error", key: m.key, message: String(e && e.message || e) });
  }
};
