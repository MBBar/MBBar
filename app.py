"""
AI Stock Analysis Agent - Flask Application
Screens stocks using Claude AI, news sources, and SEC filings.
"""
import json
import queue
import threading
import time
import uuid
from flask import Flask, render_template, request, jsonify, Response, stream_with_context
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)

# Store active analysis jobs: job_id -> {queue, status, result}
_jobs: dict = {}
_jobs_lock = threading.Lock()


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/analyze", methods=["POST"])
def start_analysis():
    """Start an async stock analysis job. Returns a job_id for polling."""
    data = request.get_json()
    ticker = (data or {}).get("ticker", "").strip().upper()
    if not ticker:
        return jsonify({"error": "Ticker symbol is required"}), 400

    # Validate basic ticker format
    if not ticker.isalpha() or len(ticker) > 6:
        return jsonify({"error": "Invalid ticker symbol"}), 400

    job_id = str(uuid.uuid4())
    event_queue: queue.Queue = queue.Queue()

    with _jobs_lock:
        _jobs[job_id] = {
            "queue": event_queue,
            "status": "running",
            "result": None,
            "ticker": ticker,
        }

    # Run analysis in background thread
    def run():
        try:
            from agent import StockAnalysisAgent
            agent = StockAnalysisAgent(event_queue=event_queue)
            result = agent.analyze(ticker)
            with _jobs_lock:
                _jobs[job_id]["status"] = "done"
                _jobs[job_id]["result"] = result
            event_queue.put({"type": "done", "result": result})
        except Exception as exc:
            error_msg = str(exc)
            with _jobs_lock:
                _jobs[job_id]["status"] = "error"
                _jobs[job_id]["result"] = {"error": error_msg}
            event_queue.put({"type": "error", "message": error_msg})

    t = threading.Thread(target=run, daemon=True)
    t.start()

    return jsonify({"job_id": job_id, "ticker": ticker})


@app.route("/api/price-history")
def price_history():
    """Proxy: return historical price data for charting."""
    ticker = request.args.get("ticker", "").strip().upper()
    period = request.args.get("period", "6mo")
    if not ticker:
        return jsonify({"error": "ticker required"}), 400
    from tools import get_price_history
    return jsonify(get_price_history(ticker, period))


@app.route("/api/stream/<job_id>")
def stream_events(job_id: str):
    """Server-Sent Events stream for real-time analysis progress."""
    with _jobs_lock:
        job = _jobs.get(job_id)
    if not job:
        return jsonify({"error": "Job not found"}), 404

    def generate():
        event_q: queue.Queue = job["queue"]
        while True:
            try:
                event = event_q.get(timeout=30)
                yield f"data: {json.dumps(event)}\n\n"
                if event.get("type") in ("done", "error"):
                    break
            except queue.Empty:
                # Send keepalive ping
                yield f"data: {json.dumps({'type': 'ping'})}\n\n"

    return Response(
        stream_with_context(generate()),
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@app.route("/api/status/<job_id>")
def job_status(job_id: str):
    """Poll-based fallback: returns current job status and result if done."""
    with _jobs_lock:
        job = _jobs.get(job_id)
    if not job:
        return jsonify({"error": "Job not found"}), 404
    return jsonify({
        "status": job["status"],
        "ticker": job["ticker"],
        "result": job.get("result"),
    })


# Clean up old jobs periodically (simple in-memory management)
def _cleanup_jobs():
    while True:
        time.sleep(600)
        cutoff = time.time()
        with _jobs_lock:
            to_delete = [
                jid for jid, j in _jobs.items()
                if j["status"] in ("done", "error")
            ]
            # Keep the last 20 completed jobs
            for jid in to_delete[:-20]:
                del _jobs[jid]


threading.Thread(target=_cleanup_jobs, daemon=True).start()


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)
