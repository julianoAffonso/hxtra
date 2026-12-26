// The build, in the browser: Pyodide runs the repository's own build.py (fork/run_build.py) on the file the person chose.
// The file is read here and goes nowhere: this worker only downloads Pyodide and this page's own files.
"use strict";
const PYODIDE = "https://cdn.jsdelivr.net/pyodide/v0.26.4/full/";
const say = (type, more) => self.postMessage(Object.assign({ type }, more));

async function get(name) {
  const r = await fetch(name, { cache: "no-cache" });
  if (!r.ok) throw new Error(name + " (" + r.status + ")");
  return r.arrayBuffer();
}

self.onmessage = async (e) => {
  try {
    say("step", { step: "load" });
    importScripts(PYODIDE + "pyodide.js");
    const p = await loadPyodide({ indexURL: PYODIDE });
    const [, kit, m4, pins] = await Promise.all([p.loadPackage("numpy"), get("kit.zip"), get("m4.json.gz"), get("pins.json")]);
    p.unpackArchive(kit, "zip", { extractDir: "/repo" });
    p.FS.writeFile("/m4.json.gz", new Uint8Array(m4));
    p.FS.writeFile("/stock.hxf", new Uint8Array(e.data.stock));
    p.globals.set("choice", JSON.stringify(e.data.choice));
    p.globals.set("say", (text) => say("step", { step: "build", text }));
    say("step", { step: "build", text: "" });
    const log = p.runPython([
      "import gzip, hashlib, json, os, sys",
      "m4 = json.loads(gzip.open('/m4.json.gz').read())",
      "json.dump({'modules': {k: m4['codes'][n] for k, n in m4['modules'].items()}}, open('/m4.json', 'w'))",
      "choice = json.loads(choice)",
      "os.environ['HX_M4_CACHE'] = '/m4.json'",
      "sys.path.insert(0, '/repo/fork')",
      "import run_build",
      "log = run_build.build('/repo', '/stock.hxf', '/out.hxf', '/work', choice['without'], choice['nam'], choice['six'], say)",
      "log"].join("\n"));
    const md5 = (f) => p.runPython("hashlib.md5(open('" + f + "','rb').read()).hexdigest()");
    const want = JSON.parse(new TextDecoder().decode(pins))[p.runPython("run_build.name(choice['without'], choice['nam'], choice['six'])")];
    if (!want) throw new Error("no such selection");
    const image = md5("/work/nam_lite.l6ia");
    if (image !== want.image) throw new Error("MD5 " + image + ", not " + want.image);
    const bytes = p.FS.readFile("/out.hxf").slice().buffer;
    self.postMessage({ type: "done", bytes, md5: md5("/out.hxf"), log }, [bytes]);
  } catch (err) {
    say("error", { text: String((err && err.message) || err) });
  }
};
