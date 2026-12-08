import json
from datetime import timedelta

from fastapi import HTTPException
from psycopg.types.json import Jsonb

from . import core
from .social import post_text

EDITABLE = {"draft","awaiting_approval","approved","scheduled","rejected","failed"}


def post_row(conn, business_id, post_id, lock=False):
    row = conn.execute(
        "SELECT * FROM posts WHERE business_id=%s AND id=%s AND deleted_at IS NULL" + (" FOR UPDATE" if lock else ""),
        (business_id,post_id)
    ).fetchone()
    if row is None:
        raise HTTPException(404,"Post not found.")
    return row


def snapshot(post):
    keys = ("revision","business_id","platform","topic","caption","hashtags","media_ids","account_id","scheduled_at")
    return core.digest(json.dumps({key:post[key] for key in keys},sort_keys=True,default=str))


def assert_revision(row, revision):
    if row["revision"] != revision or row["status"] not in EDITABLE or row["uncertain"]:
        raise HTTPException(409,"The post changed or its publication needs review. Refresh the post before continuing.")


def cancel_publication(conn, post_id):
    conn.execute("UPDATE publication_jobs SET state='cancelled' WHERE post_id=%s AND state='queued'",(post_id,))


def edit(conn, row, edit, actor):
    assert_revision(row,edit.revision)
    ids = list(dict.fromkeys(edit.media_ids))
    if len(ids) > (10 if row["platform"]=="instagram" else 1):
        raise HTTPException(422,"This platform accepts fewer images.")
    if ids:
        count = conn.execute("SELECT count(*) FROM media WHERE business_id=%s AND id=ANY(%s) AND kind='creative'",
                             (row["business_id"],ids)).fetchone()["count"]
        if count != len(ids):
            raise HTTPException(422,"One or more images are unavailable in this business.")
    if edit.account_id:
        account = conn.execute(
            "SELECT 1 FROM accounts WHERE id=%s AND business_id=%s AND platform=%s AND status='connected'",
            (edit.account_id,row["business_id"],row["platform"])
        ).fetchone()
        if not account:
            raise HTTPException(422,"Select a connected account for this platform.")
    schedule = edit.scheduled_at
    if schedule and schedule < core.utcnow() - timedelta(minutes=1) and schedule != row["scheduled_at"]:
        raise HTTPException(422,"Choose a future publishing time.")
    creative = dict(row["creative"],headline=edit.headline,call_to_action=edit.call_to_action,image_prompt=edit.image_prompt)
    if edit.supporting_text is not None:
        creative["supporting_text"] = edit.supporting_text
    if edit.direction is not None:
        creative["direction"] = edit.direction
    updated = conn.execute(
        """UPDATE posts SET topic=%s,caption=%s,hashtags=%s,media_ids=%s,account_id=%s,scheduled_at=%s,
           creative=%s,revision=revision+1,status='awaiting_approval',error=NULL WHERE id=%s RETURNING *""",
        (edit.topic,edit.caption,edit.hashtags,ids,edit.account_id,schedule,Jsonb(creative),row["id"])
    ).fetchone()
    cancel_publication(conn,row["id"])
    core.audit(conn,row["business_id"],"post.edited",actor,row["id"],revision=updated["revision"])
    return updated


def decide(conn, row, revision, decision, actor):
    assert_revision(row,revision)
    if row["status"] == "rejected" and decision == "approve":
        raise HTTPException(409,"Edit or regenerate a rejected post before submitting it for approval.")
    status = "rejected"
    if decision == "approve":
        if not row["caption"].strip():
            raise HTTPException(422,"Enter a caption before approving.")
        max_length = {"linkedin":3000,"instagram":2200,"facebook":6000}[row["platform"]]
        if len(post_text(row)) > max_length:
            raise HTTPException(422,f"Caption and hashtags exceed this platform’s {max_length}-character limit.")
        if row["platform"]=="instagram" and not row["media_ids"]:
            raise HTTPException(422,"Instagram requires an image before approval.")
        status = "approved"
        if row["account_id"] and row["scheduled_at"]:
            account = conn.execute(
                "SELECT status FROM accounts WHERE id=%s AND business_id=%s AND platform=%s FOR SHARE",
                (row["account_id"],row["business_id"],row["platform"])
            ).fetchone()
            if not account or account["status"] != "connected":
                raise HTTPException(422,"Reconnect the account or choose a different one.")
            if row["scheduled_at"] <= core.utcnow():
                raise HTTPException(422,"Select a future publishing time before approving.")
            status = "scheduled"
    conn.execute(
        "INSERT INTO approvals(business_id,post_id,revision,user_id,decision,snapshot_hash) VALUES (%s,%s,%s,%s,%s,%s)",
        (row["business_id"],row["id"],row["revision"],actor,decision,snapshot(row))
    )
    if status == "scheduled":
        key = f"post:{row['id']}:revision:{row['revision']}"
        conn.execute(
            """INSERT INTO publication_jobs(post_id,business_id,revision,state,run_at,key)
               VALUES (%s,%s,%s,'queued',%s,%s)
               ON CONFLICT(post_id) DO UPDATE SET revision=excluded.revision,state='queued',
                  run_at=excluded.run_at,key=excluded.key,attempt=0,started_at=NULL
               WHERE publication_jobs.revision<>excluded.revision OR publication_jobs.state IN ('cancelled','failed')""",
            (row["id"],row["business_id"],row["revision"],row["scheduled_at"],key)
        )
    else:
        cancel_publication(conn,row["id"])
    core.audit(conn,row["business_id"],f"post.{decision}",actor,row["id"],revision=row["revision"],status=status)
    return conn.execute("UPDATE posts SET status=%s,error=NULL WHERE id=%s RETURNING *",(status,row["id"])).fetchone()


def queue_regeneration(conn, row, mode, revision, actor):
    assert_revision(row,revision)
    new_revision = revision+1
    conn.execute("UPDATE posts SET status='generating',revision=%s,error=NULL WHERE id=%s",(new_revision,row["id"]))
    cancel_publication(conn,row["id"])
    core.audit(conn,row["business_id"],"post.regeneration_requested",actor,row["id"],mode=mode,revision=new_revision)
    return conn.execute(
        """INSERT INTO generation_jobs(business_id,post_id,revision,mode)
           VALUES (%s,%s,%s,%s) RETURNING id,state""",
        (row["business_id"],row["id"],new_revision,mode)
    ).fetchone()
