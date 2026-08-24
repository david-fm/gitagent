"""Semantic intent tracking: start_intent, repurpose, get_current_intent.

Intents annotate the edit log with *why* an agent is making changes. Each
agent has a single "current intent" at any time.
"""
from __future__ import annotations

from datetime import UTC, datetime

from .agents import validate_agent
from .db import Database, get_db


def _now() -> str:
    return datetime.now(UTC).isoformat()


def start_intent(agent_id: str, intent: str, db: Database | None = None) -> dict:
    """Record the start of a new intent for an agent.

    Returns ``{intent_id}``.
    """
    db = db or get_db()
    validate_agent(agent_id, db)

    now = _now()
    cur = db.execute(
        """INSERT INTO intents (agent_id, kind, intent, ts)
           VALUES (?, 'start', ?, ?)""",
        (agent_id, intent, now),
    )
    db.commit()

    return {"intent_id": cur.lastrowid}


def repurpose(agent_id: str, intent: str, db: Database | None = None) -> dict:
    """Record a intent shift (repurpose) for an agent.

    Returns ``{intent_id}``.
    """
    db = db or get_db()
    validate_agent(agent_id, db)

    now = _now()
    cur = db.execute(
        """INSERT INTO intents (agent_id, kind, intent, ts)
           VALUES (?, 'repurpose', ?, ?)""",
        (agent_id, intent, now),
    )
    db.commit()

    return {"intent_id": cur.lastrowid}


def get_current_intent(agent_id: str, db: Database | None = None) -> dict | None:
    """Return the active intent for an agent, or None if none set."""
    db = db or get_db()
    row = db.fetchone(
        """SELECT id AS intent_id, intent
           FROM intents
           WHERE agent_id = ?
           ORDER BY id DESC
           LIMIT 1""",
        (agent_id,),
    )
    return dict(row) if row else None


def list_intents(
    agent_id: str | None = None,
    since_ts: str | None = None,
    session_id: str | None = None,
    db: Database | None = None,
) -> list[dict]:
    """List intents, defaulting to those since the latest snapshot."""
    db = db or get_db()
    if since_ts is None:
        snap_row = db.fetchone("SELECT MAX(ts) AS last_ts FROM snapshots")
        if snap_row and snap_row["last_ts"]:
            since_ts = snap_row["last_ts"]

    clauses: list[str] = []
    params: list = []
    if agent_id:
        clauses.append("i.agent_id = ?")
        params.append(agent_id)
    if since_ts:
        clauses.append("i.ts >= ?")
        params.append(since_ts)
    if session_id:
        clauses.append("a.session_id = ?")
        params.append(session_id)

    where = f" WHERE {' AND '.join(clauses)}" if clauses else ""
    rows = db.fetchall(
        f"""SELECT i.*
            FROM intents i
            LEFT JOIN agents a ON a.id = i.agent_id
            {where}
            ORDER BY i.ts""",
        tuple(params),
    )
    return [dict(r) for r in rows]
