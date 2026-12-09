"""Run with python record_demo.py from a terminal alongside the dashboard."""
import json
import os
import secrets
import shutil
import tempfile
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PROJECT = Path.home() / "Documents" / "AlphaPack_BI"
OUTPUT = PROJECT / "recordings"
TOKEN = secrets.token_urlsafe(24)

PAGE = """<!doctype html>
<meta charset="utf-8"><title>Alpha Pack recorder</title>
<style>
body { max-width: 44rem; margin: 10vh auto; padding: 1rem; font: 18px/1.5 system-ui; color: #152535 }
button { font: inherit; margin-right: .6em; padding: .5em .9em }
</style>
<h1>Alpha Pack recorder</h1>
<p>Click Start, select your dashboard tab or entire screen, and allow microphone access for narration.
Keep this recorder tab open. Return here and click Stop and save when finished.</p>
<button id="start">Start recording</button><button id="stop" disabled>Stop and save</button>
<p role="status" id="status">Ready</p><a id="backup" hidden>Download a backup copy</a>
<script>
const start = document.querySelector('#start'), stop = document.querySelector('#stop');
const statusLine = document.querySelector('#status'), backup = document.querySelector('#backup');
let recordingActive = false;
window.addEventListener('beforeunload', e => {
  if (recordingActive) { e.preventDefault(); e.returnValue = ''; }
});
start.onclick = async () => {
  start.disabled = true;
  backup.hidden = true;
  if (backup.href) URL.revokeObjectURL(backup.href);
  let screen, mic;
  const release = () => [screen, mic].forEach(s => s?.getTracks().forEach(t => t.stop()));
  try {
    screen = await navigator.mediaDevices.getDisplayMedia({
      video: { width: {ideal: 1920}, height: {ideal: 1080}, frameRate: {ideal: 30} }, audio: false
    });
    mic = await navigator.mediaDevices.getUserMedia({audio: true});
    const video = screen.getVideoTracks()[0];
    if (video.readyState === 'ended') throw Error('Screen sharing ended. Start again.');
    const stream = new MediaStream([video, ...mic.getAudioTracks()]);
    const types = ['video/mp4;codecs=avc1.42E01E,mp4a.40.2', 'video/mp4',
                   'video/webm;codecs=vp8,opus', 'video/webm'];
    const type = types.find(t => MediaRecorder.isTypeSupported(t));
    if (!type) throw Error('This browser has no supported MP4 or WebM encoder.');
    const recorder = new MediaRecorder(stream, {mimeType: type, videoBitsPerSecond: 3500000});
    const chunks = [];
    recorder.ondataavailable = e => { if (e.data.size) chunks.push(e.data); };
    stop.onclick = () => { if (recorder.state !== 'inactive') recorder.stop(); };
    video.onended = stop.onclick;
    let captureError = '';
    recorder.onerror = e => { captureError = e.error?.message || 'Capture was interrupted'; };
    recorder.onstop = async () => {
      release();
      stop.disabled = true;
      statusLine.textContent = 'Saving to your project…';
      const blob = new Blob(chunks, {type: recorder.mimeType});
      try {
        if (!blob.size) throw Error('No video was captured.');
        const format = recorder.mimeType.startsWith('video/mp4') ? 'mp4' : 'webm';
        backup.download = 'AlphaPack-demo.' + format;
        backup.href = URL.createObjectURL(blob);
        const response = await fetch('/save/' + format, {
          method: 'POST', headers: {'X-Recorder-Key': '__TOKEN__'}, body: blob
        });
        if (!response.ok) throw Error('The project folder could not be written.');
        const result = await response.json();
        statusLine.textContent = (captureError ? captureError + '. Partial video saved to ' : 'Saved to ') + result.path;
      } catch (err) {
        statusLine.textContent = err.message;
        if (blob.size) backup.hidden = false;
      } finally { recordingActive = false; start.disabled = false; }
    };
    recorder.start(1000);
    recordingActive = true;
    stop.disabled = false;
    const {width, height} = video.getSettings();
    statusLine.textContent = 'Recording with microphone at ' + width + ' × ' + height
      + '. Return here to stop and save.';
  } catch (err) {
    release(); start.disabled = false;
    statusLine.textContent = 'Recording could not start. ' + err.message;
  }
};
</script>"""


class Recorder(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.headers.get("Host") != self.server.address or self.path != "/":
            self.send_error(404)
            return
        body = PAGE.replace("__TOKEN__", TOKEN).encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        if (self.headers.get("Host") != self.server.address
                or self.headers.get("Origin") != "http://" + self.server.address
                or self.headers.get("X-Recorder-Key") != TOKEN):
            self.send_error(403)
            return
        if self.path not in {"/save/mp4", "/save/webm"}:
            self.send_error(404)
            return
        length = self.headers.get("Content-Length", "")
        if not length.isdecimal() or not 0 < int(length) <= 4 * 1024**3:
            self.send_error(400, "Missing or unsupported recording size")
            return
        remaining = int(length)
        suffix = self.path.rsplit("/", 1)[1]
        stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        dest = OUTPUT / f"AlphaPack_{stamp}_{secrets.token_hex(3)}.{suffix}"
        partial = None
        try:
            if shutil.disk_usage(OUTPUT).free < remaining:
                self.send_error(507, "Insufficient disk space")
                return
            with tempfile.NamedTemporaryFile(dir=OUTPUT, suffix=".part", delete=False) as file:
                partial = Path(file.name)
                while remaining:
                    chunk = self.rfile.read(min(1024**2, remaining))
                    if not chunk:
                        raise OSError("Incomplete upload")
                    file.write(chunk)
                    remaining -= len(chunk)
            os.replace(partial, dest)
        except OSError:
            self.send_error(500, "Could not save the complete recording")
            return
        finally:
            if partial:
                partial.unlink(missing_ok=True)
        self.send_response(201)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps({"path": str(dest)}).encode())
        print(f"Saved {dest}", flush=True)


if __name__ == "__main__":
    OUTPUT.mkdir(parents=True, exist_ok=True)
    with ThreadingHTTPServer(("127.0.0.1", 0), Recorder) as server:
        server.address = f"127.0.0.1:{server.server_port}"
        url = "http://" + server.address + "/"
        print(f"Open in Chrome: {url}\nRecordings folder: {OUTPUT}", flush=True)
        webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
