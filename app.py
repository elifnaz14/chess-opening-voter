from flask import Flask, g, redirect, url_for, request, render_template_string
import sqlite3
import secrets
from datetime import datetime

app = Flask(__name__)
DATABASE = "data/db.sqlite"

def get_db():
    if "_db" not in g:
        g._db = sqlite3.connect(DATABASE)
        g._db.row_factory = sqlite3.Row
    return g._db

@app.teardown_appcontext
def close_db(exception):
    db = g.pop("_db", None)
    if db:
        db.close()

def init_db():
    db = get_db()
    db.execute("""
        CREATE TABLE IF NOT EXISTS openings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            games_played INTEGER DEFAULT 0
        )
    """)
    db.execute("""
        CREATE TABLE IF NOT EXISTS vote_links (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            token TEXT UNIQUE,
            used INTEGER DEFAULT 0,
            used_at TEXT
        )
    """)
    db.execute("""
        CREATE TABLE IF NOT EXISTS votes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            link_id INTEGER,
            winner INTEGER,
            loser INTEGER
        )
    """)
    db.commit()

def get_two_openings():
    db = get_db()
    rows = db.execute(
        "SELECT id, name FROM openings ORDER BY RANDOM() LIMIT 2"
    ).fetchall()

    if len(rows) < 2:
        raise Exception("Not enough openings")

    return rows[0], rows[1]

def create_vote_link():
    db = get_db()
    token = secrets.token_urlsafe(6)
    db.execute(
        "INSERT INTO vote_links (token) VALUES (?)",
        (token,)
    )
    db.commit()
    return token

@app.route("/")
def index():
    token = create_vote_link()
    return redirect(url_for("vote", token=token))

@app.route("/vote/<token>", methods=["GET", "POST"])
def vote(token):
    db = get_db()
    link = db.execute(
        "SELECT * FROM vote_links WHERE token = ?", (token,)
    ).fetchone()

    if not link:
        return render_template_string(ERROR_PAGE)

    if link["used"]:
        return render_template_string(USED_PAGE)

    if request.method == "POST":
        winner = int(request.form["winner"])
        loser = int(request.form["loser"])

        db.execute(
            "INSERT INTO votes (link_id, winner, loser) VALUES (?, ?, ?)",
            (link["id"], winner, loser)
        )

        db.execute(
            "UPDATE openings SET games_played = games_played + 1 WHERE id IN (?, ?)",
            (winner, loser)
        )

        db.execute(
            "UPDATE vote_links SET used = 1, used_at = ? WHERE id = ?",
            (datetime.utcnow(), link["id"])
        )

        db.commit()
        return redirect(url_for("share", token=token))

    o1, o2 = get_two_openings()
    return render_template_string(VOTE_PAGE, o1=o1, o2=o2)

@app.route("/share/<token>")
def share(token):
    db = get_db()

    new_token = create_vote_link()

    rankings = db.execute("""
        SELECT name, games_played
        FROM openings
        ORDER BY games_played DESC
    """).fetchall()

    return render_template_string(
        SHARE_PAGE,
        token=new_token,
        rankings=rankings
    )

BASE_STYLE = """
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<style>
body {
    background: #000;
    color: #fff;
    font-family: -apple-system, BlinkMacSystemFont, sans-serif;
    margin: 0;
}
.container {
    max-width: 95%;
    width: 420px;
    margin: auto;
    padding: 24px;
    text-align: center;
}
.button {
    width: 100%;
    padding: 20px;
    margin: 14px 0;
    font-size: 18px;
    background: #111;
    border: 2px solid #555;
    border-radius: 16px;
    color: white;
    cursor: pointer;
}
.button:hover {
    border-color: #fff;
}
.card {
    background: #111;
    border-radius: 16px;
    padding: 16px;
    margin-top: 22px;
}
.rank {
    display: flex;
    justify-content: space-between;
    padding: 8px 0;
    border-bottom: 1px solid #222;
}
.share-title {
    font-weight: 600;
    margin-bottom: 8px;
}
input {
    width: 100%;
    padding: 12px;
    border-radius: 12px;
    border: none;
    background: #222;
    color: #fff;
}
.copy {
    margin-top: 12px;
    padding: 12px;
    border-radius: 12px;
    background: #333;
    font-weight: 600;
    cursor: pointer;
}
.copy:hover {
    background: #444;
}
.small {
    font-size: 13px;
    opacity: .75;
}
</style>
"""

VOTE_PAGE = BASE_STYLE + """
<div class="container">
    <h2>CHOOSE BETTER</h2>
    <form method="post">
        <button class="button" name="winner" value="{{o1.id}}">
            {{o1.name}}
            <input type="hidden" name="loser" value="{{o2.id}}">
        </button>
        <button class="button" name="winner" value="{{o2.id}}">
            {{o2.name}}
            <input type="hidden" name="loser" value="{{o1.id}}">
        </button>
    </form>
</div>
"""

SHARE_PAGE = BASE_STYLE + """
<div class="container">
    <h2>Thanks!</h2>

    <div class="card">
        <div class="share-title">SHARE WITH ONE</div>
        <input id="link" value="{{request.host_url}}vote/{{token}}" readonly>
        <div class="copy" onclick="copyLink()">Copy link</div>
    </div>

    <div class="card">
        <h3>All Openings</h3>
        {% for r in rankings %}
        <div class="rank">
            <span>{{ loop.index }}. {{ r.name }}</span>
            <span>{{ r.games_played }}</span>
        </div>
        {% endfor %}
    </div>
</div>

<script>
function copyLink() {
    const input = document.getElementById("link");
    input.select();
    input.setSelectionRange(0, 99999);
    try {
        document.execCommand("copy");
    } catch (e) {
        navigator.clipboard.writeText(input.value);
    }
}
</script>
"""

ERROR_PAGE = BASE_STYLE + """
<div class="container">
    <h2>Invalid link</h2>
</div>
"""

USED_PAGE = BASE_STYLE + """
<div class="container">
    <h2>Vote already used</h2>
    <div class="small">Each link works once.</div>
</div>
"""

if __name__ == "__main__":
    with app.app_context():
        init_db()
    print("Chess Vote Project: Server çalışıyor!")
    app.run(debug=True)
