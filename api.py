from http.server import BaseHTTPRequestHandler, HTTPServer
import subprocess
import tempfile
import os

PORT = 8765

HTML_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0, user-scalable=no">
<title>Incoming Call - API</title>
<style>
  * { box-sizing: border-box; user-select: none; -webkit-user-select: none; -webkit-tap-highlight-color: transparent; }
  body {
    margin: 0; height: 100vh; background: #000; color: #fff;
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;
    display: flex; flex-direction: column; align-items: center; justify-content: center;
    overflow: hidden;
  }
  .call-screen {
    width: 100%; max-width: 420px; padding: 20px; text-align: center;
  }
  .incoming-label {
    font-size: 0.85rem; letter-spacing: 2px; text-transform: uppercase;
    color: #888; margin-bottom: 70px;
  }
  .avatar {
    width: 110px; height: 110px; border-radius: 50%;
    background: linear-gradient(135deg, #333, #555);
    margin: 0 auto 20px; display: flex; align-items: center; justify-content: center;
    font-size: 42px; font-weight: 700; color: #fff; box-shadow: 0 0 40px rgba(255,255,255,0.1);
  }
  .caller-name {
    font-size: 2rem; font-weight: 600; margin: 0 0 6px; letter-spacing: -0.5px;
  }
  .caller-number {
    font-size: 1.1rem; color: #aaa; margin-bottom: 90px;
  }
  #status {
    font-size: 0.95rem; color: #888; margin-bottom: 40px; min-height: 1.2em;
  }
  .btn-row {
    display: flex; gap: 16px; justify-content: center; margin-bottom: 30px;
  }
  .btn {
    width: 80px; height: 80px; border-radius: 50%;
    border: none; color: #fff; font-size: 1.1rem; font-weight: 600;
    cursor: pointer; display: flex; align-items: center; justify-content: center;
    box-shadow: 0 8px 24px rgba(0,0,0,0.4); touch-action: none;
    transition: transform 0.1s;
  }
  .btn:active { transform: scale(0.92); }
  .btn.green {
    background: radial-gradient(circle at 30% 30%, #4ade80, #15803d);
    border: 4px solid rgba(255,255,255,0.2);
  }
  .btn.red {
    background: radial-gradient(circle at 30% 30%, #f87171, #b91c1c);
    border: 4px solid rgba(255,255,255,0.2);
  }
  .btn.red:active { background: radial-gradient(circle at 30% 30%, #fca5a5, #7f1d1d); }
  .small-row {
    display: flex; gap: 12px; justify-content: center;
  }
  .small-btn {
    flex: 1; max-width: 160px; padding: 14px; font-size: 0.95rem; font-family: inherit;
    background: rgba(255,255,255,0.08); color: #ddd; border: 1px solid rgba(255,255,255,0.15);
    border-radius: 12px; cursor: pointer;
  }
  .small-btn:active { background: rgba(255,255,255,0.15); }
</style>
</head>
<body>
  <div class="call-screen">
    <div class="incoming-label">INCOMING CALL</div>
    <div class="avatar">A</div>
    <div class="caller-name">API</div>
    <div class="caller-number">localhost</div>
    <div id="status">Slide to answer</div>
    <div class="btn-row">
      <button id="pickup" class="btn green" title="Pickup">📞</button>
      <button id="hangup" class="btn red" title="Hangup">⏹</button>
    </div>
    <div class="small-row">
      <button class="small-btn" onclick="fetch('/enter')">⏎ ENTER</button>
      <button class="small-btn" onclick="fetch('/cancel')">✖ ESC</button>
    </div>
  </div>

<script>
  const pickup = document.getElementById('pickup');
  const hangup = document.getElementById('hangup');
  const status = document.getElementById('status');
  let audioContext = null;
  let processor = null;
  let source = null;
  let recordedChunks = [];
  let isRecording = false;

  function writeString(view, offset, string) {
    for (let i = 0; i < string.length; i++) {
      view.setUint8(offset + i, string.charCodeAt(i));
    }
  }

  function encodeWAV(samples, sampleRate) {
    const buffer = new ArrayBuffer(44 + samples.length * 2);
    const view = new DataView(buffer);
    writeString(view, 0, 'RIFF');
    view.setUint32(4, 36 + samples.length * 2, true);
    writeString(view, 8, 'WAVE');
    writeString(view, 12, 'fmt ');
    view.setUint32(16, 16, true);
    view.setUint16(20, 1, true);
    view.setUint16(22, 1, true);
    view.setUint32(24, sampleRate, true);
    view.setUint32(28, sampleRate * 2, true);
    view.setUint16(32, 2, true);
    view.setUint16(34, 16, true);
    writeString(view, 36, 'data');
    view.setUint32(40, samples.length * 2, true);
    const offset = 44;
    for (let i = 0; i < samples.length; i++) {
      const s = Math.max(-1, Math.min(1, samples[i]));
      view.setInt16(offset + i * 2, s < 0 ? s * 0x8000 : s * 0x7FFF, true);
    }
    return view;
  }

  async function initMic() {
    if (audioContext) return true;
    try {
      audioContext = new AudioContext({ sampleRate: 16000 });
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      source = audioContext.createMediaStreamSource(stream);
      processor = audioContext.createScriptProcessor(4096, 1, 1);
      processor.onaudioprocess = (e) => {
        if (!isRecording) return;
        const input = e.inputBuffer.getChannelData(0);
        recordedChunks.push(new Float32Array(input));
      };
      source.connect(processor);
      processor.connect(audioContext.destination);
      return true;
    } catch (err) {
      status.textContent = 'MIC ERROR: ' + err.message;
      return false;
    }
  }

  function startRecording() {
    recordedChunks = [];
    isRecording = true;
    if (audioContext) audioContext.resume();
    status.textContent = 'SPEAKING INTO PHONE...';
  }

  async function stopRecording() {
    if (!isRecording) return;
    isRecording = false;
    status.textContent = 'SENDING PHONE AUDIO...';
    if (recordedChunks.length === 0) {
      status.textContent = 'NO SPEECH DETECTED';
      return;
    }
    const total = recordedChunks.reduce((a, b) => a + b.length, 0);
    const samples = new Float32Array(total);
    let offset = 0;
    for (const chunk of recordedChunks) {
      samples.set(chunk, offset);
      offset += chunk.length;
    }
    const wav = encodeWAV(samples, audioContext.sampleRate);
    const blob = new Blob([wav], { type: 'audio/wav' });
    if (blob.size < 3000) {
      status.textContent = 'NO SPEECH DETECTED';
      return;
    }
    const res = await fetch('/audio', { method: 'POST', body: blob });
    const text = await res.text();
    status.textContent = text ? 'TYPED: ' + text.slice(0, 35) : 'NO SPEECH DETECTED';
  }

  pickup.addEventListener('pointerdown', async (e) => {
    e.preventDefault();
    if (!(await initMic())) return;
    startRecording();
  });

  pickup.addEventListener('pointerup', (e) => {
    e.preventDefault();
    stopRecording();
  });

  pickup.addEventListener('pointercancel', (e) => {
    e.preventDefault();
    stopRecording();
  });

  hangup.addEventListener('pointerdown', (e) => {
    e.preventDefault();
    stopRecording();
    status.textContent = 'CALL ENDED';
  });
</script>
</body>
</html>
"""

class PhoneAPIHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/":
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(HTML_PAGE.encode())
        elif self.path == "/enter":
            subprocess.Popen(["wtype", "-k", "Return"])
            self.respond(200, "Enter")
        elif self.path == "/cancel":
            subprocess.Popen(["wtype", "-k", "Escape"])
            self.respond(200, "Escape")
        else:
            self.respond(404, "Not found")

    def do_POST(self):
        if self.path == "/audio":
            length = int(self.headers.get("Content-Length", 0))
            audio_bytes = self.rfile.read(length)

            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as wav_f:
                wav_f.write(audio_bytes)
                wav_path = wav_f.name

            res = subprocess.run(
                ["voxtype", "transcribe", wav_path],
                capture_output=True, text=True
            )
            lines = [
                line.strip() for line in res.stdout.splitlines()
                if line.strip() and not line.startswith((
                    "Loading audio file:",
                    "Audio format:",
                    "Processing ",
                    "VAD backend:",
                    "VAD:",
                    "No speech detected"
                ))
            ]
            text = " ".join(lines)

            os.remove(wav_path)

            if text:
                # Types your words + a trailing space, and waits for your manual ENTER tap!
                subprocess.run(["wtype", text + " "])

            self.respond(200, text)

    def respond(self, code, msg):
        self.send_response(code)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.end_headers()
        self.wfile.write(msg.encode())

if __name__ == "__main__":
    print(f"Phone-Mic API listening on http://0.0.0:{PORT}")
    HTTPServer(("0.0.0.0", PORT), PhoneAPIHandler).serve_forever()