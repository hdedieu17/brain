"""
Hypnose Audio API
Reçoit un script texte|secondes + clé ElevenLabs
Retourne un MP3 avec les pauses réelles assemblées
"""

from flask import Flask, request, jsonify, send_file
import requests
import io
import os
import struct
import wave
import tempfile
import hashlib
import time

app = Flask(__name__)

# ── Clé API secrète pour protéger l'endpoint ──────────────
API_SECRET = os.environ.get("API_SECRET", "change-me-in-railway")

# ── Helpers audio ──────────────────────────────────────────

def mp3_to_pcm(mp3_bytes):
    """Décode un MP3 en PCM via pydub"""
    from pydub import AudioSegment
    seg = AudioSegment.from_mp3(io.BytesIO(mp3_bytes))
    seg = seg.set_channels(1).set_frame_rate(44100).set_sample_width(2)
    return seg

def make_silence(duration_ms):
    """Crée un segment de silence"""
    from pydub import AudioSegment
    return AudioSegment.silent(duration=duration_ms)

def segments_to_mp3(segments):
    """Assemble une liste de segments pydub en MP3 bytes"""
    from pydub import AudioSegment
    combined = segments[0]
    for s in segments[1:]:
        combined += s
    buf = io.BytesIO()
    combined.export(buf, format="mp3", bitrate="192k")
    return buf.getvalue()

# ── Route principale ───────────────────────────────────────

@app.route("/generate", methods=["POST"])
def generate():
    # Auth
    auth = request.headers.get("X-API-Key", "")
    if auth != API_SECRET:
        return jsonify({"error": "Unauthorized"}), 401

    data = request.get_json(force=True)

    # Paramètres
    script_raw   = data.get("script", "")          # "texte|secondes\ntexte|secondes"
    el_key       = data.get("elevenlabs_key", "")
    voice_id     = data.get("voice_id", "")
    stability    = float(data.get("stability", 0.85))
    speed        = float(data.get("speed", 0.8))
    model_id     = data.get("model_id", "eleven_multilingual_v2")

    if not script_raw:
        return jsonify({"error": "Paramètre 'script' manquant"}), 400
    if not el_key:
        return jsonify({"error": "Paramètre 'elevenlabs_key' manquant"}), 400
    if not voice_id:
        return jsonify({"error": "Paramètre 'voice_id' manquant"}), 400

    # Parse script
    lines = [l.strip() for l in script_raw.strip().split("\n") if l.strip() and "|" in l]
    if not lines:
        return jsonify({"error": "Script vide ou format invalide. Attendu: texte|secondes par ligne"}), 400

    segments = []
    log = []

    for i, line in enumerate(lines):
        idx   = line.rfind("|")
        text  = line[:idx].strip()
        try:
            pause = max(0, int(line[idx+1:].strip()))
        except ValueError:
            pause = 0

        if not text:
            continue

        log.append(f"[{i+1}/{len(lines)}] Génération: {text[:50]}...")

        # Appel ElevenLabs
        try:
            resp = requests.post(
                f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}",
                headers={
                    "xi-api-key": el_key,
                    "Content-Type": "application/json",
                    "Accept": "audio/mpeg"
                },
                json={
                    "text": text,
                    "model_id": model_id,
                    "voice_settings": {
                        "stability": stability,
                        "similarity_boost": 0.75,
                        "style": 0.15,
                        "use_speaker_boost": True,
                        "speed": speed
                    }
                },
                timeout=30
            )
        except requests.exceptions.Timeout:
            return jsonify({"error": f"Timeout ElevenLabs sur la phrase {i+1}"}), 504

        if resp.status_code != 200:
            return jsonify({
                "error": f"ElevenLabs erreur {resp.status_code} sur phrase {i+1}",
                "detail": resp.text[:300]
            }), 502

        from pydub import AudioSegment
        seg = AudioSegment.from_mp3(io.BytesIO(resp.content))
        seg = seg.set_channels(1).set_frame_rate(44100).set_sample_width(2)
        segments.append(seg)
        log.append(f"  ✓ OK ({round(len(seg)/1000, 1)}s)")

        # Silence après
        if pause > 0:
            segments.append(AudioSegment.silent(duration=pause * 1000))
            log.append(f"  ⏸ Silence {pause}s")

    if not segments:
        return jsonify({"error": "Aucun segment généré"}), 500

    # Assemblage
    log.append("Assemblage final...")
    from pydub import AudioSegment
    combined = segments[0]
    for s in segments[1:]:
        combined += s

    buf = io.BytesIO()
    combined.export(buf, format="mp3", bitrate="192k")
    buf.seek(0)

    duration_sec = len(combined) / 1000
    log.append(f"✓ Terminé — {int(duration_sec//60)}min {int(duration_sec%60)}s")

    return send_file(
        buf,
        mimetype="audio/mpeg",
        as_attachment=True,
        download_name="hypnose.mp3",
        conditional=False
    )


@app.route("/health", methods=["GET"])
def health():
    return jsonify({
        "status": "ok",
        "service": "Hypnose Audio API",
        "version": "1.0"
    })


@app.route("/", methods=["GET"])
def root():
    return jsonify({
        "service": "Hypnose Audio API",
        "endpoints": {
            "POST /generate": "Génère un MP3 avec pauses",
            "GET /health": "Santé du service"
        },
        "body_example": {
            "script": "Installe-toi confortablement.|4\nFerme les yeux.|8\nInspire profondément...|12",
            "elevenlabs_key": "ta_clé_elevenlabs",
            "voice_id": "21m00Tcm4TlvDq8ikWAM",
            "stability": 0.85,
            "speed": 0.8,
            "model_id": "eleven_multilingual_v2"
        },
        "auth": "Header X-API-Key requis"
    })


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
