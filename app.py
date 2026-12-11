import os, time, collections
from flask import Flask, request, jsonify, send_from_directory
import anthropic

app = Flask(__name__)
BASE = os.path.dirname(os.path.abspath(__file__))
MODEL = os.environ.get("MODEL", "claude-haiku-5-5")
client = anthropic.Anthropic()  # lit ANTHROPIC_API_KEY dans l'environnement

PAR_IP_HEURE = 20      # lectures max par visiteur et par heure
PAR_JOUR = 800         # lectures max au total par jour
MAX_CAR = 8000         # taille max de la demande
hits = collections.defaultdict(list)
jour = {"d": time.strftime("%Y-%m-%d"), "n": 0}


@app.route("/")
def accueil():
    return send_from_directory(BASE, "index.html")


@app.route("/api/lire", methods=["POST"])
def lire():
    ip = (request.headers.get("X-Forwarded-For", request.remote_addr) or "?").split(",")[0].strip()
    now = time.time()
    hits[ip] = [t for t in hits[ip] if now - t < 3600]
    if len(hits[ip]) >= PAR_IP_HEURE:
        return jsonify(erreur="Trop de lectures pour le moment, reviens dans un moment."), 429
    d = time.strftime("%Y-%m-%d")
    if jour["d"] != d:
        jour["d"], jour["n"] = d, 0
    if jour["n"] >= PAR_JOUR:
        return jsonify(erreur="Les lectures du jour sont épuisées, reviens demain."), 429
    prompt = (request.get_json(silent=True) or {}).get("prompt", "")
    if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > MAX_CAR:
        return jsonify(erreur="Demande invalide."), 400
    hits[ip].append(now)
    jour["n"] += 1
    try:
        r = client.messages.create(
            model=MODEL, max_tokens=6000,
            messages=[{"role": "user", "content": prompt}])
        if r.stop_reason == "max_tokens":
            app.logger.warning("Reponse coupee (max_tokens), usage=%s", r.usage)
        return jsonify(text="".join(b.text for b in r.content if b.type == "text"))
    except Exception as e:
        app.logger.error("API: %s", e)
        return jsonify(erreur="La lecture n'est pas disponible pour le moment."), 502


if __name__ == "__main__":
    app.run(port=int(os.environ.get("PORT", 5000)))
